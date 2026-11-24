"""Temperature scaling on the calibration split only (protocol v1 Section 4 item 6).

For a binary logit ``z`` the calibrated probability is ``sigmoid(z / T)``. ``T`` minimises the
mean negative log-likelihood on the calibration split, searched over log T in [-3, 3]
(T from about 0.05 to 20), which keeps the fit well posed.
"""

import math
from typing import Final

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.optimize import minimize_scalar

from xray.metrics.classification import both_classes, labels_scores

LOG_T_BOUNDS: Final = (-3.0, 3.0)
EPSILON: Final = 1e-7


def logit(probabilities: ArrayLike) -> NDArray[np.float64]:
    p = np.clip(np.asarray(probabilities, dtype=np.float64), EPSILON, 1 - EPSILON)
    result: NDArray[np.float64] = np.log(p) - np.log1p(-p)
    return result


def sigmoid(z: ArrayLike) -> NDArray[np.float64]:
    values = np.asarray(z, dtype=np.float64)
    result: NDArray[np.float64] = np.exp(-np.logaddexp(0.0, -values))
    return result


def _nll(z: NDArray[np.float64], y: NDArray[np.int8], temperature: float) -> float:
    scaled = z / temperature
    return float(np.mean(np.logaddexp(0.0, scaled) - y * scaled))


def fit_temperature(labels: ArrayLike, logits: ArrayLike) -> float:
    y, z = labels_scores(labels, logits)
    both_classes(y)
    result = minimize_scalar(
        lambda log_t: _nll(z, y, math.exp(log_t)),
        bounds=LOG_T_BOUNDS,
        method="bounded",
        options={"xatol": 1e-6},
    )
    return math.exp(float(result.x))


def apply_temperature(logits: ArrayLike, temperature: float) -> NDArray[np.float64]:
    if temperature <= 0:
        raise ValueError("temperature must be positive")
    return sigmoid(np.asarray(logits, dtype=np.float64) / temperature)
