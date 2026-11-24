"""TBX11K labels for the screening outcome (protocol v1 Section 2; decision DEC-10).

Primary: active or latent TB is positive; healthy and sick-but-not-TB are negative. Secondary
(active only): images with an active-TB box are positive, healthy and sick-but-not-TB negative,
and TB images without an active box are left out of that analysis.
"""

from enum import StrEnum
from typing import Final


class ImageClass(StrEnum):
    HEALTHY = "healthy"
    SICK_NON_TB = "sick_non_tb"
    TB = "tb"


# Folder names of the TBX11K release. Unknown names raise, so a different release layout is
# noticed instead of silently mislabelled.
_FOLDER_CLASSES: Final = {
    "health": ImageClass.HEALTHY,
    "sick": ImageClass.SICK_NON_TB,
    "tb": ImageClass.TB,
}


def class_from_folder(folder: str) -> ImageClass:
    try:
        return _FOLDER_CLASSES[folder.lower()]
    except KeyError as error:
        raise ValueError(f"unknown TBX11K image folder: {folder!r}") from error


def binary_label(image_class: ImageClass) -> int:
    return 1 if image_class is ImageClass.TB else 0


def active_only_label(image_class: ImageClass, has_active_box: bool) -> int | None:
    """1 or 0 for the active-only analysis, or None when the image is left out of it."""
    if image_class is not ImageClass.TB:
        return 0
    return 1 if has_active_box else None
