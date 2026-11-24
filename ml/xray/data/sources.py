"""Readers for the registered datasets' own file layouts (protocol v1 Section 2).

Layouts are read as published and checked: an unexpected folder or count raises instead of being
guessed, so a changed release is noticed before any split is made.

- TBX11K: list files with lines like ``tb/tb0003.png``; COCO JSON with TB boxes whose category
  names say active or latent TB.
- Shenzhen and Montgomery (NLM): the file name ends in ``_0`` (normal) or ``_1`` (TB).
- NLM folders are published as HTML index pages with one row per file and its size.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

from xray.data.labels import ImageClass, class_from_folder
from xray.zones.weak_labels import TbBox

TBX11K_EXPECTED: Final = {"train": 6600, "val": 1800}
_NLM_LABEL: Final = re.compile(r"_(0|1)\.png$", re.IGNORECASE)
_NLM_ROW: Final = re.compile(
    r"<td class='link'><a href='([^']+)'>[^<]*</a></td><td class='size'>(\d+)</td>"
)


@dataclass(frozen=True, slots=True)
class LabelledImage:
    path: str
    image_class: ImageClass
    boxes: tuple[TbBox, ...]
    has_active_box: bool


def read_tbx11k_list(text: str, split: str) -> list[tuple[str, ImageClass]]:
    entries = []
    for line in text.splitlines():
        name = line.strip()
        if name:
            entries.append((name, class_from_folder(PurePosixPath(name).parts[0])))
    expected = TBX11K_EXPECTED.get(split)
    if expected is not None and len(entries) != expected:
        raise ValueError(f"TBX11K {split} list has {len(entries)} images, expected {expected}")
    return entries


def read_tbx11k_boxes(coco_json: str) -> dict[str, tuple[list[TbBox], bool]]:
    """``file name -> (boxes, has an active-TB box)`` from a COCO annotation file."""
    data = json.loads(coco_json)
    categories = {int(c["id"]): str(c["name"]).lower() for c in data["categories"]}
    names = {int(i["id"]): str(i["file_name"]) for i in data["images"]}
    found: dict[str, tuple[list[TbBox], bool]] = {}
    for annotation in data["annotations"]:
        name = names[int(annotation["image_id"])]
        x, y, w, h = (float(v) for v in annotation["bbox"])
        boxes, active = found.get(name, ([], False))
        boxes.append(TbBox(x, y, w, h))
        found[name] = (boxes, active or "active" in categories[int(annotation["category_id"])])
    return found


def tbx11k_images(list_text: str, coco_json: str, split: str) -> list[LabelledImage]:
    boxes = read_tbx11k_boxes(coco_json)
    images = []
    for path, image_class in read_tbx11k_list(list_text, split):
        own, active = boxes.get(PurePosixPath(path).name, boxes.get(path, ([], False)))
        if image_class is not ImageClass.TB and own:
            raise ValueError(f"{path}: TB boxes on a non-TB image")
        images.append(LabelledImage(path, image_class, tuple(own), active))
    return images


def nlm_label(file_name: str) -> int:
    match = _NLM_LABEL.search(file_name)
    if match is None:
        raise ValueError(f"NLM file name without a label suffix: {file_name!r}")
    return int(match.group(1))


def nlm_listing(html: str) -> list[tuple[str, int]]:
    """``(file name, size in bytes)`` rows of an NLM folder index page."""
    return [(name, int(size)) for name, size in _NLM_ROW.findall(html)]


def local_images(root: Path, suffix: str = ".png") -> list[Path]:
    return sorted(p for p in root.rglob(f"*{suffix}") if p.is_file())
