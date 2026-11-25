"""Freeze one model's operating point on the calibration split (protocol Sections 4-6;
Amendment 3 items 2 and 4; DEC-12).

Fitted on the calibration split only (disjoint from model selection), from the per-image mean of
all the backbone's protocol seeds, then written as JSON and committed, with its SHA-256 recorded,
before any test set is scored:

- the TB temperature, fitted on every calibration image with the any-TB labels the model was
  trained on, and the six zone temperatures;
- the 90%-sensitivity threshold and the abstention band, fitted with the **active-TB**
  definition (inactive and unspecified TB images left out).

Evaluation reads this file and never refits anything, except the secondary site recalibration,
which uses ``fit_operating_point`` on half of an external set (``evaluate.site_recalibrated``).
"""

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

from xray.analysis.scores import Scores
from xray.data.labels import LabelView, view_mask
from xray.train.protocol import PROTOCOL_TAG, seeds_for
from xray.uncertainty import calibration, selective
from xray.zones.geometry import ZONES

DEFAULT_ZONE_TEMPERATURE: Final = 1.0  # a zone with one class only on calibration is not scaled
OPERATING_VIEW: Final[LabelView] = "active_tb"


@dataclass(frozen=True)
class OperatingPoint:
    temperature: float
    threshold: float
    band: selective.Band
    fitted_images: int


def fit_operating_point(
    tb_logits: NDArray[np.float64],
    any_tb: NDArray[np.int8],
    keep: NDArray[np.bool_],
    view_labels: NDArray[np.int8],
) -> OperatingPoint:
    """Temperature on all images (any-TB labels); threshold and band on the ``keep`` images."""
    temperature = calibration.fit_temperature(any_tb, tb_logits)
    probabilities = calibration.apply_temperature(tb_logits[keep], temperature)
    threshold = selective.operating_threshold(view_labels, probabilities)
    band = selective.abstention_band(view_labels, probabilities, threshold)
    return OperatingPoint(temperature, threshold, band, int(keep.sum()))


@dataclass(frozen=True)
class FrozenPoint:
    protocol: str
    backbone: str
    mode: str
    seeds: tuple[int, ...]
    calibration_digest: str
    calibration_images: int
    definition: str  # label view the threshold and band were fitted on
    definition_images: int
    temperature: float
    zone_temperatures: tuple[float, float, float, float, float, float]
    threshold: float
    band_lower: float
    band_upper: float
    band_half_width: float
    calibration_coverage: float
    calibration_selective_fnr: float
    calibration_fnr_upper_bound: float
    calibration_selective_error: float
    band_target_met: bool

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True) + "\n"

    @classmethod
    def from_json(cls, text: str) -> "FrozenPoint":
        values = json.loads(text)
        zones = tuple(float(v) for v in values["zone_temperatures"])
        if len(zones) != len(ZONES):
            raise ValueError("six zone temperatures are required")
        values["zone_temperatures"] = zones
        values["seeds"] = tuple(int(s) for s in values["seeds"])
        return cls(**values)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _zone_temperature(labels: NDArray[np.int8], logits: NDArray[np.float64]) -> float:
    if labels.min() == labels.max():
        return DEFAULT_ZONE_TEMPERATURE
    return calibration.fit_temperature(labels, logits)


def freeze(scores: Scores) -> FrozenPoint:
    if scores.seeds != tuple(sorted(seeds_for(scores.backbone))):
        raise ValueError(f"{scores.backbone} needs the protocol seeds {seeds_for(scores.backbone)}")
    if scores.border:
        raise ValueError("operating points are frozen on unmodified images only")
    keep, view_labels = view_mask(scores.categories, OPERATING_VIEW)
    point = fit_operating_point(scores.tb_logits, scores.labels, keep, view_labels)
    zone_t = [
        _zone_temperature(scores.zone_labels[:, i], scores.zone_logits[:, i])
        for i in range(len(ZONES))
    ]
    stats = point.band.stats
    return FrozenPoint(
        protocol=PROTOCOL_TAG,
        backbone=scores.backbone,
        mode=scores.mode,
        seeds=scores.seeds,
        calibration_digest=scores.digest,
        calibration_images=int(scores.image_ids.size),
        definition=OPERATING_VIEW,
        definition_images=point.fitted_images,
        temperature=point.temperature,
        zone_temperatures=(zone_t[0], zone_t[1], zone_t[2], zone_t[3], zone_t[4], zone_t[5]),
        threshold=point.threshold,
        band_lower=point.band.lower,
        band_upper=point.band.upper,
        band_half_width=point.band.half_width,
        calibration_coverage=stats.coverage,
        calibration_selective_fnr=stats.selective_fnr,
        calibration_fnr_upper_bound=stats.fnr_upper_bound,
        calibration_selective_error=stats.selective_error,
        band_target_met=point.band.target_met,
    )
