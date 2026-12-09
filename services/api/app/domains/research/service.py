"""Public interface of the research domain: Lung Check uploads (Track B; ADR-002; S48, S58).

The feature exists only on a sandbox server with both research flags on; otherwise it answers
"not found", as if absent. The person must hold an active X-ray-processing consent (Section 7).
Images are cleaned (``engine.sanitize``), stored encrypted under a random ID and never logged.
"""

import asyncio
import json
import logging
import uuid
from collections.abc import Mapping, Sequence
from typing import Final, Protocol

from app.core.errors import AppError
from app.core.principal import Principal
from app.core.security.crypto import DecryptionError
from app.domains.research.engine import MAX_UPLOAD_BYTES, UploadRejection, sanitize
from app.domains.research.repo import upload_id_of
from app.domains.research.schemas import UploadReceipt, XrayResult, XrayUpload
from app.domains.research.storage import ImageStore

__all__ = ["MAX_UPLOAD_BYTES", "ConsentCheck", "ResearchService", "not_found"]

XRAY_CONSENT: Final = "xray_processing"
_log = logging.getLogger("lungguard.research")

_REJECTION_TEXT: Final[dict[UploadRejection, str]] = {
    UploadRejection.TOO_LARGE: "The image is larger than 10 MB.",
    UploadRejection.UNSUPPORTED_TYPE: "Only JPEG and PNG images are accepted.",
    UploadRejection.TYPE_MISMATCH: "The file's content does not match its declared type.",
    UploadRejection.NOT_AN_IMAGE: "The file is not a readable image.",
    UploadRejection.TOO_MANY_PIXELS: "The image has too many pixels.",
    UploadRejection.TOO_SMALL: "The image is too small to read.",
}


class ConsentCheck(Protocol):
    async def has_active_grant(self, principal: Principal, consent_type: str) -> bool: ...


class Scorer(Protocol):
    """The released research model (a verified bundle): one cleaned PNG in, the contract out."""

    def score(self, png: bytes) -> Mapping[str, object]: ...


class UploadLog(Protocol):
    async def record(self, principal: Principal, receipt: UploadReceipt) -> None: ...

    async def mine(self, principal: Principal) -> Sequence[Mapping[str, object]]: ...


def not_found() -> AppError:
    return AppError("not_found", "The requested resource was not found.", status_code=404)


class ResearchService:
    def __init__(
        self,
        enabled: bool,
        consents: ConsentCheck,
        store: ImageStore | None,
        uploads: UploadLog | None = None,
        scorer: Scorer | None = None,
    ) -> None:
        self._enabled = enabled
        self._consents = consents
        self._store = store
        self._uploads = uploads
        self._scorer = scorer

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def upload_xray(
        self, principal: Principal, content_type: str, data: bytes
    ) -> UploadReceipt:
        if not self._enabled:
            raise not_found()
        if not await self._consents.has_active_grant(principal, XRAY_CONSENT):
            raise AppError(
                "consent_required",
                "X-ray processing needs your consent first.",
                status_code=403,
            )
        if self._store is None:
            raise AppError(
                "storage_unavailable", "Image storage is not configured.", status_code=503
            )
        result = sanitize(data, content_type)
        if isinstance(result, UploadRejection):
            status = 413 if result is UploadRejection.TOO_LARGE else 422
            raise AppError(f"image_{result.value}", _REJECTION_TEXT[result], status_code=status)
        upload_id = uuid.uuid4()
        self._store.put(upload_id, result.png)
        receipt = UploadReceipt(
            upload_id=upload_id,
            sha256=result.sha256,
            width=result.width,
            height=result.height,
            status="received",
        )
        if self._uploads is not None:
            await self._uploads.record(principal, receipt)
        await self._score(upload_id, result.png)
        return receipt

    async def _score(self, upload_id: uuid.UUID, png: bytes) -> None:
        """Run the released model once, off the event loop; a failure leaves the upload waiting."""
        if self._scorer is None or self._store is None:
            return
        scorer, store = self._scorer, self._store
        try:
            found = await asyncio.to_thread(scorer.score, png)
            result = XrayResult.model_validate(found)
            store.put_result(upload_id, result.model_dump_json().encode())
        except Exception:  # never fail the upload because scoring failed; it stays waiting
            _log.exception("lung check scoring failed")  # no image, ID or result is logged

    def _result_of(self, upload_id: uuid.UUID) -> XrayResult | None:
        if self._store is None:
            return None
        stored = self._store.get_result(upload_id)
        return None if stored is None else XrayResult.model_validate(json.loads(stored))

    async def my_uploads(self, principal: Principal) -> list[XrayUpload]:
        """The person's own uploads, newest first, each with the released model's result when
        it has one (ML-4); no result is ever made up here."""
        if not self._enabled:
            raise not_found()
        if self._uploads is None:
            return []
        listed = []
        for row in await self._uploads.mine(principal):
            upload_id = upload_id_of(row)
            try:
                result = self._result_of(upload_id)
            except DecryptionError:
                # Stored under an older encryption key (e.g. a development server's random key
                # before a restart): the image and its result can no longer be read, so the
                # upload is left out instead of failing the whole list. No ID is logged.
                _log.warning("lung check result could not be decrypted; upload left out")
                continue
            status = "awaiting_model" if result is None else "result_ready"
            listed.append(
                XrayUpload.model_validate(
                    {**row, "upload_id": upload_id, "status": status, "result": result}
                )
            )
        return listed
