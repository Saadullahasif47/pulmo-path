"""Lung Check upload models (Track B, sandbox only)."""

import uuid
from typing import Literal

from pydantic import BaseModel


class UploadReceipt(BaseModel):
    """A stored, cleaned image. Scoring needs the released research model (ML-4), not yet."""

    upload_id: uuid.UUID
    sha256: str
    width: int
    height: int
    status: Literal["received"]
