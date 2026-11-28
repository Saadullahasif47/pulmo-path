"""Sign-in, device sessions and MFA (ADR-003; Section 11 items 5-8).

Every failure uses a stable error code. Sign-in failures never reveal whether an account
exists: a wrong code, an unknown email and a wrong password all look the same to the caller.
"""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.core import audit
from app.core.config import Settings
from app.core.db import transaction
from app.core.errors import AppError
from app.core.principal import Principal
from app.core.ratelimit import RateLimiter
from app.core.security import crypto, passwords, totp
from app.core.security.keys import KeyRing
from app.core.security.tokens import (
    InvalidTokenError,
    decode_access_token,
    hash_refresh_token,
    issue_access_token,
    keyed_digest,
    new_refresh_token,
)
from app.domains.auth import repo
from app.domains.auth.age import AgeDecision, check_age
from app.domains.auth.otp import OtpStore, new_code
from app.domains.auth.schemas import (
    DataRequest,
    DataRequestCreate,
    DeviceInfo,
    DeviceSession,
    Me,
    TokenPair,
    TotpSetup,
)
from app.domains.auth.sms import SmsSender

HOUR_S = 3600
QUARTER_HOUR_S = 900
MINUTE_S = 60
TOTP_ATTEMPTS_PER_15_MIN = 5


def _unauthenticated(code: str = "unauthenticated") -> AppError:
    return AppError(code, "Authentication is required.", status_code=401)


def _rate_limited() -> AppError:
    return AppError("rate_limited", "Too many requests. Please try again later.", status_code=429)


def _birth_year_required() -> AppError:
    return AppError(
        "birth_year_required", "Enter your birth year to create an account.", status_code=422
    )


def _require_adult(birth_year: int, confirms_adult: bool) -> None:
    """S23: refuse sign-up under 18 with an explanation; nothing is stored for a refusal."""
    decision = check_age(birth_year, confirms_adult, datetime.now(UTC).year)
    if decision is AgeDecision.UNDER_18:
        raise AppError(
            "under_18",
            "LungGuard is for adults aged 18 and over, so an account cannot be created.",
            status_code=403,
        )
    if decision is AgeDecision.CONFIRMATION_NEEDED:
        raise AppError(
            "adult_confirmation_needed",
            "Please confirm that you are 18 or older.",
            status_code=422,
        )
    if decision is AgeDecision.INVALID_YEAR:
        raise AppError("invalid_birth_year", "Enter a valid birth year.", status_code=422)


class AuthService:
    def __init__(
        self,
        engine: AsyncEngine,
        keys: KeyRing,
        otp_store: OtpStore,
        sms: SmsSender | None,
        limiter: RateLimiter,
        settings: Settings,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._engine = engine
        self._keys = keys
        self._otp = otp_store
        self._sms = sms
        self._limiter = limiter
        self._settings = settings
        self._clock = clock

    # --- rate limits ---------------------------------------------------------------------

    async def _limit(self, purpose: str, value: str | None, limit: int, window_s: int) -> None:
        if value is None:
            return
        key = f"{purpose}:{keyed_digest(self._keys, 'rate-limit', value)}"
        if not await self._limiter.hit(key, limit, window_s):
            raise _rate_limited()

    async def _limit_sign_in(self, identifier: str, ip: str | None) -> None:
        s = self._settings
        await self._limit("sign-in-ip", ip, s.sign_in_attempts_per_ip_per_15_min, QUARTER_HOUR_S)
        await self._limit(
            "sign-in-id", identifier, s.sign_in_attempts_per_identifier_per_15_min, QUARTER_HOUR_S
        )

    # --- sign-in -------------------------------------------------------------------------

    async def request_otp(self, phone: str, ip: str | None) -> None:
        if self._sms is None:
            raise AppError(
                "phone_sign_in_unavailable", "Phone sign-in is not available.", status_code=503
            )
        s = self._settings
        await self._limit("otp-ip", ip, s.otp_requests_per_ip_per_hour, HOUR_S)
        await self._limit("otp-phone", phone, s.otp_requests_per_phone_per_hour, HOUR_S)
        code = new_code()
        await self._otp.save(phone, code)
        await self._sms.send_code(phone, code)

    async def sign_in_with_otp(
        self,
        phone: str,
        code: str,
        device: DeviceInfo,
        ip: str | None,
        birth_year: int | None = None,
        confirms_adult: bool = False,
    ) -> TokenPair:
        await self._limit_sign_in(phone, ip)
        if birth_year is not None:  # checked before the code is used, so a refusal costs nothing
            _require_adult(birth_year, confirms_adult)
        if not await self._otp.consume(phone, code):
            raise _unauthenticated("invalid_code")
        async with transaction(self._engine) as connection:
            if birth_year is None and await repo.phone_user_birth_year(connection, phone) is None:
                raise _birth_year_required()
            user = await repo.upsert_user_by_phone(connection, phone, birth_year)
            if user.status != "active":
                raise AppError(
                    "account_unavailable", "This account cannot sign in.", status_code=403
                )
            return await self._open_session(connection, user.id, device)

    async def register(
        self,
        email: str,
        password: str,
        device: DeviceInfo,
        ip: str | None,
        birth_year: int | None,
        confirms_adult: bool = False,
    ) -> TokenPair:
        await self._limit_sign_in(email, ip)
        if birth_year is None:
            raise _birth_year_required()
        _require_adult(birth_year, confirms_adult)
        password_hash = passwords.hash_password(password)
        async with transaction(self._engine) as connection:
            try:
                user = await repo.create_user_with_password(
                    connection, email, password_hash, birth_year
                )
            except repo.EmailTakenError as error:
                raise AppError(
                    "email_taken", "An account with this email already exists.", status_code=409
                ) from error
            return await self._open_session(connection, user.id, device)

    async def sign_in_with_password(
        self, email: str, password: str, device: DeviceInfo, ip: str | None
    ) -> TokenPair:
        await self._limit_sign_in(email, ip)
        async with transaction(self._engine) as connection:
            user = await repo.find_user_by_email(connection, email)
            stored = None if user is None else user.password_hash
            if not passwords.verify_password(stored, password) or user is None:
                raise _unauthenticated("invalid_credentials")
            if user.status != "active":
                raise _unauthenticated("invalid_credentials")
            if stored is not None and passwords.needs_rehash(stored):
                await repo.replace_password_hash(
                    connection, user.id, passwords.hash_password(password)
                )
            return await self._open_session(connection, user.id, device)

    async def _open_session(
        self, connection: AsyncConnection, user_id: uuid.UUID, device: DeviceInfo
    ) -> TokenPair:
        refresh_token = new_refresh_token()
        session_id = await repo.create_session(
            connection,
            user_id,
            device.label,
            device.platform,
            hash_refresh_token(refresh_token),
            self._settings.session_ttl_days,
        )
        return self._token_pair(user_id, session_id, refresh_token)

    def _token_pair(
        self, user_id: uuid.UUID, session_id: uuid.UUID, refresh_token: str
    ) -> TokenPair:
        ttl = self._settings.access_token_ttl_s
        access = issue_access_token(self._keys, user_id, session_id, self._clock(), ttl)
        return TokenPair(
            access_token=access, expires_in=ttl, refresh_token=refresh_token, session_id=session_id
        )

    # --- refresh rotation ----------------------------------------------------------------

    async def refresh(self, refresh_token: str, ip: str | None) -> TokenPair:
        await self._limit(
            "refresh-ip", ip, self._settings.sign_in_attempts_per_ip_per_15_min, QUARTER_HOUR_S
        )
        presented = hash_refresh_token(refresh_token)
        reused_session: uuid.UUID | None = None
        async with transaction(self._engine) as connection:
            session = await repo.lock_session_by_refresh_hash(connection, presented)
            if session is not None:
                replacement = new_refresh_token()
                await repo.rotate_refresh_hash(
                    connection, session.id, presented, hash_refresh_token(replacement)
                )
                return self._token_pair(session.user_id, session.id, replacement)
            reused_session = await repo.session_of_used_refresh_hash(connection, presented)
            # A rotated-out token came back: whoever holds the newer one, end the session.
            if reused_session is not None and await repo.revoke_session(
                connection, reused_session, "refresh_reuse"
            ):
                await audit.record(
                    connection, None, "refresh_token_reuse", "device_session", reused_session, ip=ip
                )
        # Raised after the transaction commits, so the revocation is kept.
        raise _unauthenticated(
            "refresh_token_reused" if reused_session is not None else "invalid_refresh_token"
        )

    # --- per-request authentication ------------------------------------------------------

    async def authenticate(self, access_token: str) -> Principal:
        try:
            claims = decode_access_token(self._keys, access_token)
        except InvalidTokenError as error:
            raise _unauthenticated("invalid_token") from error
        async with transaction(self._engine) as connection:
            session = await repo.active_session(connection, claims.session_id, claims.user_id)
        if session is None:
            raise _unauthenticated("session_inactive")
        await self._limit(
            "api-session",
            str(session.id),
            self._settings.api_requests_per_session_per_minute,
            MINUTE_S,
        )
        return Principal(session.user_id, session.id, session.mfa_verified_at is not None)

    async def sign_out(self, principal: Principal) -> None:
        async with transaction(self._engine) as connection:
            await repo.revoke_session(connection, principal.session_id, "logout", principal.user_id)

    async def sessions(self, principal: Principal) -> list[DeviceSession]:
        async with transaction(self._engine) as connection:
            rows = await repo.list_sessions(connection, principal.user_id)
        return [
            DeviceSession.model_validate(
                {
                    "id": row["id"],
                    "label": row["device_label"],
                    "platform": row["platform"],
                    "created_at": row["created_at"],
                    "last_seen_at": row["last_seen_at"],
                    "expires_at": row["expires_at"],
                    "current": row["id"] == principal.session_id,
                }
            )
            for row in rows
        ]

    async def revoke_device(self, principal: Principal, session_id: uuid.UUID) -> None:
        async with transaction(self._engine) as connection:
            revoked = await repo.revoke_session(
                connection, session_id, "user_revoked", principal.user_id
            )
        if not revoked:
            raise AppError("not_found", "The requested resource was not found.", status_code=404)

    async def me(self, principal: Principal) -> Me:
        async with transaction(self._engine) as connection:
            row = await repo.profile(connection, principal.user_id)
        return Me.model_validate(
            {
                "id": principal.user_id,
                "phone": row["phone_e164"],
                "email": row["email"],
                "preferred_language": row["preferred_language"],
                "mfa_enabled": row["mfa_enabled"],
                "session_mfa_verified": principal.mfa_verified,
            }
        )

    # --- MFA (TOTP) ----------------------------------------------------------------------

    def _totp_associated_data(self, user_id: uuid.UUID) -> bytes:
        return f"users.totp_secret:{user_id}".encode()

    async def totp_setup(self, principal: Principal) -> TotpSetup:
        secret = totp.new_secret()
        encrypted = crypto.encrypt(
            self._keys.field_encryption_key, secret, self._totp_associated_data(principal.user_id)
        )
        async with transaction(self._engine) as connection:
            fields = await repo.mfa_fields(connection, principal.user_id)
            if fields.mfa_enabled:
                raise AppError("mfa_already_enabled", "MFA is already enabled.", status_code=409)
            await repo.store_totp_secret(
                connection, principal.user_id, encrypted, self._keys.field_encryption_key_id
            )
        label = f"user-{str(principal.user_id)[:8]}"
        return TotpSetup(
            secret=totp.secret_base32(secret), otpauth_uri=totp.provisioning_uri(secret, label)
        )

    async def totp_verify(self, principal: Principal, code: str) -> None:
        """Confirm enrolment (first code) or prove MFA for this session (later codes)."""
        await self._limit(
            "totp-session", str(principal.session_id), TOTP_ATTEMPTS_PER_15_MIN, QUARTER_HOUR_S
        )
        async with transaction(self._engine) as connection:
            fields = await repo.mfa_fields(connection, principal.user_id)
            if fields.secret_encrypted is None:
                raise AppError("mfa_not_set_up", "MFA has not been set up.", status_code=409)
            if fields.key_id != self._keys.field_encryption_key_id:
                raise AppError(
                    "mfa_key_unavailable", "MFA is temporarily unavailable.", status_code=503
                )
            secret = crypto.decrypt(
                self._keys.field_encryption_key,
                fields.secret_encrypted,
                self._totp_associated_data(principal.user_id),
            )
            step = totp.matching_step(secret, code, self._clock(), fields.last_step)
            if step is not None:
                await repo.record_totp_success(
                    connection, principal.user_id, principal.session_id, step
                )
                if not fields.mfa_enabled:
                    await audit.record(
                        connection, principal.user_id, "mfa_enabled", "user", principal.user_id
                    )
        if step is None:
            raise _unauthenticated("invalid_code")


class DataRequestService:
    """Data-subject requests (Section 11 item 17; DEC-05, DEC-09).

    Every request is recorded. A deletion request also marks the account in the same
    transaction, which ends clinician and caregiver access at once (migrations 0005-0006), and
    ends every device session. Export, correction and research withdrawal are recorded for
    processing; their processing jobs come with the reports and research domains.
    """

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def submit(
        self, principal: Principal, request: DataRequestCreate, ip: str | None
    ) -> DataRequest:
        if request.request_type == "correct" and not request.notes:
            raise AppError("notes_required", "Say what should be corrected.", status_code=422)
        async with transaction(self._engine, principal.user_id) as connection:
            row = await repo.insert_data_request(
                connection, principal.user_id, request.request_type, request.notes
            )
            if request.request_type == "delete":
                if not await repo.mark_deletion_requested(connection, principal.user_id):
                    raise AppError(
                        "deletion_already_requested",
                        "Deletion has already been requested.",
                        status_code=409,
                    )
                await repo.revoke_all_sessions(connection, principal.user_id, "deletion_requested")
            await audit.record(
                connection,
                principal.user_id,
                f"data_request_{request.request_type}",
                "data_subject_request",
                uuid.UUID(str(row["id"])),
                ip=ip,
            )
        return DataRequest.model_validate(dict(row))

    async def requests(self, principal: Principal) -> list[DataRequest]:
        async with transaction(self._engine, principal.user_id) as connection:
            rows = await repo.data_requests(connection, principal.user_id)
        return [DataRequest.model_validate(dict(row)) for row in rows]
