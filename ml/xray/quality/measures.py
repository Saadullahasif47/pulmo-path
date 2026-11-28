"""Image-level quality measures for the gate, computed the same way for every image set.

Implementation detail fixed on 2026-11-29, before any external image was scored (decision log):
blur and glare are measured on the grayscale image (0-1) resized so that its longer side is 512
pixels, the model's input size, **without** the letterbox padding, which would add flat borders
to every image and change both measures. The view is the model's letterboxed input with the
padding cut away, so the resize is exactly the model's. Plain NumPy and Pillow, no PyTorch.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np
from numpy.typing import NDArray

from xray.data.images import IMAGE_SIZE, Letterbox, load_grayscale
from xray.quality.gate import glare_fraction, laplacian_variance

TSV_HEADER: Final = "image\tblur\tglare\tmask_ok\tmask_reason"


def gate_view(pixels: NDArray[np.float32], longest: int = IMAGE_SIZE) -> NDArray[np.float64]:
    """The model's own letterboxed input with the padding cut away (same resize, no borders)."""
    box = Letterbox.for_shape((int(pixels.shape[0]), int(pixels.shape[1])), longest)
    rows, cols = round(pixels.shape[0] * box.scale), round(pixels.shape[1] * box.scale)
    canvas = box.apply(pixels)
    view = canvas[box.pad_top : box.pad_top + rows, box.pad_left : box.pad_left + cols]
    return np.clip(view.astype(np.float64), 0.0, 1.0)


@dataclass(frozen=True, slots=True)
class Measures:
    image: str
    blur: float
    glare: float
    mask_ok: bool
    mask_reason: str


def measure(path: Path) -> tuple[float, float]:
    view = gate_view(load_grayscale(path))
    return laplacian_variance(view), glare_fraction(view)


def render(rows: Sequence[Measures]) -> str:
    lines = [TSV_HEADER]
    lines += [
        f"{r.image}\t{r.blur:.10g}\t{r.glare:.10g}\t{int(r.mask_ok)}\t{r.mask_reason}" for r in rows
    ]
    return "\n".join(lines) + "\n"


def read(text: str) -> Iterator[Measures]:
    lines = text.splitlines()
    if not lines or lines[0] != TSV_HEADER:
        raise ValueError("not a quality-measures file")
    for line in lines[1:]:
        image, blur, glare, mask_ok, reason = line.split("\t")
        yield Measures(image, float(blur), float(glare), mask_ok == "1", reason)
