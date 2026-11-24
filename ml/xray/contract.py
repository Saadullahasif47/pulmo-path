"""The Engine X output contract (plan Section 5.4 item 8; protocol v1 Amendment 1).

Research output only: never a diagnosis. Referral wording is a fixed template elsewhere.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

from xray.uncertainty.selective import DecisionState
from xray.zones.geometry import ZONES, Zone

# Amendment 1: a zone counts as involved when its temperature-scaled probability is >= 0.5.
ZONE_INVOLVED_AT: Final = 0.5

QualityStatus = Literal["pass", "fail"]


@dataclass(frozen=True, slots=True)
class Prediction:
    quality_status: QualityStatus
    quality_reasons: tuple[str, ...]
    model_score: float | None
    calibrated_score: float | None
    decision_state: DecisionState
    zone_probabilities: Mapping[Zone, float] | None
    involved_zone_count: int | None
    uncertainty: float | None
    model_version: str

    def __post_init__(self) -> None:
        rejected = self.decision_state is DecisionState.REJECTED_QUALITY
        if rejected != (self.quality_status == "fail"):
            raise ValueError("rejected-quality exactly when the quality gate fails")
        if rejected and self.calibrated_score is not None:
            raise ValueError("a rejected image has no score")
        if self.calibrated_score is not None and not 0 <= self.calibrated_score <= 1:
            raise ValueError("calibrated score must be a probability")
        if self.zone_probabilities is not None and set(self.zone_probabilities) != set(ZONES):
            raise ValueError("all six zones are required")
        if not self.model_version:
            raise ValueError("the immutable model version is required (Section 5.6)")


def involved_zones(zone_probabilities: Mapping[Zone, float]) -> int:
    return sum(1 for zone in ZONES if zone_probabilities[zone] >= ZONE_INVOLVED_AT)
