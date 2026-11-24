"""Application-level field encryption: AES-256-GCM (Section 11 item 3; ADR-003 item 7).

The stored value is ``nonce (12 bytes) || ciphertext+tag``. Associated data binds a ciphertext to
its row and purpose, so a value copied to another row or column fails to decrypt.
"""

import os
from typing import Final

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_BYTES: Final = 12


class DecryptionError(Exception):
    """The value was not encrypted with this key and associated data."""


def encrypt(key: bytes, plaintext: bytes, associated_data: bytes) -> bytes:
    nonce = os.urandom(NONCE_BYTES)
    return nonce + AESGCM(key).encrypt(nonce, plaintext, associated_data)


def decrypt(key: bytes, stored: bytes, associated_data: bytes) -> bytes:
    if len(stored) <= NONCE_BYTES:
        raise DecryptionError("value too short")
    try:
        return AESGCM(key).decrypt(stored[:NONCE_BYTES], stored[NONCE_BYTES:], associated_data)
    except InvalidTag as error:
        raise DecryptionError("authentication failed") from error
