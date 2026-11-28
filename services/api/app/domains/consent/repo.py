"""Storage for consents, clinic shares and caregiver links. Revocation goes through the database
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


async def published_documents(
    connection: AsyncConnection, language: str | None
) -> list[RowMapping]:
    """The newest published version of each document, per language."""
    result = await connection.execute(
        text(
            "SELECT DISTINCT ON (consent_type, language) consent_type, version, language, "
            "title, body, body_sha256, published_at FROM consent_documents "
            "WHERE status = 'published' AND (language = :language OR :any_language) "
            "ORDER BY consent_type, language, published_at DESC"
        ),
        {"language": language or "", "any_language": language is None},
    )
    return list(result.mappings().all())


async def is_published(
    connection: AsyncConnection, consent_type: str, version: str, language: str
) -> bool:
    found = await connection.execute(
        text(
            "SELECT 1 FROM consent_documents WHERE consent_type = :type AND version = :version "
            "AND language = :language AND status = 'published'"
        ),
        {"type": consent_type, "version": version, "language": language},
    )
    return found.first() is not None


async def insert_consent(
    connection: AsyncConnection, user: uuid.UUID, consent_type: str, version: str, granted: bool
) -> RowMapping:
    result = await connection.execute(
        text(
            "INSERT INTO consents (user_id, consent_type, document_version, granted) "
            "VALUES (:user, :type, :version, :granted) "
            "RETURNING id, consent_type, document_version, granted, granted_at, withdrawn_at"
        ),
        {"user": user, "type": consent_type, "version": version, "granted": granted},
    )
    return result.mappings().one()


async def consents_of(connection: AsyncConnection, user: uuid.UUID) -> list[RowMapping]:
    result = await connection.execute(
        text(
            "SELECT id, consent_type, document_version, granted, granted_at, withdrawn_at "
            "FROM consents WHERE user_id = :user ORDER BY granted_at DESC"
        ),
        {"user": user},
    )
    return list(result.mappings().all())


async def consent_type_of(
    connection: AsyncConnection, user: uuid.UUID, consent: uuid.UUID
) -> str | None:
    value = (
        await connection.execute(
            text(
                "SELECT consent_type FROM consents WHERE id = :id AND user_id = :user "
                "AND granted AND withdrawn_at IS NULL FOR UPDATE"
            ),
            {"id": consent, "user": user},
        )
    ).scalar_one_or_none()
    return None if value is None else str(value)


async def has_active_grant(connection: AsyncConnection, user: uuid.UUID, consent_type: str) -> bool:
    """True when the person's latest decision of this type is a grant that is not withdrawn."""
    row = (
        await connection.execute(
            text(
                "SELECT granted, withdrawn_at FROM consents "
                "WHERE user_id = :user AND consent_type = :type "
                "ORDER BY granted_at DESC LIMIT 1"
            ),
            {"user": user, "type": consent_type},
        )
    ).first()
    return row is not None and bool(row.granted) and row.withdrawn_at is None


async def withdraw_consent(connection: AsyncConnection, consent: uuid.UUID) -> None:
    await connection.execute(
        text("UPDATE consents SET withdrawn_at = NOW() WHERE id = :id"), {"id": consent}
    )
