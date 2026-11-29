"""Public interface of the companion domain: the patient's lung profile and peak-flow log."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Final, Literal

from pydantic import TypeAdapter
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.db import transaction
from app.core.errors import AppError
from app.core.principal import Principal
from app.domains.companion import repo
from app.domains.companion.engine import (
    care_referral_first,
    is_in_the_future,
    pct_personal_best,
    sensitive_group,
    tb_test_advised,
)
from app.domains.companion.schemas import (
    LungProfile,
    LungProfileUpdate,
    PeakFlowEntry,
    PeakFlowReading,
    PeakFlowSaved,
    RespiratoryProfile,
    RespiratoryProfileUpdate,
    TbHistory,
)

MAX_RECENT_READINGS: Final = 100


def _utc_now() -> datetime:
    return datetime.now(UTC)


_TB_HISTORY: Final = TypeAdapter[TbHistory](TbHistory)


def _profile(row: RowMapping | None) -> LungProfile:
    """The stored profile; a person who never answered has TB history "unknown"."""
    if row is None:
        tb_history: TbHistory = "unknown"
        source, updated_at = "self_report", None
    else:
        tb_history = _TB_HISTORY.validate_python(row["tb_history"])
        source, updated_at = row["tb_history_source"], row["updated_at"]
    return LungProfile.model_validate(
        {
            "tb_history": tb_history,
            "tb_history_source": source,
            "care_referral_first": care_referral_first(tb_history),
            "updated_at": updated_at,
        }
    )


_EMPTY_RESPIRATORY: Final = RespiratoryProfileUpdate()


def _unique(values: list[str]) -> list[str]:
    return sorted(set(values))


def _respiratory(row: RowMapping | None) -> RespiratoryProfile:
    """The stored answers; a person who never answered gets empty lists and "unknown"."""
    if row is None:
        stored = _EMPTY_RESPIRATORY
        reported_at = updated_at = None
    else:
        stored = RespiratoryProfileUpdate.model_validate(
            {
                "conditions": list(row["comorbidities"]),
                "smoking": row["smoking_status"] or "unknown",
                "smoke_exposure": list(row["smoke_exposure"]),
                "triggers": list(row["known_triggers"]),
                "inhalers": list(row["inhalers"]),
                "symptoms": list(row["symptoms"]),
            }
        )
        reported_at, updated_at = row["symptoms_reported_at"], row["updated_at"]
    return RespiratoryProfile(
        **stored.model_dump(),
        symptoms_reported_at=reported_at,
        sensitive_group=sensitive_group(stored.conditions),
        tb_test_advised=tb_test_advised(stored.symptoms),
        updated_at=updated_at,
    )


class CompanionService:
    def __init__(self, engine: AsyncEngine, clock: Callable[[], datetime] = _utc_now) -> None:
        self._engine = engine
        self._clock = clock

    async def lung_profile(self, principal: Principal) -> LungProfile:
        async with transaction(self._engine, principal.user_id) as connection:
            row = await repo.lung_profile(connection, principal.user_id)
        return _profile(row)

    async def set_tb_history(self, principal: Principal, update: LungProfileUpdate) -> LungProfile:
        async with transaction(self._engine, principal.user_id) as connection:
            row = await repo.set_tb_history(connection, principal.user_id, update.tb_history)
        return _profile(row)

    async def respiratory_profile(self, principal: Principal) -> RespiratoryProfile:
        async with transaction(self._engine, principal.user_id) as connection:
            row = await repo.respiratory_profile(connection, principal.user_id)
        return _respiratory(row)

    async def set_respiratory_profile(
        self, principal: Principal, update: RespiratoryProfileUpdate
    ) -> RespiratoryProfile:
        conditions = _unique(list(update.conditions))
        symptoms = _unique(list(update.symptoms))
        values: dict[str, object] = {
            "asthma": "self_reported" if "asthma" in conditions else None,
            "copd": "self_reported" if "copd" in conditions else None,
            "smoking": update.smoking,
            "conditions": conditions,
            "triggers": _unique(list(update.triggers)),
            "inhalers": _unique(list(update.inhalers)),
            "exposure": _unique(list(update.smoke_exposure)),
            "symptoms": symptoms,
            "reported_at": self._clock() if symptoms else None,
        }
        async with transaction(self._engine, principal.user_id) as connection:
            row = await repo.set_respiratory_profile(connection, principal.user_id, values)
        return _respiratory(row)

    async def add_peak_flow(self, principal: Principal, entry: PeakFlowEntry) -> PeakFlowSaved:
        if is_in_the_future(entry.measured_at, self._clock()):
            raise AppError(
                "measured_in_future",
                "The reading's time is in the future. Check the phone's clock.",
                status_code=422,
            )
        async with transaction(self._engine, principal.user_id) as connection:
            best = await repo.personal_best(connection, principal.user_id)
            row = await repo.insert_peak_flow(
                connection,
                principal.user_id,
                entry.client_event_id,
                entry.measured_at,
                entry.pef_l_min,
                pct_personal_best(entry.pef_l_min, best),
            )
            status: Literal["stored", "already_stored"] = "stored"
            if row is None:  # the same upload again: return what was stored the first time
                row = await repo.peak_flow_by_event(
                    connection, principal.user_id, entry.client_event_id
                )
                status = "already_stored"
        return PeakFlowSaved(reading=PeakFlowReading.model_validate(dict(row)), status=status)

    async def recent_peak_flow(self, principal: Principal, limit: int) -> list[PeakFlowReading]:
        async with transaction(self._engine, principal.user_id) as connection:
            rows = await repo.recent_peak_flow(
                connection, principal.user_id, min(limit, MAX_RECENT_READINGS)
            )
        return [PeakFlowReading.model_validate(dict(row)) for row in rows]
