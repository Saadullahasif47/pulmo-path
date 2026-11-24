"""Key material for the API, read once from settings (ADR-003 item 10).

Deployed environments must supply every key (Settings refuses to start otherwise). In
development a missing key is replaced by a random per-process key, so tokens and encrypted
values do not survive a restart there; that is intended.
"""

import base64
import binascii
import secrets
from dataclasses import dataclass, field

from pydantic import SecretStr

from app.core.config import AppEnv, Settings

MIN_KEY_BYTES = 32
FIELD_KEY_BYTES = 32  # AES-256


class KeyConfigurationError(ValueError):
    """A configured key is malformed (never includes the key itself)."""


@dataclass(frozen=True)
class KeyRing:
    secret_key: bytes = field(repr=False)
    jwt_signing_key: bytes = field(repr=False)
    jwt_key_id: str
    field_encryption_key: bytes = field(repr=False)
    field_encryption_key_id: str


def _text_key(value: SecretStr | None, name: str, development: bool) -> bytes:
    if value is None:
        if not development:
            raise KeyConfigurationError(f"{name} is required")
        return secrets.token_bytes(MIN_KEY_BYTES)
    key = value.get_secret_value().encode("utf-8")
    if len(key) < MIN_KEY_BYTES:
        raise KeyConfigurationError(f"{name} must be at least {MIN_KEY_BYTES} bytes")
    return key


def _field_key(value: SecretStr | None, development: bool) -> bytes:
    if value is None:
        if not development:
            raise KeyConfigurationError("FIELD_ENCRYPTION_KEY is required")
        return secrets.token_bytes(FIELD_KEY_BYTES)
    try:
        key = base64.urlsafe_b64decode(value.get_secret_value().encode("ascii"))
    except (binascii.Error, UnicodeEncodeError, ValueError) as error:
        raise KeyConfigurationError("FIELD_ENCRYPTION_KEY must be URL-safe base64") from error
    if len(key) != FIELD_KEY_BYTES:
        raise KeyConfigurationError(f"FIELD_ENCRYPTION_KEY must decode to {FIELD_KEY_BYTES} bytes")
    return key


def build_keyring(settings: Settings) -> KeyRing:
    development = settings.app_env is AppEnv.DEVELOPMENT
    return KeyRing(
        secret_key=_text_key(settings.secret_key, "SECRET_KEY", development),
        jwt_signing_key=_text_key(settings.jwt_signing_key, "JWT_SIGNING_KEY", development),
        jwt_key_id=settings.jwt_key_id,
        field_encryption_key=_field_key(settings.field_encryption_key, development),
        field_encryption_key_id=settings.field_encryption_key_id,
    )
