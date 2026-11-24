"""Sharing: the patient sees and revokes their shares and caregiver links; a clinician sees
which patients share with their clinic (MFA required, audited)."""

import uuid
from typing import Final

from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core import audit
from app.core.authz import require_clinic_role
from app.core.db import sqlstate, transaction
from app.core.errors import AppError
from app.core.principal import Principal
from app.domains.consent import repo
from app.domains.consent.schemas import CaregiverLink, ClinicPatient, ClinicShare

# Raised by the revocation functions when the row is missing or belongs to someone else.
NOT_FOUND_OR_NOT_OWNER: Final = "P0002"


def _not_found() -> AppError:
    return AppError("not_found", "The requested resource was not found.", status_code=404)


class SharingService:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def shares(self, principal: Principal) -> list[ClinicShare]:
        async with transaction(self._engine, principal.user_id) as connection:
            rows = await repo.active_shares(connection, principal.user_id)
        return [ClinicShare.model_validate(dict(row)) for row in rows]

    async def caregiver_links(self, principal: Principal) -> list[CaregiverLink]:
        async with transaction(self._engine, principal.user_id) as connection:
            rows = await repo.active_caregiver_links(connection, principal.user_id)
        return [CaregiverLink.model_validate(dict(row)) for row in rows]

    async def revoke_share(self, principal: Principal, share_id: uuid.UUID) -> None:
        try:
            async with transaction(self._engine, principal.user_id) as connection:
                await repo.revoke_clinic_share(connection, share_id, principal.user_id)
        except DBAPIError as error:
            if sqlstate(error) == NOT_FOUND_OR_NOT_OWNER:
                raise _not_found() from error
            raise

    async def revoke_caregiver_link(self, principal: Principal, link_id: uuid.UUID) -> None:
        try:
            async with transaction(self._engine, principal.user_id) as connection:
                await repo.revoke_caregiver_link(connection, link_id, principal.user_id)
        except DBAPIError as error:
            if sqlstate(error) == NOT_FOUND_OR_NOT_OWNER:
                raise _not_found() from error
            raise

    async def clinic_patients(
        self, principal: Principal, clinic_id: uuid.UUID, ip: str | None
    ) -> list[ClinicPatient]:
        async with transaction(self._engine, principal.user_id) as connection:
            await require_clinic_role(connection, principal, clinic_id, "clinician")
            rows = await repo.clinic_patients(connection, clinic_id)
            await audit.record(
                connection,
                principal.user_id,
                "clinic_patients_listed",
                "clinic",
                clinic_id,
                reason=f"{len(rows)} patients",
                ip=ip,
            )
        return [ClinicPatient.model_validate(dict(row)) for row in rows]
