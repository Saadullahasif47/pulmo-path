"""One training or evaluation image as the datasets see it (no PyTorch import here)."""

from dataclasses import dataclass
from pathlib import Path

from xray.data.labels import Category
from xray.zones.geometry import Box


@dataclass(frozen=True, slots=True)
class Record:
    image_id: str
    path: Path
    label: int  # any TB (the training target, Amendment 3 item 3)
    zones: tuple[int, int, int, int, int, int]  # active-TB zones (zone head target; -1 unknown)
    category: Category
    crop_box: Box | None = None  # source-image pixels; required for lung-crop inputs
    source: str = ""  # training source of a combined Paper 1b fold (balanced sampling)
