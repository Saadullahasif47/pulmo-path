"""Identity storage: users, device sessions, rotated refresh tokens and MFA fields.

These tables carry no row-level security (they are not health data); every statement is scoped
by the caller's verified user or session ID. The runtime role cannot delete any of these rows.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection


@dataclass(frozen=True, slots=True)
class UserRecord:
    id: uuid.UUID
    status: str
    password_hash: str | None


@dataclass(frozen=True, slots=True)
class SessionRecord:
    id: uuid.UUID
    user_id: uuid.UUID
    mfa_verified_at: datetime | None


@dataclass(frozen=True, slots=True)
class MfaRecord:
    mfa_enabled: bool
    secret_encrypted: bytes | None
    key_id: str | None
    last_step: int | None


class EmailTakenError(Exception):
    pass


async def phone_user_birth_year(connection: AsyncConnection, phone: str) -> int | None:
    """The stored birth year of the account with this number; None if unknown or no account."""
    row = (
        await connection.execute(
            text("SELECT birth_year FROM users WHERE phone_e164 = :phone"), {"phone": phone}
        )
    ).first()
    return None if row is None or row.birth_year is None else int(row.birth_year)


async def upsert_user_by_phone(
    connection: AsyncConnection, phone: str, birth_year: int | None
) -> UserRecord:
    """Create the account or mark the number verified; a stored birth year is never changed."""
    row = (
        await connection.execute(
            text(
                "INSERT INTO users (phone_e164, phone_verified_at, birth_year) "
                "VALUES (:phone, NOW(), :birth_year) "
                "ON CONFLICT (phone_e164) DO UPDATE "
                "SET phone_verified_at = COALESCE(users.phone_verified_at, NOW()), "
                "birth_year = COALESCE(users.birth_year, EXCLUDED.birth_year) "
                "RETURNING id, status, password_hash"
            ),
            {"phone": phone, "birth_year": birth_year},
        )
    ).one()
    return UserRecord(row.id, row.status, row.password_hash)


async def create_user_with_password(
    connection: AsyncConnection, email: str, password_hash: str, birth_year: int
) -> UserRecord:
    try:
        async with connection.begin_nested():
            row = (
                await connection.execute(
                    text(
                        "INSERT INTO users (email, password_hash, birth_year) "
                        "VALUES (:email, :hash, :birth_year) "
                        "RETURNING id, status, password_hash"
                    ),
                    {"email": email, "hash": password_hash, "birth_year": birth_year},
                )
            ).one()
    except IntegrityError as error:
        raise EmailTakenError from error
    return UserRecord(row.id, row.status, row.password_hash)


async def find_user_by_email(connection: AsyncConnection, email: str) -> UserRecord | None:
    row = (
        await connection.execute(
            text("SELECT id, status, password_hash FROM users WHERE email = :email"),
            {"email": email},
        )
    ).first()
    return None if row is None else UserRecord(row.id, row.status, row.password_hash)


async def replace_password_hash(
    connection: AsyncConnection, user_id: uuid.UUID, password_hash: str
) -> None:
    await connection.execute(
        text("UPDATE users SET password_hash = :hash WHERE id = :id"),
        {"hash": password_hash, "id": user_id},
    )


async def create_session(
    connection: AsyncConnection,
    user_id: uuid.UUID,
    label: str | None,
    platform: str,
    refresh_hash: str,
    ttl_days: int,
) -> uuid.UUID:
    return uuid.UUID(
        str(
            (
                await connection.execute(
                    text(
                        "INSERT INTO device_sessions (user_id, device_label, platform, "
                        "refresh_token_hash, last_seen_at, expires_at) "
                        "VALUES (:user_id, :label, :platform, :hash, NOW(), "
                        "NOW() + make_interval(days => :days)) RETURNING id"
                    ),
                    {
                        "user_id": user_id,
                        "label": label,
                        "platform": platform,
                        "hash": refresh_hash,
                        "days": ttl_days,
                    },
                )
            ).scalar_one()
        )
    )


async def lock_session_by_refresh_hash(
    connection: AsyncConnection, refresh_hash: str
) -> SessionRecord | None:
    """The live session holding this refresh token, locked for rotation."""
    row = (
        await connection.execute(
            text(
                "SELECT s.id, s.user_id, s.mfa_verified_at FROM device_sessions s "
                "JOIN users u ON u.id = s.user_id "
                "WHERE s.refresh_token_hash = :hash AND s.revoked_at IS NULL "
                "AND s.expires_at > NOW() AND u.status = 'active' "
                "FOR UPDATE OF s"
            ),
            {"hash": refresh_hash},
        )
    ).first()
    return None if row is None else SessionRecord(row.id, row.user_id, row.mfa_verified_at)


async def session_of_used_refresh_hash(
    connection: AsyncConnection, refresh_hash: str
) -> uuid.UUID | None:
    value = (
        await connection.execute(
            text("SELECT session_id FROM refresh_token_uses WHERE token_hash = :hash"),
            {"hash": refresh_hash},
        )
    ).scalar_one_or_none()
    return None if value is None else uuid.UUID(str(value))


async def rotate_refresh_hash(
    connection: AsyncConnection, session_id: uuid.UUID, old_hash: str, new_hash: str
) -> None:
    await connection.execute(
        text("INSERT INTO refresh_token_uses (token_hash, session_id) VALUES (:hash, :sid)"),
        {"hash": old_hash, "sid": session_id},
    )
    await connection.execute(
        text(
            "UPDATE device_sessions SET refresh_token_hash = :hash, last_seen_at = NOW() "
            "WHERE id = :sid"
        ),
        {"hash": new_hash, "sid": session_id},
    )


async def revoke_session(
    connection: AsyncConnection,
    session_id: uuid.UUID,
    reason: str,
    user_id: uuid.UUID | None = None,
) -> bool:
    """Revoke one live session (optionally only if it belongs to ``user_id``)."""
    if user_id is None:
        result = await connection.execute(
            text(
                "UPDATE device_sessions SET revoked_at = NOW(), revoked_reason = :reason "
                "WHERE id = :sid AND revoked_at IS NULL"
            ),
            {"sid": session_id, "reason": reason},
        )
    else:
        result = await connection.execute(
            text(
                "UPDATE device_sessions SET revoked_at = NOW(), revoked_reason = :reason "
                "WHERE id = :sid AND user_id = :user_id AND revoked_at IS NULL"
            ),
            {"sid": session_id, "reason": reason, "user_id": user_id},
        )
    return result.rowcount == 1


async def revoke_all_sessions(connection: AsyncConnection, user_id: uuid.UUID, reason: str) -> int:
    result = await connection.execute(
        text(
            "UPDATE device_sessions SET revoked_at = NOW(), revoked_reason = :reason "
            "WHERE user_id = :user_id AND revoked_at IS NULL"
        ),
        {"user_id": user_id, "reason": reason},
    )
    return result.rowcount


async def active_session(
    connection: AsyncConnection, session_id: uuid.UUID, user_id: uuid.UUID
) -> SessionRecord | None:
    """The session if it is live, unexpired and its account active (every request checks)."""
    row = (
        await connection.execute(
            text(
                "SELECT s.id, s.user_id, s.mfa_verified_at FROM device_sessions s "
                "JOIN users u ON u.id = s.user_id "
                "WHERE s.id = :sid AND s.user_id = :uid AND s.revoked_at IS NULL "
                "AND s.expires_at > NOW() AND u.status = 'active'"
            ),
            {"sid": session_id, "uid": user_id},
        )
    ).first()
    return None if row is None else SessionRecord(row.id, row.user_id, row.mfa_verified_at)


async def list_sessions(connection: AsyncConnection, user_id: uuid.UUID) -> list[dict[str, object]]:
    rows = (
        await connection.execute(
            text(
                "SELECT id, device_label, platform, created_at, last_seen_at, expires_at "
                "FROM device_sessions WHERE user_id = :uid AND revoked_at IS NULL "
                "AND expires_at > NOW() ORDER BY created_at DESC"
            ),
            {"uid": user_id},
        )
    ).all()
    return [dict(row._mapping) for row in rows]


async def profile(connection: AsyncConnection, user_id: uuid.UUID) -> dict[str, object]:
    row = (
        await connection.execute(
            text(
                "SELECT id, phone_e164, email, preferred_language, mfa_enabled "
                "FROM users WHERE id = :uid"
            ),
            {"uid": user_id},
        )
    ).one()
    return dict(row._mapping)


async def mfa_fields(connection: AsyncConnection, user_id: uuid.UUID) -> MfaRecord:
    row = (
        await connection.execute(
            text(
                "SELECT mfa_enabled, totp_secret_encrypted, totp_key_id, totp_last_step "
                "FROM users WHERE id = :uid FOR UPDATE"
            ),
            {"uid": user_id},
        )
    ).one()
    secret = None if row.totp_secret_encrypted is None else bytes(row.totp_secret_encrypted)
    return MfaRecord(row.mfa_enabled, secret, row.totp_key_id, row.totp_last_step)


async def store_totp_secret(
    connection: AsyncConnection, user_id: uuid.UUID, encrypted: bytes, key_id: str
) -> None:
    await connection.execute(
        text(
            "UPDATE users SET totp_secret_encrypted = :secret, totp_key_id = :key_id, "
            "totp_last_step = NULL WHERE id = :uid AND NOT mfa_enabled"
        ),
        {"secret": encrypted, "key_id": key_id, "uid": user_id},
    )


async def record_totp_success(
    connection: AsyncConnection, user_id: uuid.UUID, session_id: uuid.UUID, step: int
) -> None:
    await connection.execute(
        text("UPDATE users SET mfa_enabled = true, totp_last_step = :step WHERE id = :uid"),
        {"step": step, "uid": user_id},
    )
    await connection.execute(
        text("UPDATE device_sessions SET mfa_verified_at = NOW() WHERE id = :sid"),
        {"sid": session_id},
    )


async def insert_data_request(
    connection: AsyncConnection, user_id: uuid.UUID, request_type: str, notes: str | None
) -> RowMapping:
    result = await connection.execute(
        text(
            "INSERT INTO data_subject_requests (user_id, request_type, notes) "
            "VALUES (:uid, :type, :notes) "
            "RETURNING id, request_type, status, received_at, completed_at"
        ),
        {"uid": user_id, "type": request_type, "notes": notes},
    )
    return result.mappings().one()


async def data_requests(connection: AsyncConnection, user_id: uuid.UUID) -> list[RowMapping]:
    result = await connection.execute(
        text(
            "SELECT id, request_type, status, received_at, completed_at "
            "FROM data_subject_requests WHERE user_id = :uid ORDER BY received_at DESC"
        ),
        {"uid": user_id},
    )
    return list(result.mappings().all())


async def mark_deletion_requested(connection: AsyncConnection, user_id: uuid.UUID) -> bool:
    """Set the account to deletion_requested. The users trigger (migration 0006) cancels queued
    caregiver alerts; the share check (0005) and caregiver policies end access at once."""
    result = await connection.execute(
        text(
            "UPDATE users SET status = 'deletion_requested' WHERE id = :uid AND status = 'active'"
        ),
        {"uid": user_id},
    )
    return result.rowcount == 1
