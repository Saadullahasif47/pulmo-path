"""Image loading and geometry shared by training and evaluation (protocol v1 Section 4 item 1).

Images become grayscale float32 in [0, 1] and are letterboxed to a square (aspect ratio kept,
zero padding centred). The same transform applies to masks and boxes, so geometry stays aligned.
Nothing is ever flipped.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np
from numpy.typing import NDArray
from PIL import Image

from xray.zones.geometry import Box
from xray.zones.weak_labels import TbBox

IMAGE_SIZE: Final = 512

Gray = NDArray[np.float32]


def load_grayscale(path: Path) -> Gray:
    with Image.open(path) as image:
        if image.mode in ("I;16", "I;16B", "I"):
            pixels = np.asarray(image, dtype=np.float32)
            top = float(pixels.max()) or 1.0
            normalised: Gray = np.clip(pixels / np.float32(top), 0.0, 1.0).astype(np.float32)
            return normalised
        scaled: Gray = np.asarray(image.convert("L"), dtype=np.float32) / np.float32(255.0)
        return scaled


@dataclass(frozen=True, slots=True)
class Letterbox:
    """How an image of ``source_shape`` maps onto a ``size`` x ``size`` canvas."""

    source_shape: tuple[int, int]
    size: int
    scale: float
    pad_top: int
    pad_left: int

    @classmethod
    def for_shape(cls, shape: tuple[int, int], size: int = IMAGE_SIZE) -> "Letterbox":
        rows, cols = shape
        scale = size / max(rows, cols)
        new_rows, new_cols = round(rows * scale), round(cols * scale)
        return cls(shape, size, scale, (size - new_rows) // 2, (size - new_cols) // 2)

    def _resized(self) -> tuple[int, int]:
        rows, cols = self.source_shape
        return round(rows * self.scale), round(cols * self.scale)

    def apply(self, pixels: Gray) -> Gray:
        rows, cols = self._resized()
        resized = Image.fromarray(pixels.astype(np.float32)).resize(
            (cols, rows), Image.Resampling.BILINEAR
        )
        canvas = np.zeros((self.size, self.size), dtype=np.float32)
        canvas[self.pad_top : self.pad_top + rows, self.pad_left : self.pad_left + cols] = (
            np.asarray(resized, dtype=np.float32)
        )
        return canvas

    def apply_mask(self, mask: NDArray[np.bool_]) -> NDArray[np.bool_]:
        rows, cols = self._resized()
        image = Image.fromarray(mask.astype(np.uint8) * 255)
        resized = np.asarray(image.resize((cols, rows), Image.Resampling.NEAREST)) > 127
        canvas = np.zeros((self.size, self.size), dtype=np.bool_)
        canvas[self.pad_top : self.pad_top + rows, self.pad_left : self.pad_left + cols] = resized
        return canvas

    def apply_boxes(self, boxes: list[TbBox]) -> list[TbBox]:
        return [
            TbBox(
                b.x * self.scale + self.pad_left,
                b.y * self.scale + self.pad_top,
                b.width * self.scale,
                b.height * self.scale,
            )
            for b in boxes
        ]

    def to_source_box(self, box: Box) -> Box:
        """Map a box on the letterboxed canvas back to source-image pixels (clipped)."""
        rows, cols = self.source_shape

        def back(value: int, pad: int, limit: int) -> int:
            return min(limit, max(0, round((value - pad) / self.scale)))

        return Box(
            top=back(box.top, self.pad_top, rows),
            left=back(box.left, self.pad_left, cols),
            bottom=back(box.bottom, self.pad_top, rows),
            right=back(box.right, self.pad_left, cols),
        )


def crop(pixels: Gray, box: Box) -> Gray:
    return pixels[box.top : box.bottom, box.left : box.right]


BORDER_SHARE: Final = 0.05  # Pakistani-set check: each side's outer 5% (Amendment 4 item 4)


def blank_border(pixels: Gray, share: float) -> Gray:
    """A copy with the outer ``share`` of each side set to 0 (black).

    Blanking instead of cutting keeps every crop box valid in source-image pixels.
    """
    if not 0 <= share < 0.5:
        raise ValueError("border share must be in [0, 0.5)")
    out = pixels.copy()
    rows, cols = out.shape
    top, side = round(share * rows), round(share * cols)
    if top:
        out[:top] = 0
        out[rows - top :] = 0
    if side:
        out[:, :side] = 0
        out[:, cols - side :] = 0
    return out


def equalise_histogram(pixels: Gray, bins: int = 256) -> Gray:
    """Global histogram equalisation of a [0, 1] grayscale image (Paper 1b arms C and D)."""
    levels = np.clip((pixels * (bins - 1)).round().astype(np.int64), 0, bins - 1)
    counts = np.bincount(levels.ravel(), minlength=bins)
    cdf = np.cumsum(counts).astype(np.float64)
    low = cdf[counts > 0][0]
    if cdf[-1] == low:
        return np.zeros_like(pixels, dtype=np.float32)  # one grey level: nothing to spread
    table = (cdf - low) / (cdf[-1] - low)
    equalised: Gray = np.clip(table[levels], 0.0, 1.0).astype(np.float32)
    return equalised
