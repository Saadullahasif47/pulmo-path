"""Access tokens (JWT) and refresh tokens (random, stored hashed) — ADR-003 items 5 and 6."""

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Final

import jwt

from app.core.security.keys import KeyRing

ISSUER: Final = "lungguard"
AUDIENCE: Final = "lungguard-api"
ALGORITHM: Final = "HS256"
REFRESH_TOKEN_BYTES: Final = 32


class InvalidTokenError(Exception):
    """The token is malformed, expired, or not signed by the current key."""


@dataclass(frozen=True, slots=True)
class AccessClaims:
    user_id: uuid.UUID
    session_id: uuid.UUID
    expires_at: datetime


def issue_access_token(
    keys: KeyRing, user_id: uuid.UUID, session_id: uuid.UUID, now: datetime, ttl_s: int
) -> str:
    payload = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": str(user_id),
        "sid": str(session_id),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_s)).timestamp()),
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(
        payload, keys.jwt_signing_key, algorithm=ALGORITHM, headers={"kid": keys.jwt_key_id}
    )


def decode_access_token(keys: KeyRing, token: str) -> AccessClaims:
    try:
        if jwt.get_unverified_header(token).get("kid") != keys.jwt_key_id:
            raise InvalidTokenError("unknown key id")
        claims = jwt.decode(
            token,
            keys.jwt_signing_key,
            algorithms=[ALGORITHM],
            audience=AUDIENCE,
            issuer=ISSUER,
            options={"require": ["exp", "iat", "sub", "sid", "iss", "aud"]},
        )
        return AccessClaims(
            user_id=uuid.UUID(str(claims["sub"])),
            session_id=uuid.UUID(str(claims["sid"])),
            expires_at=datetime.fromtimestamp(int(claims["exp"]), tz=UTC),
        )
    except (jwt.PyJWTError, ValueError, KeyError, TypeError) as error:
        raise InvalidTokenError(type(error).__name__) from error


def new_refresh_token() -> str:
    return secrets.token_urlsafe(REFRESH_TOKEN_BYTES)


def hash_refresh_token(token: str) -> str:
    """SHA-256 is enough here: the token is 256 random bits, not a guessable secret."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def keyed_digest(keys: KeyRing, purpose: str, value: str) -> str:
    """HMAC-SHA256 of ``value`` for one purpose (OTP codes, phone keys, rate-limit keys)."""
    message = f"{purpose}:{value}".encode()
    return hmac.new(keys.secret_key, message, hashlib.sha256).hexdigest()
