"""Per-zone agreement between two binary readings (RQ3; protocol Amendment 3 item 6).

Cohen's kappa alone misleads when a zone is rarely involved, so every zone also reports PABAK
(prevalence-adjusted bias-adjusted kappa, ``2 * observed agreement - 1``; Byrt, Bishop and
Carlin, J Clin Epidemiol 1993) and the prevalence of involvement in each reading. Kappa's 95% CI
is a percentile bootstrap by image (2,000 resamples, seed 2027).
"""

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from xray.metrics.inference import BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED


def _binary(values: ArrayLike) -> NDArray[np.int8]:
    array = np.asarray(values)
    if array.ndim != 1 or not np.isin(array, (0, 1)).all():
        raise ValueError("readings must be 1-D and 0 or 1")
    return array.astype(np.int8)


def cohen_kappa(a: ArrayLike, b: ArrayLike) -> float:
    """Cohen's kappa; 1.0 when both readings are identical and constant (no disagreement)."""
    x, y = _binary(a), _binary(b)
    if x.shape != y.shape or x.size == 0:
        raise ValueError("readings must be the same non-zero length")
    observed = float((x == y).mean())
    px, py = float(x.mean()), float(y.mean())
    expected = px * py + (1 - px) * (1 - py)
    if expected == 1.0:
        return 1.0 if observed == 1.0 else 0.0
    return (observed - expected) / (1 - expected)


def pabak(a: ArrayLike, b: ArrayLike) -> float:
    x, y = _binary(a), _binary(b)
    if x.shape != y.shape or x.size == 0:
        raise ValueError("readings must be the same non-zero length")
    return 2 * float((x == y).mean()) - 1


@dataclass(frozen=True, slots=True)
class Agreement:
    images: int
    kappa: float
    kappa_lower: float
    kappa_upper: float
    pabak: float
    prevalence_a: float
    prevalence_b: float


def agreement(
    a: ArrayLike, b: ArrayLike, resamples: int = BOOTSTRAP_RESAMPLES, seed: int = BOOTSTRAP_SEED
) -> Agreement:
    x, y = _binary(a), _binary(b)
    kappa = cohen_kappa(x, y)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, x.size, size=(resamples, x.size))
    values = np.array([cohen_kappa(x[d], y[d]) for d in draws])
    lower, upper = np.percentile(values, [2.5, 97.5])
    return Agreement(
        int(x.size),
        kappa,
        float(lower),
        float(upper),
        pabak(x, y),
        float(x.mean()),
        float(y.mean()),
    )
