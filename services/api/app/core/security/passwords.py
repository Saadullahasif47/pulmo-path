"""Argon2id password hashing (Section 11 item 5; ADR-003 item 2)."""

from typing import Final

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

MIN_PASSWORD_LENGTH: Final = 10
MAX_PASSWORD_LENGTH: Final = 128

# RFC 9106 second recommended (low-memory) option, the argon2-cffi default.
_HASHER: Final = PasswordHasher()
# Verified against when the account does not exist, so the response takes as long either way.
_DUMMY_HASH: Final = _HASHER.hash("lungguard-timing-equaliser")


def hash_password(password: str) -> str:
    return _HASHER.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """True only if ``password`` matches; a missing hash still costs one verification."""
    try:
        return _HASHER.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _HASHER.check_needs_rehash(password_hash)
