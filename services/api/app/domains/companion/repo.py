"""Storage for the lung profile and peak-flow readings, as the runtime role under RLS.

Every statement runs in a transaction scoped to the acting user (``app.user_id``); row-level
security limits it to their own rows. The runtime role cannot delete health records.
"""

import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection


async def lung_profile(connection: AsyncConnection, user_id: uuid.UUID) -> RowMapping | None:
    row = (
        await connection.execute(
            text(
                "SELECT tb_history, tb_history_source, updated_at FROM lung_profiles "
                "WHERE user_id = :uid"
            ),
            {"uid": user_id},
        )
    ).first()
    return None if row is None else row._mapping


async def set_tb_history(
    connection: AsyncConnection, user_id: uuid.UUID, tb_history: str
) -> RowMapping:
    """A patient's own answer is always a self-report, even over a clinician-confirmed value."""
    row = (
        await connection.execute(
            text(
                "INSERT INTO lung_profiles (user_id, tb_history, tb_history_source) "
                "VALUES (:uid, :tb, 'self_report') "
                "ON CONFLICT (user_id) DO UPDATE SET tb_history = EXCLUDED.tb_history, "
                "tb_history_source = 'self_report', updated_at = NOW() "
                "RETURNING tb_history, tb_history_source, updated_at"
            ),
            {"uid": user_id, "tb": tb_history},
        )
    ).one()
    return row._mapping


async def personal_best(connection: AsyncConnection, user_id: uuid.UUID) -> int | None:
    value = (
        await connection.execute(
            text("SELECT personal_best_pef FROM respiratory_profiles WHERE user_id = :uid"),
            {"uid": user_id},
        )
    ).scalar_one_or_none()
    return None if value is None else int(value)


async def insert_peak_flow(
    connection: AsyncConnection,
    user_id: uuid.UUID,
    client_event_id: uuid.UUID,
    measured_at: datetime,
    pef_l_min: int,
    pct: int | None,
) -> RowMapping | None:
    """The new row, or None when this client event was already stored (S24)."""
    row = (
        await connection.execute(
            text(
                "INSERT INTO peak_flow_logs (user_id, client_event_id, measured_at, pef_l_min, "
                "pct_personal_best) VALUES (:uid, :event, :measured_at, :pef, :pct) "
                "ON CONFLICT (user_id, client_event_id) DO NOTHING "
                "RETURNING id, client_event_id, measured_at, received_at, pef_l_min, "
                "pct_personal_best"
            ),
            {
                "uid": user_id,
                "event": client_event_id,
                "measured_at": measured_at,
                "pef": pef_l_min,
                "pct": pct,
            },
        )
    ).first()
    return None if row is None else row._mapping


async def peak_flow_by_event(
    connection: AsyncConnection, user_id: uuid.UUID, client_event_id: uuid.UUID
) -> RowMapping:
    row = (
        await connection.execute(
            text(
                "SELECT id, client_event_id, measured_at, received_at, pef_l_min, "
                "pct_personal_best FROM peak_flow_logs "
                "WHERE user_id = :uid AND client_event_id = :event"
            ),
            {"uid": user_id, "event": client_event_id},
        )
    ).one()
    return row._mapping


async def recent_peak_flow(
    connection: AsyncConnection, user_id: uuid.UUID, limit: int
) -> list[RowMapping]:
    """Newest first by when the reading was measured, not when it arrived (S24)."""
    rows = await connection.execute(
        text(
            "SELECT id, client_event_id, measured_at, received_at, pef_l_min, "
            "pct_personal_best FROM peak_flow_logs WHERE user_id = :uid "
            "ORDER BY measured_at DESC, received_at DESC LIMIT :limit"
        ),
        {"uid": user_id, "limit": limit},
    )
    return [row._mapping for row in rows]


async def respiratory_profile(connection: AsyncConnection, user_id: uuid.UUID) -> RowMapping | None:
    row = (
        await connection.execute(
            text(
                "SELECT comorbidities, smoking_status, smoke_exposure, known_triggers, inhalers, "
                "symptoms, symptoms_reported_at, updated_at FROM respiratory_profiles "
                "WHERE user_id = :uid"
            ),
            {"uid": user_id},
        )
    ).first()
    return None if row is None else row._mapping


async def set_respiratory_profile(
    connection: AsyncConnection,
    user_id: uuid.UUID,
    values: dict[str, object],
) -> RowMapping:
    """The patient's own answers. Asthma and COPD status follow the conditions list as
    self-reports; the personal best and the clinician confirmation are never touched here."""
    row = (
        await connection.execute(
            text(
                "INSERT INTO respiratory_profiles (user_id, asthma_status, copd_status, "
                "smoking_status, comorbidities, known_triggers, inhalers, smoke_exposure, "
                "symptoms, symptoms_reported_at) "
                "VALUES (:uid, :asthma, :copd, :smoking, :conditions, "
                ":triggers, :inhalers, :exposure, :symptoms, :reported_at) "
                "ON CONFLICT (user_id) DO UPDATE SET asthma_status = EXCLUDED.asthma_status, "
                "copd_status = EXCLUDED.copd_status, smoking_status = EXCLUDED.smoking_status, "
                "comorbidities = EXCLUDED.comorbidities, known_triggers = EXCLUDED.known_triggers, "
                "inhalers = EXCLUDED.inhalers, smoke_exposure = EXCLUDED.smoke_exposure, "
                "symptoms = EXCLUDED.symptoms, "
                "symptoms_reported_at = EXCLUDED.symptoms_reported_at, updated_at = NOW() "
                "RETURNING comorbidities, smoking_status, smoke_exposure, known_triggers, "
                "inhalers, symptoms, symptoms_reported_at, updated_at"
            ),
            {"uid": user_id, **values},
        )
    ).one()
    return row._mapping


async def insert_symptoms(
    connection: AsyncConnection, user_id: uuid.UUID, values: dict[str, object]
) -> RowMapping | None:
    """The new row, or None when this client event was already stored (S24)."""
    row = (
        await connection.execute(
            text(
                "INSERT INTO symptom_logs (user_id, client_event_id, logged_at, wheeze, cough, "
                "breathlessness, chest_tightness, night_waking, activity_limited, reliever_doses, "
                "source) VALUES (:uid, :event, :logged_at, :wheeze, :cough, :breathlessness, "
                ":chest_tightness, :night_waking, :activity_limited, :reliever, 'daily') "
                "ON CONFLICT (user_id, client_event_id) DO NOTHING "
                "RETURNING id, client_event_id, logged_at, wheeze, cough, breathlessness, "
                "chest_tightness, night_waking, activity_limited, reliever_doses"
            ),
            {"uid": user_id, **values},
        )
    ).first()
    return None if row is None else row._mapping


async def symptoms_by_event(
    connection: AsyncConnection, user_id: uuid.UUID, client_event_id: uuid.UUID
) -> RowMapping:
    return (
        (
            await connection.execute(
                text(
                    "SELECT id, client_event_id, logged_at, wheeze, cough, breathlessness, "
                    "chest_tightness, night_waking, activity_limited, reliever_doses "
                    "FROM symptom_logs WHERE user_id = :uid AND client_event_id = :event"
                ),
                {"uid": user_id, "event": client_event_id},
            )
        )
        .one()
        ._mapping
    )


async def recent_symptoms(
    connection: AsyncConnection, user_id: uuid.UUID, since: datetime
) -> list[RowMapping]:
    result = await connection.execute(
        text(
            "SELECT id, client_event_id, logged_at, wheeze, cough, breathlessness, "
            "chest_tightness, night_waking, activity_limited, reliever_doses "
            "FROM symptom_logs WHERE user_id = :uid AND logged_at >= :since "
            "ORDER BY logged_at DESC"
        ),
        {"uid": user_id, "since": since},
    )
    return list(result.mappings().all())
