"""Readers for the registered datasets' own file layouts (protocol v1 Section 2).

Layouts are read as published and checked: an unexpected folder or count raises instead of being
guessed, so a changed release is noticed before any split is made.

- TBX11K: list files with lines like ``tb/tb0003.png``; COCO JSON with TB boxes whose category
  names say active TB (``ActiveTuberculosis``), inactive TB (``ObsoletePulmonaryTuberculosis``,
  "latent" in the TBX11K paper) or TB of unstated type (any other name).
- Shenzhen and Montgomery (NLM): the file name ends in ``_0`` (normal) or ``_1`` (TB).
- Pakistani set (Mendeley, S3): the class is the name of the top folder under the dataset root
  (a name containing "normal", or one containing "tb" or "tuberculosis"); the dataset page
  states 2,494 TB and 514 normal images, and other counts raise.
- NLM folders are published as HTML index pages with one row per file and its size.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

from xray.data.labels import Category, ImageClass, class_from_folder, tbx11k_category
from xray.zones.weak_labels import TbBox

TBX11K_EXPECTED: Final = {"train": 6600, "val": 1800}
PAKISTAN_EXPECTED: Final = {1: 2494, 0: 514}  # dataset page, version 3
IMAGE_SUFFIXES: Final = frozenset({".png", ".jpg", ".jpeg"})
_NLM_LABEL: Final = re.compile(r"_(0|1)\.png$", re.IGNORECASE)
_NLM_ROW: Final = re.compile(
    r"<td class='link'><a href='([^']+)'>[^<]*</a></td><td class='size'>(\d+)</td>"
)


@dataclass(frozen=True, slots=True)
class ImageBoxes:
    active: tuple[TbBox, ...] = ()
    inactive: tuple[TbBox, ...] = ()
    other: tuple[TbBox, ...] = ()

    def add(self, box: TbBox, kind: str) -> "ImageBoxes":
        if kind == "active":
            return ImageBoxes((*self.active, box), self.inactive, self.other)
        if kind == "inactive":
            return ImageBoxes(self.active, (*self.inactive, box), self.other)
        return ImageBoxes(self.active, self.inactive, (*self.other, box))

    @property
    def count(self) -> int:
        return len(self.active) + len(self.inactive) + len(self.other)


@dataclass(frozen=True, slots=True)
class LabelledImage:
    path: str
    image_class: ImageClass
    boxes: ImageBoxes

    @property
    def category(self) -> Category:
        b = self.boxes
        return tbx11k_category(self.image_class, len(b.active), len(b.inactive), len(b.other))


def box_kind(category_name: str) -> str:
    """``active``, ``inactive`` or ``other`` for a TBX11K box category name."""
    name = category_name.lower()
    if any(word in name for word in ("obsolete", "latent", "inactive")):
        return "inactive"
    if "active" in name:
        return "active"
    return "other"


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


def read_tbx11k_boxes(coco_json: str) -> dict[str, ImageBoxes]:
    """``file name -> boxes by kind`` from a COCO annotation file."""
    data = json.loads(coco_json)
    kinds = {int(c["id"]): box_kind(str(c["name"])) for c in data["categories"]}
    names = {int(i["id"]): str(i["file_name"]) for i in data["images"]}
    found: dict[str, ImageBoxes] = {}
    for annotation in data["annotations"]:
        name = names[int(annotation["image_id"])]
        x, y, w, h = (float(v) for v in annotation["bbox"])
        box = TbBox(x, y, w, h)
        found[name] = found.get(name, ImageBoxes()).add(box, kinds[int(annotation["category_id"])])
    return found


def tbx11k_images(list_text: str, coco_json: str, split: str) -> list[LabelledImage]:
    boxes = read_tbx11k_boxes(coco_json)
    images = []
    for path, image_class in read_tbx11k_list(list_text, split):
        own = boxes.get(PurePosixPath(path).name, boxes.get(path, ImageBoxes()))
        if image_class is not ImageClass.TB and own.count:
            raise ValueError(f"{path}: TB boxes on a non-TB image")
        images.append(LabelledImage(path, image_class, own))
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


def pakistan_label(relative: PurePosixPath) -> int:
    folder = relative.parts[0].lower()
    if "normal" in folder:
        return 0
    if "tuberculosis" in folder or re.search(r"(^|[^a-z])tb([^a-z]|$)", folder):
        return 1
    raise ValueError(f"Pakistani set: unknown class folder {relative.parts[0]!r}")


def pakistan_images(root: Path) -> list[tuple[str, int]]:
    """``(path relative to root, label)`` for every image, with the published counts checked."""
    found = []
    for path in sorted(p for p in root.rglob("*") if p.suffix.lower() in IMAGE_SUFFIXES):
        relative = PurePosixPath(path.relative_to(root).as_posix())
        if len(relative.parts) < 2:
            raise ValueError(f"Pakistani set: image outside a class folder: {relative}")
        found.append((str(relative), pakistan_label(relative)))
    counts = {label: sum(1 for _, y in found if y == label) for label in (0, 1)}
    if counts != PAKISTAN_EXPECTED:
        raise ValueError(
            f"Pakistani set has {counts} images by label, expected {PAKISTAN_EXPECTED}"
        )
    return found
