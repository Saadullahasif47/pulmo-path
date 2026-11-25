"""Operating point, abstention band and risk-coverage (protocol Amendment 3 item 4; DEC-12).

- Operating threshold: the highest threshold with sensitivity of at least 90% on the
  calibration split, for active TB (rule: probability >= threshold means screen-positive).
- Abstention band ``[lower, upper)`` around the threshold: answered positive when p >= upper,
  answered negative when p < lower, and in between the image is referred for confirmatory
  testing. Candidate bands are symmetric, half-widths 0 to 0.5 in steps of 0.005 in calibrated
  probability. The risk is the false-negative rate among answered TB cases (missed TB / TB
  answered). Learn-then-Test with fixed-sequence testing: among bands with coverage of at least
  50%, from the widest to the narrowest, a band is accepted while the one-sided 95%
  Clopper-Pearson upper bound of its risk is at most 10% (delta 0.05); testing stops at the
  first band not accepted, and the narrowest accepted band is used. Coverage does not use the
  labels, so restricting to 50% coverage first keeps the guarantee. If no band is accepted,
  the band with coverage of at least 50% and the lowest upper bound is used (ties: the
  narrowest) and ``target_met`` is False.
- The guarantee assumes calibration and test images are exchangeable; on external sets it is
  not expected to hold, and how far it breaks is reported (RQ4).
- Risk-coverage: images ordered by distance from the threshold (most confident first); AURC is
  the mean selective risk (overall error) over all coverage levels.
"""

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

import numpy as np
from numpy.typing import ArrayLike, NDArray

from xray.metrics.classification import both_classes, labels_scores
from xray.metrics.inference import clopper_pearson_upper

MIN_SENSITIVITY: Final = 0.90
TARGET_FNR: Final = 0.10
DELTA: Final = 0.05
MIN_COVERAGE: Final = 0.50
HALF_WIDTH_STEP: Final = 0.005
MAX_HALF_WIDTH: Final = 0.5
REPORTED_COVERAGE: Final = 0.80


class DecisionState(StrEnum):
    SCREEN_POSITIVE = "screen-positive-research"
    SCREEN_NEGATIVE = "screen-negative-research"
    ABSTAIN = "abstain"  # means: refer for confirmatory testing (DEC-12)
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
class BandStats:
    """How a band performs on labelled images. Referred images count as positive in the
    referral-positive sensitivity and specificity."""

    coverage: float
    referral_rate: float
    selective_error: float  # misclassified among answered (0 when nothing is answered)
    answered_tb: int
    missed_tb: int
    selective_fnr: float  # missed / answered TB (0 when no TB is answered)
    fnr_upper_bound: float  # one-sided 95% Clopper-Pearson
    sensitivity_referral_positive: float
    specificity_referral_positive: float


def band_stats(
    y: NDArray[np.int8], p: NDArray[np.float64], lower: float, upper: float, delta: float = DELTA
) -> BandStats:
    negative = p < lower
    positive = p >= upper
    answered = int(negative.sum() + positive.sum())
    errors = int((negative & (y == 1)).sum() + (positive & (y == 0)).sum())
    tb = y == 1
    missed = int((negative & tb).sum())
    answered_tb = int(((negative | positive) & tb).sum())
    return BandStats(
        coverage=answered / y.size,
        referral_rate=1 - answered / y.size,
        selective_error=errors / answered if answered else 0.0,
        answered_tb=answered_tb,
        missed_tb=missed,
        selective_fnr=missed / answered_tb if answered_tb else 0.0,
        fnr_upper_bound=clopper_pearson_upper(missed, answered_tb, 1 - delta),
        sensitivity_referral_positive=float((~negative)[tb].mean()) if tb.any() else 0.0,
        specificity_referral_positive=float(negative[~tb].mean()) if (~tb).any() else 0.0,
    )


@dataclass(frozen=True, slots=True)
class Band:
    lower: float
    upper: float
    half_width: float
    stats: BandStats
    target_met: bool


def candidate_half_widths() -> list[float]:
    steps = round(MAX_HALF_WIDTH / HALF_WIDTH_STEP)
    return [round(k * HALF_WIDTH_STEP, 6) for k in range(steps + 1)]


def abstention_band(
    labels: ArrayLike,
    probabilities: ArrayLike,
    threshold: float,
    target_fnr: float = TARGET_FNR,
    min_coverage: float = MIN_COVERAGE,
    delta: float = DELTA,
) -> Band:
    y, p = labels_scores(labels, probabilities)
    both_classes(y)
    eligible: list[tuple[float, BandStats]] = []
    for half in sorted(candidate_half_widths(), reverse=True):  # widest first
        stats = band_stats(y, p, threshold - half, threshold + half, delta)
        if stats.coverage >= min_coverage:
            eligible.append((half, stats))
    accepted: tuple[float, BandStats] | None = None
    for half, stats in eligible:  # fixed-sequence testing
        if stats.fnr_upper_bound > target_fnr:
            break
        accepted = (half, stats)
    if accepted is not None:
        half, stats = accepted
        return Band(threshold - half, threshold + half, half, stats, True)
    # Half-width 0 always answers everything, so ``eligible`` is never empty.
    half, stats = min(eligible, key=lambda e: (e[1].fnr_upper_bound, e[0]))
    return Band(threshold - half, threshold + half, half, stats, False)


def decide(probability: float, lower: float, upper: float, quality_ok: bool) -> DecisionState:
    if not quality_ok:
        return DecisionState.REJECTED_QUALITY
    if probability >= upper:
        return DecisionState.SCREEN_POSITIVE
    if probability < lower:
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
