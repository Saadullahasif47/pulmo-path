"""Weak zone labels from TBX11K TB boxes (protocol Amendment 3 item 6; decision DEC-13).

A zone is involved when the boxes, intersected with the lung mask, cover at least a pre-set share
of the zone's mask area: 10%, with 5, 20, 30 and 50% as the sensitivity analysis. Zone masks lie
inside the lung mask, so counting box pixels inside the zone is that intersection. The primary
channel uses active-TB boxes only; inactive-TB boxes give a separate channel. Boxes are COCO
``[x, y, width, height]`` in pixels of the image the mask belongs to; ``scale_boxes`` moves them
between image sizes.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np

from xray.zones.geometry import ZONES, Mask, Zone

PRIMARY_SHARE: Final = 0.10
SHARE_GRID: Final = (0.05, 0.10, 0.20, 0.30, 0.50)


@dataclass(frozen=True, slots=True)
class TbBox:
    x: float
    y: float
    width: float
    height: float

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("box width and height must be positive")


def scale_boxes(
    boxes: Sequence[TbBox], from_shape: tuple[int, int], to_shape: tuple[int, int]
) -> list[TbBox]:
    """Rescale boxes from an image of ``from_shape`` (rows, cols) to ``to_shape``."""
    sy, sx = to_shape[0] / from_shape[0], to_shape[1] / from_shape[1]
    return [TbBox(b.x * sx, b.y * sy, b.width * sx, b.height * sy) for b in boxes]


def boxes_mask(shape: tuple[int, int], boxes: Sequence[TbBox]) -> Mask:
    """Pixels covered by any box (a pixel counts when any part of it is inside)."""
    covered = np.zeros(shape, dtype=np.bool_)
    rows, cols = shape
    for box in boxes:
        top, left = max(0, math.floor(box.y)), max(0, math.floor(box.x))
        bottom = min(rows, math.ceil(box.y + box.height))
        right = min(cols, math.ceil(box.x + box.width))
        if bottom > top and right > left:
            covered[top:bottom, left:right] = True
    return covered


def zone_labels(
    zones: Mapping[Zone, Mask], boxes: Sequence[TbBox], share: float = PRIMARY_SHARE
) -> dict[Zone, int]:
    if not 0 < share <= 1:
        raise ValueError("share must be in (0, 1]")
    shape = next(iter(zones.values())).shape
    covered = boxes_mask((int(shape[0]), int(shape[1])), boxes)
    labels: dict[Zone, int] = {}
    for zone in ZONES:
        area = int(zones[zone].sum())
        overlap = int((zones[zone] & covered).sum())
        labels[zone] = int(area > 0 and overlap / area >= share)
    return labels


def involved_count(labels: Mapping[Zone, int]) -> int:
    return sum(labels[zone] for zone in ZONES)
