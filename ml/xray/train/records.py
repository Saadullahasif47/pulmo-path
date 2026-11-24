"""One training or evaluation image as the datasets see it (no PyTorch import here)."""

from dataclasses import dataclass
from pathlib import Path

from xray.zones.geometry import Box


@dataclass(frozen=True, slots=True)
class Record:
    image_id: str
    path: Path
    label: int
    zones: tuple[int, int, int, int, int, int]
    crop_box: Box | None = None  # source-image pixels; required for lung-crop inputs
