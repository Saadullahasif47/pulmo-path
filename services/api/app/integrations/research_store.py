"""Encrypted storage for research X-ray images (sandbox; ADR-002 item 5, Architectural Law 5).

Development and sandbox servers keep images in a local folder, each file encrypted with
AES-256-GCM under the field-encryption key and bound to its upload ID, so a file copied to
another ID does not decrypt. The R2 research bucket replaces this folder before any
non-sandbox use; the interface stays the same.
"""

import uuid
from pathlib import Path

from app.core.security import crypto


def _associated_data(upload_id: uuid.UUID) -> bytes:
    return f"research-upload:{upload_id}".encode()


def _result_associated_data(upload_id: uuid.UUID) -> bytes:
    return f"research-result:{upload_id}".encode()


class EncryptedFileStore:
    def __init__(self, root: Path, key: bytes) -> None:
        self._root = root
        self._key = key

    def _path(self, upload_id: uuid.UUID) -> Path:
        return self._root / f"{upload_id}.bin"  # a UUID: no path from the client is ever used

    def put(self, upload_id: uuid.UUID, png: bytes) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        path = self._path(upload_id)
        if path.exists():
            raise FileExistsError(path.name)
        path.write_bytes(crypto.encrypt(self._key, png, _associated_data(upload_id)))

    def get(self, upload_id: uuid.UUID) -> bytes:
        stored = self._path(upload_id).read_bytes()
        return crypto.decrypt(self._key, stored, _associated_data(upload_id))

    def put_result(self, upload_id: uuid.UUID, data: bytes) -> None:
        """The model's result for one upload, encrypted like the image and bound to its ID."""
        self._root.mkdir(parents=True, exist_ok=True)
        path = self._root / f"{upload_id}.result.bin"
        path.write_bytes(crypto.encrypt(self._key, data, _result_associated_data(upload_id)))

    def get_result(self, upload_id: uuid.UUID) -> bytes | None:
        path = self._root / f"{upload_id}.result.bin"
        if not path.exists():
            return None
        return crypto.decrypt(self._key, path.read_bytes(), _result_associated_data(upload_id))
