"""Screening metrics (protocol v1 Section 5): AUROC, operating-point sensitivity and specificity,
ECE and Brier score. Labels are 0/1; scores are any real values (higher means more likely TB);
probabilities are in [0, 1]."""

from typing import Final

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.stats import rankdata

ECE_BINS: Final = 15


def labels_scores(
    labels: ArrayLike, scores: ArrayLike
) -> tuple[NDArray[np.int8], NDArray[np.float64]]:
    y = np.asarray(labels)
    s = np.asarray(scores, dtype=np.float64)
    if y.ndim != 1 or s.shape != y.shape:
        raise ValueError("labels and scores must be 1-D and the same length")
    if not np.isin(y, (0, 1)).all():
        raise ValueError("labels must be 0 or 1")
    if not np.isfinite(s).all():
        raise ValueError("scores must be finite")
    return y.astype(np.int8), s


def both_classes(y: NDArray[np.int8]) -> None:
    if y.min() == y.max():
        raise ValueError("both classes are needed")


def auroc(labels: ArrayLike, scores: ArrayLike) -> float:
    """Area under the ROC curve (Mann-Whitney U, ties counted as one half)."""
    y, s = labels_scores(labels, scores)
    both_classes(y)
    ranks = rankdata(s)
    n_pos = int(y.sum())
    n_neg = y.size - n_pos
    return float((ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def sensitivity_specificity(
    labels: ArrayLike, scores: ArrayLike, threshold: float
) -> tuple[float, float]:
    """(sensitivity, specificity) of the rule "score >= threshold means positive"."""
    y, s = labels_scores(labels, scores)
    both_classes(y)
    positive = s >= threshold
    return float(positive[y == 1].mean()), float((~positive)[y == 0].mean())


def _operating_points(y: NDArray[np.int8], s: NDArray[np.float64]) -> NDArray[np.float64]:
    """Rows of (threshold, sensitivity, specificity) for every distinct threshold."""
    thresholds = np.concatenate([np.unique(s), [np.inf]])
    pos, neg = s[y == 1], s[y == 0]
    sens = (pos[None, :] >= thresholds[:, None]).mean(axis=1)
    spec = (neg[None, :] < thresholds[:, None]).mean(axis=1)
    return np.column_stack([thresholds, sens, spec])


def sensitivity_at_specificity(labels: ArrayLike, scores: ArrayLike, specificity: float) -> float:
    """The best sensitivity among thresholds whose specificity is at least ``specificity``."""
    y, s = labels_scores(labels, scores)
    both_classes(y)
    points = _operating_points(y, s)
    return float(points[points[:, 2] >= specificity, 1].max())


def specificity_at_sensitivity(labels: ArrayLike, scores: ArrayLike, sensitivity: float) -> float:
    """The best specificity among thresholds whose sensitivity is at least ``sensitivity``."""
    y, s = labels_scores(labels, scores)
    both_classes(y)
    points = _operating_points(y, s)
    return float(points[points[:, 1] >= sensitivity, 2].max())


def _probabilities(
    labels: ArrayLike, probabilities: ArrayLike
) -> tuple[NDArray[np.int8], NDArray[np.float64]]:
    y, p = labels_scores(labels, probabilities)
    if p.min() < 0 or p.max() > 1:
        raise ValueError("probabilities must be in [0, 1]")
    return y, p


def expected_calibration_error(
    labels: ArrayLike, probabilities: ArrayLike, bins: int = ECE_BINS
) -> float:
    """Sum over equal-width bins of (bin share) x |observed rate - mean probability|.

    Bins are [0, 1/b), ..., [(b-1)/b, 1]; the last bin includes 1.
    """
    y, p = _probabilities(labels, probabilities)
    index = np.minimum((p * bins).astype(np.int64), bins - 1)
    total = 0.0
    for b in range(bins):
        members = index == b
        if members.any():
            total += members.mean() * abs(float(y[members].mean()) - float(p[members].mean()))
    return total


def brier_score(labels: ArrayLike, probabilities: ArrayLike) -> float:
    y, p = _probabilities(labels, probabilities)
    return float(np.mean((p - y) ** 2))
