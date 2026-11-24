"""Authorization checks in the service layer (Section 11 items 6 and 9; ADR-003 item 7).

Deny by default: a caller acts on someone else's data only through an active grant, clinic
membership, share or caregiver link, and row-level security checks the same again. Privileged
roles (platform_admin, clinical_reviewer, clinic_admin, clinician) also need a session that has
proved MFA.
"""

import uuid
from typing import Final, Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.errors import AppError
from app.core.principal import Principal

ClinicRole = Literal["clinic_admin", "clinician"]
PRIVILEGED_CLINIC_ROLES: Final[frozenset[str]] = frozenset({"clinic_admin", "clinician"})


def forbidden() -> AppError:
    return AppError("forbidden", "You do not have access to this resource.", status_code=403)


def mfa_required() -> AppError:
    return AppError(
        "mfa_required", "Verify with your authenticator app to continue.", status_code=403
    )


async def require_clinic_role(
    connection: AsyncConnection, principal: Principal, clinic_id: uuid.UUID, role: ClinicRole
) -> None:
    """The caller holds ``role`` in ``clinic_id`` (active, unrevoked) and has proved MFA."""
    held = (
        await connection.execute(
            text(
                "SELECT 1 FROM clinic_memberships WHERE user_id = :uid AND clinic_id = :cid "
                "AND role = :role AND status = 'active' AND revoked_at IS NULL"
            ),
            {"uid": principal.user_id, "cid": clinic_id, "role": role},
        )
    ).first()
    if held is None:
        raise forbidden()
    if role in PRIVILEGED_CLINIC_ROLES and not principal.mfa_verified:
        raise mfa_required()
