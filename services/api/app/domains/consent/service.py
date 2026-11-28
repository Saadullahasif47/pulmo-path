"""Consents and sharing.

- Consents: a user grants or declines a published document version; withdrawal is recorded,
  never deleted (Section 11 item 16). Share and caregiver consents are withdrawn only with their
  share or link, so the revocation procedure always runs.
- Sharing: the patient sees and revokes their shares and caregiver links; a clinician sees which
  patients share with their clinic (MFA required, audited).
"""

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
from app.domains.consent.schemas import (
    CaregiverLink,
    ClinicPatient,
    ClinicShare,
    ConsentDecision,
    ConsentDocument,
    ConsentRecord,
)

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


SHARE_CONSENTS: Final = frozenset({"clinic_share", "caregiver_share"})


class ConsentService:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def documents(self, language: str | None) -> list[ConsentDocument]:
        async with transaction(self._engine) as connection:
            rows = await repo.published_documents(connection, language)
        return [ConsentDocument.model_validate(dict(row)) for row in rows]

    async def has_active_grant(self, principal: Principal, consent_type: str) -> bool:
        """Whether the person's latest decision of this type is a grant not withdrawn."""
        async with transaction(self._engine, principal.user_id) as connection:
            return await repo.has_active_grant(connection, principal.user_id, consent_type)

    async def consents(self, principal: Principal) -> list[ConsentRecord]:
        async with transaction(self._engine, principal.user_id) as connection:
            rows = await repo.consents_of(connection, principal.user_id)
        return [ConsentRecord.model_validate(dict(row)) for row in rows]

    async def decide(self, principal: Principal, decision: ConsentDecision) -> ConsentRecord:
        async with transaction(self._engine, principal.user_id) as connection:
            if not await repo.is_published(
                connection, decision.consent_type, decision.document_version, decision.language
            ):
                raise AppError(
                    "document_not_published",
                    "This consent document version is not available.",
                    status_code=409,
                )
            row = await repo.insert_consent(
                connection,
                principal.user_id,
                decision.consent_type,
                decision.document_version,
                decision.granted,
            )
        return ConsentRecord.model_validate(dict(row))

    async def withdraw(self, principal: Principal, consent_id: uuid.UUID) -> None:
        async with transaction(self._engine, principal.user_id) as connection:
            consent_type = await repo.consent_type_of(connection, principal.user_id, consent_id)
            if consent_type is None:
                raise _not_found()
            if consent_type in SHARE_CONSENTS:
                raise AppError(
                    "withdraw_through_share",
                    "Stop the share or caregiver link to withdraw this consent.",
                    status_code=409,
                )
            await repo.withdraw_consent(connection, consent_id)
