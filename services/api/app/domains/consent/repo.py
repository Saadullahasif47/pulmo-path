"""Storage for clinic shares and caregiver links. Revocation goes through the database
functions revoke_clinic_share and revoke_caregiver_link (F2-F4), which check the actor, withdraw
the consent, cancel queued alerts, audit and notify in one transaction."""

import uuid

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection


async def active_shares(connection: AsyncConnection, patient: uuid.UUID) -> list[RowMapping]:
    result = await connection.execute(
        text(
            "SELECT s.id, s.clinic_id, c.name AS clinic_name, s.permissions, s.shared_at "
            "FROM patient_clinic_shares s JOIN clinics c ON c.id = s.clinic_id "
            "WHERE s.patient_id = :patient AND s.status = 'active' ORDER BY s.shared_at DESC"
        ),
        {"patient": patient},
    )
    return list(result.mappings().all())


async def active_caregiver_links(
    connection: AsyncConnection, patient: uuid.UUID
) -> list[RowMapping]:
    result = await connection.execute(
        text(
            "SELECT id, caregiver_id, permissions, created_at FROM caregiver_links "
            "WHERE patient_id = :patient AND status = 'active' ORDER BY created_at DESC"
        ),
        {"patient": patient},
    )
    return list(result.mappings().all())


async def revoke_clinic_share(
    connection: AsyncConnection, share: uuid.UUID, actor: uuid.UUID
) -> None:
    await connection.execute(
        text("SELECT revoke_clinic_share(:share, :actor)"), {"share": share, "actor": actor}
    )


async def revoke_caregiver_link(
    connection: AsyncConnection, link: uuid.UUID, actor: uuid.UUID
) -> None:
    await connection.execute(
        text("SELECT revoke_caregiver_link(:link, :actor)"), {"link": link, "actor": actor}
    )


async def clinic_patients(connection: AsyncConnection, clinic: uuid.UUID) -> list[RowMapping]:
    """Active shares with this clinic; patients who asked for deletion are left out (DEC-05)."""
    result = await connection.execute(
        text(
            "SELECT s.patient_id, s.id AS share_id, s.permissions, s.shared_at "
            "FROM patient_clinic_shares s JOIN users u ON u.id = s.patient_id "
            "WHERE s.clinic_id = :clinic AND s.status = 'active' AND u.status = 'active' "
            "ORDER BY s.shared_at DESC"
        ),
        {"clinic": clinic},
    )
    return list(result.mappings().all())
