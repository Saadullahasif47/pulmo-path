"""CheXmask lung masks for segmentation training (protocol v1 Section 2; Amendment 2).

PhysioNet has one CSV per source dataset: the image ID in the first column (``Image Index`` in
``ChestX-Ray8.csv``, checked on 2026-11-26), then ``Dice RCA (Mean)``, ``Dice RCA (Max)``,
``Landmarks``, ``Left Lung``, ``Right Lung``, ``Heart``, ``Height`` and ``Width``, with masks in
run-length encoding (RLE). Columns are read by name, the ID by position. The RLE layout is not
spelled out, so ``decode_rle`` reads the common form (row-major, 1-based ``start length`` pairs) and
``verified_lung_mask`` checks every decoded mask: two lungs of plausible size, side by side,
with the patient's left lung on the image's right. A wrong layout scrambles the shapes and
fails loudly.
"""

import csv
import io
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

from xray.zones.geometry import check_mask

MIN_DICE_RCA_MEAN: Final = 0.7  # quality floor from the source register (S4)
MIN_VERTICAL_OVERLAP: Final = 0.5  # share of the shorter lung's rows the two lungs must share
REQUIRED_COLUMNS: Final = ("Dice RCA (Mean)", "Left Lung", "Right Lung", "Height", "Width")


@dataclass(frozen=True, slots=True)
class MaskRow:
    image_id: str
    dice_rca_mean: float
    left_rle: str
    right_rle: str
    height: int
    width: int


def decode_rle(rle: str, height: int, width: int) -> NDArray[np.bool_]:
    values = [int(v) for v in rle.split()]
    if len(values) % 2:
        raise ValueError("RLE must hold start/length pairs")
    flat = np.zeros(height * width, dtype=np.bool_)
    for start, length in zip(values[0::2], values[1::2], strict=True):
        if start < 1 or length < 0 or start - 1 + length > flat.size:
            raise ValueError("RLE run outside the mask")
        flat[start - 1 : start - 1 + length] = True
    return flat.reshape(height, width)


def read_rows(csv_text: str) -> Iterator[MaskRow]:
    reader = csv.DictReader(io.StringIO(csv_text))
    if reader.fieldnames is None:
        raise ValueError("empty CheXmask CSV")
    missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
    if missing:
        raise ValueError(f"CheXmask CSV lacks columns {missing}; found {reader.fieldnames}")
    id_column = reader.fieldnames[0]
    for row in reader:
        yield MaskRow(
            image_id=row[id_column],
            dice_rca_mean=float(row["Dice RCA (Mean)"]),
            left_rle=row["Left Lung"],
            right_rle=row["Right Lung"],
            height=int(row["Height"]),
            width=int(row["Width"]),
        )


class MaskLayoutError(ValueError):
    """A decoded mask does not look like two lungs in radiological convention."""


def verified_lung_mask(row: MaskRow) -> NDArray[np.bool_]:
    left = decode_rle(row.left_rle, row.height, row.width)
    right = decode_rle(row.right_rle, row.height, row.width)
    if not left.any() or not right.any():
        raise MaskLayoutError(f"{row.image_id}: an empty lung mask")
    left_cols, right_cols = np.flatnonzero(left.any(axis=0)), np.flatnonzero(right.any(axis=0))
    left_rows, right_rows = np.flatnonzero(left.any(axis=1)), np.flatnonzero(right.any(axis=1))
    # Radiological convention: the patient's left lung appears on the right of the image.
    if left_cols.mean() <= right_cols.mean():
        raise MaskLayoutError(f"{row.image_id}: left lung is not on the image's right side")
    # The lungs sit side by side: no shared columns, and mostly the same rows. A transposed
    # (column-major) misreading stacks them vertically and fails here.
    if left_cols[0] <= right_cols[-1]:
        raise MaskLayoutError(f"{row.image_id}: lungs overlap horizontally")
    shared = min(left_rows[-1], right_rows[-1]) - max(left_rows[0], right_rows[0]) + 1
    shorter = min(left_rows.size, right_rows.size)
    if shared < MIN_VERTICAL_OVERLAP * shorter:
        raise MaskLayoutError(f"{row.image_id}: lungs are not side by side")
    mask = left | right
    check = check_mask(mask)
    if not check.ok:
        raise MaskLayoutError(f"{row.image_id}: {check.reason}")
    return mask
