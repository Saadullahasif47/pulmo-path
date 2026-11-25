"""Pakistani-set checks (protocol Amendment 3 item 8; Amendment 4 item 4; DEC-22).

The label source of this set is undocumented and a 2026 preprint found its labels predictable
from intensity alone, so before any result is read we measure how far non-clinical image
properties predict the label:

- per image: size (rows, columns, aspect ratio), the outer border (the outer 5% of each side:
  mean, standard deviation, share of near-black and near-white pixels) and overall intensity
  (mean, standard deviation, 1st, 50th and 99th percentiles);
- their distributions by class (median and interquartile range);
- a shortcut probe: L2-regularised logistic regression (lambda 1, standardised features) on
  those features only, with 5-fold stratified cross-validation at seed 2027; the out-of-fold
  AUROC is reported for all features together and for each group alone. An AUROC well above 0.5
  means the label can be told from image properties that are not lung findings.

Plain NumPy and SciPy (ADR-004): no PyTorch.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import minimize

from xray.data.images import BORDER_SHARE, Gray
from xray.metrics.classification import auroc

FOLDS: Final = 5
PROBE_SEED: Final = 2027
L2: Final = 1.0
DARK: Final = 0.02
BRIGHT: Final = 0.98
GROUPS: Final[Mapping[str, tuple[str, ...]]] = {
    "size": ("rows", "cols", "aspect"),
    "border": ("border_mean", "border_std", "border_dark", "border_bright"),
    "intensity": ("mean", "std", "p01", "p50", "p99"),
}
FEATURES: Final = tuple(name for group in GROUPS.values() for name in group)


def _border(pixels: Gray, share: float) -> NDArray[np.float32]:
    rows, cols = pixels.shape
    top, side = max(1, round(share * rows)), max(1, round(share * cols))
    frame = np.ones(pixels.shape, dtype=np.bool_)
    frame[top : rows - top, side : cols - side] = False
    values: NDArray[np.float32] = pixels[frame]
    return values


def image_features(pixels: Gray, share: float = BORDER_SHARE) -> dict[str, float]:
    if pixels.ndim != 2 or min(pixels.shape) < 8:
        raise ValueError("expected a 2-D grayscale image at least 8 pixels each way")
    rows, cols = pixels.shape
    border = _border(pixels, share)
    p01, p50, p99 = np.percentile(pixels, [1, 50, 99])
    return {
        "rows": float(rows),
        "cols": float(cols),
        "aspect": cols / rows,
        "border_mean": float(border.mean()),
        "border_std": float(border.std()),
        "border_dark": float((border <= DARK).mean()),
        "border_bright": float((border >= BRIGHT).mean()),
        "mean": float(pixels.mean()),
        "std": float(pixels.std()),
        "p01": float(p01),
        "p50": float(p50),
        "p99": float(p99),
    }


def _fit_logistic(x: NDArray[np.float64], y: NDArray[np.int8]) -> NDArray[np.float64]:
    design = np.column_stack([np.ones(len(x)), x])

    def loss(w: NDArray[np.float64]) -> tuple[float, NDArray[np.float64]]:
        z = design @ w
        p = np.exp(-np.logaddexp(0.0, -z))
        penalty = 0.5 * L2 * float(w[1:] @ w[1:])
        value = float(np.mean(np.logaddexp(0.0, z) - y * z)) + penalty / len(y)
        grad = design.T @ (p - y) / len(y)
        grad[1:] += L2 * w[1:] / len(y)
        return value, grad

    found = minimize(loss, np.zeros(design.shape[1]), jac=True, method="L-BFGS-B")
    weights: NDArray[np.float64] = found.x
    return weights


def stratified_folds(
    y: NDArray[np.int8], folds: int = FOLDS, seed: int = PROBE_SEED
) -> NDArray[np.int64]:
    rng = np.random.default_rng(seed)
    fold = np.empty(y.size, dtype=np.int64)
    for value in (0, 1):
        members = rng.permutation(np.flatnonzero(y == value))
        fold[members] = np.arange(members.size) % folds
    return fold


def probe_auroc(x: NDArray[np.float64], y: NDArray[np.int8], folds: int = FOLDS) -> float:
    """Out-of-fold AUROC of the logistic probe on features ``x`` (images x features)."""
    if x.ndim != 2 or x.shape[0] != y.size:
        raise ValueError("one feature row per image")
    if min(int(y.sum()), int(y.size - y.sum())) < folds:
        raise ValueError("each class needs at least one image per fold")
    fold = stratified_folds(y, folds)
    out = np.empty(y.size)
    for k in range(folds):
        train, test = fold != k, fold == k
        mean, std = x[train].mean(axis=0), x[train].std(axis=0)
        std[std == 0] = 1.0
        weights = _fit_logistic((x[train] - mean) / std, y[train])
        out[test] = np.column_stack([np.ones(int(test.sum())), (x[test] - mean) / std]) @ weights
    return auroc(y, out)


@dataclass(frozen=True)
class ShortcutReport:
    images: int
    positives: int
    distributions: dict[str, dict[str, list[float]]]
    probe_auroc: dict[str, float]


def shortcut_report(
    features: Sequence[Mapping[str, float]], labels: Sequence[int]
) -> ShortcutReport:
    y = np.asarray(labels, dtype=np.int8)
    x = np.array([[f[name] for name in FEATURES] for f in features], dtype=np.float64)
    distributions: dict[str, dict[str, list[float]]] = {}
    for column, name in enumerate(FEATURES):
        distributions[name] = {
            label: [float(v) for v in np.percentile(x[y == value, column], [25, 50, 75])]
            for label, value in (("normal", 0), ("tb", 1))
        }
    probes = {"all": probe_auroc(x, y)}
    for group, names in GROUPS.items():
        columns = [FEATURES.index(name) for name in names]
        probes[group] = probe_auroc(x[:, columns], y)
    return ShortcutReport(int(y.size), int(y.sum()), distributions, probes)
