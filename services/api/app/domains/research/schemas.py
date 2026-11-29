"""Lung Check upload models (Track B, sandbox only)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Zone = Literal["RU", "RM", "RL", "LU", "LM", "LL"]
DecisionState = Literal[
    "screen-positive-research", "screen-negative-research", "abstain", "rejected-quality"
]


class UploadReceipt(BaseModel):
    """A stored, cleaned image. Scoring needs the released research model (ML-4), not yet."""

    upload_id: uuid.UUID
    sha256: str
    width: int
    height: int
    status: Literal["received"]


class XrayResult(BaseModel):
    """The Engine X output contract (``xray.contract.Prediction``; plan Section 5.4 item 8).

    Research output only, never a diagnosis. Filled only by the released research model through
    the TB service (ADR-002); until then every upload is ``awaiting_model``.
    """

    decision_state: DecisionState
    quality_reasons: list[str]
    calibrated_score: float | None
    zone_probabilities: dict[Zone, float] | None
    involved_zone_count: int | None
    model_version: str


class XrayUpload(BaseModel):
    upload_id: uuid.UUID
    received_at: datetime
    width: int
    height: int
    status: Literal["awaiting_model", "result_ready"]
    result: XrayResult | None
