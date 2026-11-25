"""Confidence intervals and tests (protocol v1 Section 5; Amendment 1).

- Bootstrap: 2,000 resamples, percentile method, seed 2027, by image, stratified by class (each
  resample draws positives and negatives separately, so every resample has both classes).
- DeLong's test for two correlated AUROCs on the same images, using the fast midrank algorithm
  (Sun and Xu, IEEE Signal Processing Letters 2014).
- Holm's step-down correction.
- Exact (Clopper-Pearson) binomial confidence bounds.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.stats import beta, rankdata

from xray.metrics.classification import both_classes, labels_scores

BOOTSTRAP_RESAMPLES: Final = 2000
BOOTSTRAP_SEED: Final = 2027

Metric = Callable[[NDArray[np.int8], NDArray[np.float64]], float]


@dataclass(frozen=True, slots=True)
class Interval:
    estimate: float
    lower: float
    upper: float


def bootstrap_ci(
    metric: Metric,
    labels: ArrayLike,
    scores: ArrayLike,
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
    level: float = 0.95,
) -> Interval:
    y, s = labels_scores(labels, scores)
    both_classes(y)
    rng = np.random.default_rng(seed)
    pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    values = np.empty(resamples)
    for r in range(resamples):
        index = np.concatenate(
            [rng.choice(pos, pos.size, replace=True), rng.choice(neg, neg.size, replace=True)]
        )
        values[r] = metric(y[index], s[index])
    tail = (1 - level) / 2 * 100
    lower, upper = np.percentile(values, [tail, 100 - tail])
    return Interval(metric(y, s), float(lower), float(upper))


@dataclass(frozen=True, slots=True)
class DeLongResult:
    auc_a: float
    auc_b: float
    difference: float
    standard_error: float
    z: float
    p_value: float


def _placements(
    y: NDArray[np.int8], s: NDArray[np.float64]
) -> tuple[NDArray[np.float64], NDArray[np.float64], float]:
    """Structural components V10 (per positive) and V01 (per negative), and the AUROC."""
    pos, neg = s[y == 1], s[y == 0]
    m, n = pos.size, neg.size
    all_ranks = rankdata(np.concatenate([pos, neg]))
    pos_ranks, neg_ranks = rankdata(pos), rankdata(neg)
    v10 = (all_ranks[:m] - pos_ranks) / n
    v01 = 1.0 - (all_ranks[m:] - neg_ranks) / m
    auc = float(v10.mean())
    return v10, v01, auc


def delong_test(labels: ArrayLike, scores_a: ArrayLike, scores_b: ArrayLike) -> DeLongResult:
    """Two-sided test of AUROC(a) = AUROC(b) on the same images."""
    y, a = labels_scores(labels, scores_a)
    _, b = labels_scores(labels, scores_b)
    both_classes(y)
    v10_a, v01_a, auc_a = _placements(y, a)
    v10_b, v01_b, auc_b = _placements(y, b)
    s10 = np.cov(np.vstack([v10_a, v10_b]))
    s01 = np.cov(np.vstack([v01_a, v01_b]))
    covariance = s10 / v10_a.size + s01 / v01_a.size
    variance = float(covariance[0, 0] + covariance[1, 1] - 2 * covariance[0, 1])
    difference = auc_a - auc_b
    if variance <= 0:
        return DeLongResult(auc_a, auc_b, difference, 0.0, 0.0, 1.0)
    se = math.sqrt(variance)
    z = difference / se
    return DeLongResult(auc_a, auc_b, difference, se, z, math.erfc(abs(z) / math.sqrt(2)))


def holm(p_values: Sequence[float]) -> list[float]:
    """Holm-adjusted p-values, in the input order."""
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted = [0.0] * len(p_values)
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, (len(p_values) - rank) * p_values[index])
        adjusted[index] = min(1.0, running)
    return adjusted


def clopper_pearson_upper(successes: int, trials: int, level: float = 0.95) -> float:
    """One-sided exact upper bound of a proportion at ``level`` (1.0 when there are no trials)."""
    _check_counts(successes, trials)
    if trials == 0 or successes == trials:
        return 1.0
    return float(beta.ppf(level, successes + 1, trials - successes))


def clopper_pearson(successes: int, trials: int, level: float = 0.95) -> tuple[float, float]:
    """Two-sided exact interval of a proportion at ``level``."""
    _check_counts(successes, trials)
    if trials == 0:
        return 0.0, 1.0
    tail = (1 - level) / 2
    lower = 0.0 if successes == 0 else float(beta.ppf(tail, successes, trials - successes + 1))
    upper = (
        1.0 if successes == trials else float(beta.ppf(1 - tail, successes + 1, trials - successes))
    )
    return lower, upper


def _check_counts(successes: int, trials: int) -> None:
    if trials < 0 or not 0 <= successes <= trials:
        raise ValueError("need 0 <= successes <= trials")
