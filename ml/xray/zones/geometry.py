"""Lung-mask checks, the lung crop and the six zones (protocol v1 Section 4 items 2 and 5).

Images are frontal PA/AP views in radiological convention: the patient's right lung is on the
left of the image. Each lung is split into upper, middle and lower thirds of its own height
(RU, RM, RL, LU, LM, LL). Masks are never flipped, so left and right always stay correct.
"""

from dataclasses import dataclass
from typing import Final, Literal

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

Zone = Literal["RU", "RM", "RL", "LU", "LM", "LL"]
ZONES: Final[tuple[Zone, ...]] = ("RU", "RM", "RL", "LU", "LM", "LL")
MIN_LUNG_FRACTION: Final = 0.15
MAX_LUNG_FRACTION: Final = 0.70
MIN_COMPONENT_FRACTION: Final = 0.01  # smaller blobs are noise, not a lung
CROP_MARGIN: Final = 0.05

Mask = NDArray[np.bool_]


@dataclass(frozen=True, slots=True)
class MaskCheck:
    ok: bool
    reason: str | None
    lung_fraction: float
    lungs_found: int


@dataclass(frozen=True, slots=True)
class Box:
    """Pixel rows ``top:bottom`` and columns ``left:right`` (end exclusive)."""

    top: int
    left: int
    bottom: int
    right: int


def _lungs(mask: Mask) -> list[Mask]:
    """Connected components above the noise size, largest first."""
    labelled, count = ndimage.label(mask)
    minimum = MIN_COMPONENT_FRACTION * mask.size
    components = [labelled == index for index in range(1, count + 1)]
    return sorted((c for c in components if int(c.sum()) >= minimum), key=lambda c: -int(c.sum()))


def check_mask(mask: Mask) -> MaskCheck:
    """A usable mask has exactly two lungs covering 15-70% of the image."""
    if mask.ndim != 2:
        raise ValueError("expected a 2-D mask")
    fraction = float(mask.mean())
    lungs = len(_lungs(mask))
    reason = None
    if lungs != 2:
        reason = "two_lungs_not_found"
    elif fraction < MIN_LUNG_FRACTION:
        reason = "lungs_too_small"
    elif fraction > MAX_LUNG_FRACTION:
        reason = "lungs_too_large"
    return MaskCheck(reason is None, reason, fraction, lungs)


def lung_crop_box(mask: Mask, margin: float = CROP_MARGIN) -> Box:
    """Bounding box of both lungs plus ``margin`` of the image size on every side."""
    rows = np.flatnonzero(mask.any(axis=1))
    cols = np.flatnonzero(mask.any(axis=0))
    if rows.size == 0:
        raise ValueError("empty mask")
    height, width = mask.shape
    pad_rows, pad_cols = round(margin * height), round(margin * width)
    return Box(
        top=max(0, int(rows[0]) - pad_rows),
        left=max(0, int(cols[0]) - pad_cols),
        bottom=min(height, int(rows[-1]) + 1 + pad_rows),
        right=min(width, int(cols[-1]) + 1 + pad_cols),
    )


def _thirds(lung: Mask) -> tuple[Mask, Mask, Mask]:
    rows = np.flatnonzero(lung.any(axis=1))
    top, height = int(rows[0]), int(rows[-1]) - int(rows[0]) + 1
    first, second = top + round(height / 3), top + round(2 * height / 3)
    index = np.arange(lung.shape[0])[:, None]
    return (
        lung & (index < first),
        lung & (index >= first) & (index < second),
        lung & (index >= second),
    )


def zone_masks(mask: Mask) -> dict[Zone, Mask]:
    """The six zone masks; the mask must pass ``check_mask``."""
    check = check_mask(mask)
    if not check.ok:
        raise ValueError(f"mask not usable: {check.reason}")
    lungs = _lungs(mask)[:2]
    centre_columns = [float(np.flatnonzero(lung.any(axis=0)).mean()) for lung in lungs]
    patient_right, patient_left = (
        (lungs[0], lungs[1]) if centre_columns[0] < centre_columns[1] else (lungs[1], lungs[0])
    )
    ru, rm, rl = _thirds(patient_right)
    lu, lm, ll = _thirds(patient_left)
    return {"RU": ru, "RM": rm, "RL": rl, "LU": lu, "LM": lm, "LL": ll}
