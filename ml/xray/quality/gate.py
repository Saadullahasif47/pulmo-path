"""Quality and out-of-distribution gate measures (protocol v1 Section 4 item 8).

Thresholds come from the validation split and are frozen as JSON before any external run:
blur fails below the 1st percentile of the variance of the Laplacian, glare above the 99th
percentile of the saturated fraction, and out-of-distribution above the 99th percentile of the
Mahalanobis distance of the embedding. A failed lung-mask check fails the gate too.
"""

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Final

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import ndimage

BLUR_PERCENTILE: Final = 1.0
GLARE_PERCENTILE: Final = 99.0
OOD_PERCENTILE: Final = 99.0
SATURATION_LEVEL: Final = 250 / 255
SHRINKAGE: Final = 1e-3  # ridge added to the covariance, scaled by its mean variance

_LAPLACIAN: Final = np.array([[0.0, 1.0, 0.0], [1.0, -4.0, 1.0], [0.0, 1.0, 0.0]])


def _image(pixels: ArrayLike) -> NDArray[np.float64]:
    image = np.asarray(pixels, dtype=np.float64)
    if image.ndim != 2:
        raise ValueError("expected a 2-D grayscale image scaled to [0, 1]")
    if image.min() < 0 or image.max() > 1:
        raise ValueError("pixels must be scaled to [0, 1]")
    return image


def laplacian_variance(pixels: ArrayLike) -> float:
    """Sharpness: low values mean a blurred image."""
    return float(ndimage.convolve(_image(pixels), _LAPLACIAN, mode="reflect").var())


def glare_fraction(pixels: ArrayLike) -> float:
    """Share of saturated pixels (at or above 250 of 255)."""
    return float((_image(pixels) >= SATURATION_LEVEL).mean())


@dataclass(frozen=True, slots=True)
class EmbeddingModel:
    mean: NDArray[np.float64]
    precision: NDArray[np.float64]

    @classmethod
    def fit(cls, embeddings: ArrayLike) -> "EmbeddingModel":
        data = np.asarray(embeddings, dtype=np.float64)
        if data.ndim != 2 or data.shape[0] <= data.shape[1]:
            raise ValueError("need more embeddings than dimensions")
        covariance = np.cov(data, rowvar=False)
        ridge = SHRINKAGE * float(np.trace(covariance)) / covariance.shape[0]
        precision = np.linalg.inv(covariance + ridge * np.eye(covariance.shape[0]))
        return cls(data.mean(axis=0), precision)

    def distance(self, embeddings: ArrayLike) -> NDArray[np.float64]:
        delta = np.atleast_2d(np.asarray(embeddings, dtype=np.float64)) - self.mean
        squared = np.einsum("ij,jk,ik->i", delta, self.precision, delta)
        result: NDArray[np.float64] = np.sqrt(np.maximum(squared, 0.0))
        return result


@dataclass(frozen=True, slots=True)
class GateThresholds:
    blur_min: float
    glare_max: float
    ood_max: float

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True) + "\n"

    @classmethod
    def from_json(cls, text: str) -> "GateThresholds":
        values = json.loads(text)
        return cls(float(values["blur_min"]), float(values["glare_max"]), float(values["ood_max"]))


def fit_thresholds(
    blur: Sequence[float], glare: Sequence[float], ood: Sequence[float]
) -> GateThresholds:
    """Thresholds from the validation split's measures."""
    return GateThresholds(
        blur_min=float(np.percentile(blur, BLUR_PERCENTILE)),
        glare_max=float(np.percentile(glare, GLARE_PERCENTILE)),
        ood_max=float(np.percentile(ood, OOD_PERCENTILE)),
    )


@dataclass(frozen=True, slots=True)
class GateResult:
    passed: bool
    reasons: tuple[str, ...]


def apply_gate(
    thresholds: GateThresholds,
    blur: float,
    glare: float,
    ood: float,
    mask_ok: bool,
    mask_reason: str | None = None,
) -> GateResult:
    reasons = []
    if blur < thresholds.blur_min:
        reasons.append("blurred")
    if glare > thresholds.glare_max:
        reasons.append("glare")
    if ood > thresholds.ood_max:
        reasons.append("out_of_distribution")
    if not mask_ok:
        reasons.append(mask_reason or "lung_mask_failed")
    return GateResult(not reasons, tuple(reasons))
