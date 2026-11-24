"""TOTP (RFC 6238) for MFA: SHA-1, 6 digits, 30-second steps, ±1 step (ADR-003 item 7).

Implemented on the standard library (RFC 4226 HOTP inside) to avoid another dependency; the
RFC 6238 Appendix B test vectors check it. A code is accepted only for a step later than the
last one used, so it cannot be replayed.
"""

import base64
import hashlib
import hmac
import secrets
import struct
from datetime import datetime
from typing import Final
from urllib.parse import quote, urlencode

STEP_SECONDS: Final = 30
DIGITS: Final = 6
SECRET_BYTES: Final = 20
WINDOW_STEPS: Final = 1
ISSUER: Final = "LungGuard"


def new_secret() -> bytes:
    return secrets.token_bytes(SECRET_BYTES)


def step_at(moment: datetime) -> int:
    return int(moment.timestamp()) // STEP_SECONDS


def code_at_step(secret: bytes, step: int, digits: int = DIGITS) -> str:
    digest = hmac.new(secret, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10**digits).zfill(digits)


def matching_step(
    secret: bytes, code: str, now: datetime, last_used_step: int | None
) -> int | None:
    """The step ``code`` is valid for (within ±1 step, after ``last_used_step``), else None."""
    if len(code) != DIGITS or not code.isdigit():
        return None
    current = step_at(now)
    for step in range(current - WINDOW_STEPS, current + WINDOW_STEPS + 1):
        if last_used_step is not None and step <= last_used_step:
            continue
        if hmac.compare_digest(code_at_step(secret, step), code):
            return step
    return None


def secret_base32(secret: bytes) -> str:
    return base64.b32encode(secret).decode("ascii").rstrip("=")


def provisioning_uri(secret: bytes, account_label: str) -> str:
    """The ``otpauth://`` URI an authenticator app reads from a QR code."""
    query = urlencode(
        {
            "secret": secret_base32(secret),
            "issuer": ISSUER,
            "algorithm": "SHA1",
            "digits": DIGITS,
            "period": STEP_SECONDS,
        }
    )
    return f"otpauth://totp/{quote(ISSUER)}:{quote(account_label)}?{query}"
