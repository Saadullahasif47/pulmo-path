"""Operating point, abstention band and risk-coverage (protocol v1 Section 4 item 7; DEC-12).

- Operating threshold: the highest threshold with sensitivity of at least 90% on the
  calibration split (rule: probability >= threshold means screen-positive).
- Abstention band ``[lower, upper)`` with ``lower <= threshold <= upper``: answered positive when
  p >= upper, answered negative when p < lower, abstain in between. The band chosen is the
  narrowest with selective error (misclassification among answered images) at most 10% and
  coverage at least 50%; if no band reaches 10%, the band with coverage at least 50% and the
  lowest selective error is used, and ``target_met`` is False.
- Risk-coverage: images ordered by distance from the threshold (most confident first); AURC is
  the mean selective risk over all coverage levels.
"""

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

import numpy as np
from numpy.typing import ArrayLike, NDArray

from xray.metrics.classification import both_classes, labels_scores

MIN_SENSITIVITY: Final = 0.90
TARGET_SELECTIVE_ERROR: Final = 0.10
MIN_COVERAGE: Final = 0.50
REPORTED_COVERAGE: Final = 0.80


class DecisionState(StrEnum):
    SCREEN_POSITIVE = "screen-positive-research"
    SCREEN_NEGATIVE = "screen-negative-research"
    ABSTAIN = "abstain"
    REJECTED_QUALITY = "rejected-quality"


def operating_threshold(
    labels: ArrayLike, probabilities: ArrayLike, min_sensitivity: float = MIN_SENSITIVITY
) -> float:
    y, p = labels_scores(labels, probabilities)
    both_classes(y)
    positives = np.sort(p[y == 1])[::-1]
    needed = math.ceil(min_sensitivity * positives.size - 1e-9)
    return float(positives[max(needed, 1) - 1])


@dataclass(frozen=True, slots=True)
class Band:
    lower: float
    upper: float
    coverage: float
    selective_error: float
    target_met: bool


def band_performance(
    y: NDArray[np.int8], p: NDArray[np.float64], lower: float, upper: float
) -> tuple[float, float]:
    """(coverage, selective error) of a band; selective error is 0 when nothing is answered."""
    negative = p < lower
    positive = p >= upper
    answered = int(negative.sum() + positive.sum())
    if answered == 0:
        return 0.0, 0.0
    errors = int((negative & (y == 1)).sum() + (positive & (y == 0)).sum())
    return answered / y.size, errors / answered


def abstention_band(
    labels: ArrayLike,
    probabilities: ArrayLike,
    threshold: float,
    target_error: float = TARGET_SELECTIVE_ERROR,
    min_coverage: float = MIN_COVERAGE,
) -> Band:
    y, p = labels_scores(labels, probabilities)
    both_classes(y)
    lowers = np.unique(np.concatenate([[threshold], p[p < threshold]]))
    uppers = np.unique(np.concatenate([[threshold], np.nextafter(p[p >= threshold], np.inf)]))
    best: tuple[float, float, float, float] | None = None
    fallback: tuple[float, float, float, float] | None = None
    for lower in lowers:
        for upper in uppers:
            coverage, error = band_performance(y, p, float(lower), float(upper))
            if coverage < min_coverage:
                continue
            width = float(upper - lower)
            if error <= target_error and (best is None or width < best[0]):
                best = (width, float(lower), float(upper), error)
            key = (error, width)
            if fallback is None or key < (fallback[3], fallback[0]):
                fallback = (width, float(lower), float(upper), error)
    chosen = best if best is not None else fallback
    if chosen is None:
        raise ValueError("no band reaches the minimum coverage")
    coverage, error = band_performance(y, p, chosen[1], chosen[2])
    return Band(chosen[1], chosen[2], coverage, error, best is not None)


def decide(probability: float, band: Band, quality_ok: bool) -> DecisionState:
    if not quality_ok:
        return DecisionState.REJECTED_QUALITY
    if probability >= band.upper:
        return DecisionState.SCREEN_POSITIVE
    if probability < band.lower:
        return DecisionState.SCREEN_NEGATIVE
    return DecisionState.ABSTAIN


@dataclass(frozen=True, slots=True)
class RiskCoverage:
    coverage: NDArray[np.float64]
    risk: NDArray[np.float64]
    aurc: float
    risk_at_reported_coverage: float


def risk_coverage(labels: ArrayLike, probabilities: ArrayLike, threshold: float) -> RiskCoverage:
    y, p = labels_scores(labels, probabilities)
    errors = ((p >= threshold).astype(np.int8) != y).astype(np.float64)
    order = np.argsort(-np.abs(p - threshold), kind="stable")
    cumulative = np.cumsum(errors[order])
    answered = np.arange(1, y.size + 1, dtype=np.float64)
    risk = cumulative / answered
    at = max(1, math.ceil(REPORTED_COVERAGE * y.size)) - 1
    return RiskCoverage(answered / y.size, risk, float(risk.mean()), float(risk[at]))
