"""X-ray upload checks for Lung Check (Track B, sandbox only): pure, no I/O (ADR-001).

Section 11 item 14 and privacy data map DF-16: the type is sniffed from the bytes (never trusted
from the client), the size and pixel count are limited, the image is fully decoded, and only its
pixels are kept. Re-encoding the pixels to a fresh PNG drops every metadata block (EXIF with GPS
and phone model, comments, embedded thumbnails) and anything appended to the file. Text burnt into
the pixels (a name on the film) is not detected here: that needs the phone's crop step and a
second PHI scan (S50, later).
"""

import hashlib
import io
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, Literal

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES: Final = 10 * 1024 * 1024
MAX_PIXELS: Final = 40_000_000
MIN_SIDE: Final = 256

ImageType = Literal["jpeg", "png"]
CONTENT_TYPES: Final[dict[str, ImageType]] = {"image/jpeg": "jpeg", "image/png": "png"}
_PIL_FORMATS: Final[dict[ImageType, str]] = {"jpeg": "JPEG", "png": "PNG"}


class UploadRejection(StrEnum):
    TOO_LARGE = "too_large"
    UNSUPPORTED_TYPE = "unsupported_type"
    TYPE_MISMATCH = "type_mismatch"
    NOT_AN_IMAGE = "not_an_image"
    TOO_MANY_PIXELS = "too_many_pixels"
    TOO_SMALL = "too_small"


@dataclass(frozen=True, slots=True)
class SanitizedImage:
    png: bytes
    width: int
    height: int
    sha256: str


def sniff(data: bytes) -> ImageType | None:
    """The image type from its first bytes, or None."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    return None


def sanitize(
    data: bytes,
    declared_content_type: str,
    *,
    max_bytes: int = MAX_UPLOAD_BYTES,
    max_pixels: int = MAX_PIXELS,
    min_side: int = MIN_SIDE,
) -> SanitizedImage | UploadRejection:
    """A metadata-free 8-bit grayscale PNG of the upload, upright, or why it is refused."""
    if len(data) > max_bytes:
        return UploadRejection.TOO_LARGE
    declared = CONTENT_TYPES.get(declared_content_type.split(";")[0].strip().lower())
    if declared is None:
        return UploadRejection.UNSUPPORTED_TYPE
    sniffed = sniff(data)
    if sniffed is None:
        return UploadRejection.NOT_AN_IMAGE
    if sniffed != declared:
        return UploadRejection.TYPE_MISMATCH
    try:
        with Image.open(io.BytesIO(data), formats=[_PIL_FORMATS[sniffed]]) as probe:
            width, height = probe.size  # header only: checked before any pixel is decoded
            if width * height > max_pixels:
                return UploadRejection.TOO_MANY_PIXELS
            probe.verify()
        with Image.open(io.BytesIO(data), formats=[_PIL_FORMATS[sniffed]]) as image:
            image.load()
            upright = ImageOps.exif_transpose(image)
            gray = upright.convert("L")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return UploadRejection.NOT_AN_IMAGE
    if min(gray.size) < min_side:
        return UploadRejection.TOO_SMALL
    clean = Image.frombytes("L", gray.size, gray.tobytes())  # pixels only, no info dictionary
    out = io.BytesIO()
    clean.save(out, format="PNG", optimize=False)
    png = out.getvalue()
    return SanitizedImage(png, clean.width, clean.height, hashlib.sha256(png).hexdigest())
