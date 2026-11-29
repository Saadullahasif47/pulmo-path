"""Lung Check uploads (Track B, sandbox only; transport only, research domain)."""

from typing import Annotated, Final

from fastapi import APIRouter, Depends, Header, Request, status

from app.core.dependencies import from_state
from app.core.errors import AppError
from app.domains.auth.dependencies import PrincipalDep
from app.domains.research.schemas import UploadReceipt, XrayUpload
from app.domains.research.service import MAX_UPLOAD_BYTES, ResearchService, not_found

router = APIRouter(prefix="/research", tags=["research"])
ResearchDep = Annotated[ResearchService, Depends(from_state("research", ResearchService))]

_IMAGE_BODY: Final = {
    "requestBody": {
        "required": True,
        "content": {
            media: {"schema": {"type": "string", "format": "binary"}}
            for media in ("image/jpeg", "image/png")
        },
    }
}


async def _read_limited(request: Request, limit: int) -> bytes:
    """The body, refusing it as soon as it passes ``limit`` bytes (never read whole first)."""
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise AppError("image_too_large", "The image is larger than 10 MB.", status_code=413)
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/xray-uploads", status_code=status.HTTP_201_CREATED, openapi_extra=_IMAGE_BODY)
async def upload_xray(
    request: Request,
    principal: PrincipalDep,
    service: ResearchDep,
    content_type: Annotated[str, Header()] = "",
) -> UploadReceipt:
    """Upload a chest X-ray photo or image for Lung Check research (sandbox only; needs the
    X-ray processing consent). The image is cleaned of all metadata and stored encrypted."""
    if not service.enabled:
        raise not_found()  # checked before the body is read
    data = await _read_limited(request, MAX_UPLOAD_BYTES)
    return await service.upload_xray(principal, content_type, data)


@router.get("/xray-uploads")
async def my_xray_uploads(principal: PrincipalDep, service: ResearchDep) -> list[XrayUpload]:
    """The person's own Lung Check uploads, newest first (sandbox only). ``status`` is
    ``awaiting_model`` until the released research model scores them."""
    return await service.my_uploads(principal)
