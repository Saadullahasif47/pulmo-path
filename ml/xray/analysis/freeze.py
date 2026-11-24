"""Freeze one model's operating point on the calibration split (protocol Sections 4-6; DEC-12).

Fitted on the calibration split only, then written as JSON and committed before any test set is
scored: the TB temperature, the six zone temperatures, the 90%-sensitivity threshold and the
abstention band. Evaluation reads this file and never refits anything.
"""

import json
from dataclasses import asdict, dataclass
from typing import Final

import numpy as np

from xray.analysis.scores import Scores
from xray.train.protocol import PROTOCOL_TAG
from xray.uncertainty import calibration, selective
from xray.zones.geometry import ZONES

DEFAULT_ZONE_TEMPERATURE: Final = 1.0  # a zone with one class only on calibration is not scaled


@dataclass(frozen=True)
class FrozenPoint:
    protocol: str
    backbone: str
    mode: str
    calibration_digest: str
    calibration_images: int
    temperature: float
    zone_temperatures: tuple[float, float, float, float, float, float]
    threshold: float
    band_lower: float
    band_upper: float
    calibration_coverage: float
    calibration_selective_error: float
    band_target_met: bool

    def band(self) -> selective.Band:
        return selective.Band(
            self.band_lower,
            self.band_upper,
            self.calibration_coverage,
            self.calibration_selective_error,
            self.band_target_met,
        )

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True) + "\n"

    @classmethod
    def from_json(cls, text: str) -> "FrozenPoint":
        values = json.loads(text)
        zones = tuple(float(v) for v in values["zone_temperatures"])
        if len(zones) != len(ZONES):
            raise ValueError("six zone temperatures are required")
        values["zone_temperatures"] = zones
        return cls(**values)


def _zone_temperature(labels: np.ndarray, logits: np.ndarray) -> float:
    if labels.min() == labels.max():
        return DEFAULT_ZONE_TEMPERATURE
    return calibration.fit_temperature(labels, logits)


def freeze(scores: Scores, backbone: str, mode: str) -> FrozenPoint:
    temperature = calibration.fit_temperature(scores.labels, scores.tb_logits)
    probabilities = calibration.apply_temperature(scores.tb_logits, temperature)
    threshold = selective.operating_threshold(scores.labels, probabilities)
    band = selective.abstention_band(scores.labels, probabilities, threshold)
    zone_t = tuple(
        _zone_temperature(scores.zone_labels[:, i], scores.zone_logits[:, i])
        for i in range(len(ZONES))
    )
    return FrozenPoint(
        protocol=PROTOCOL_TAG,
        backbone=backbone,
        mode=mode,
        calibration_digest=scores.digest,
        calibration_images=int(scores.image_ids.size),
        temperature=temperature,
        zone_temperatures=(zone_t[0], zone_t[1], zone_t[2], zone_t[3], zone_t[4], zone_t[5]),
        threshold=threshold,
        band_lower=band.lower,
        band_upper=band.upper,
        calibration_coverage=band.coverage,
        calibration_selective_error=band.selective_error,
        band_target_met=band.target_met,
    )
