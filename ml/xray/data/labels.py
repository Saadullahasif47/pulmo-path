"""TB labels for the screening outcome (protocol v1 Section 2; Amendment 3 item 3; DEC-10).

TBX11K calls healed lesions "latent" TB. That is not latent TB infection, so this code and every
paper call them **inactive** TB.

Each image gets one category:

- ``healthy`` and ``sick_non_tb``: negatives in every analysis;
- ``tb_active``: a TBX11K TB image with at least one active-TB box (active only, or active and
  inactive);
- ``tb_inactive``: a TBX11K TB image whose boxes are all inactive;
- ``tb_unspecified``: TB without a usable type: an external set's TB label (Shenzhen,
  Montgomery and the Pakistani set do not say active or inactive), or a TBX11K TB image whose
  boxes are neither all inactive nor include an active one.

Three label views follow from it:

- ``any_tb`` (RQ1 primary): every TB category is positive, every other image negative;
- ``active_tb`` (key secondary, and every operating-point claim): ``tb_active`` against all
  negatives; other TB images are left out;
- ``healthy_negatives`` (internal metrics mirroring the external sets): ``any_tb`` with
  ``sick_non_tb`` left out.
"""

from collections.abc import Sequence
from enum import StrEnum
from typing import Final, Literal

import numpy as np
from numpy.typing import NDArray


class ImageClass(StrEnum):
    HEALTHY = "healthy"
    SICK_NON_TB = "sick_non_tb"
    TB = "tb"


class Category(StrEnum):
    HEALTHY = "healthy"
    SICK_NON_TB = "sick_non_tb"
    TB_ACTIVE = "tb_active"
    TB_INACTIVE = "tb_inactive"
    TB_UNSPECIFIED = "tb_unspecified"


LabelView = Literal["any_tb", "active_tb", "healthy_negatives"]
LABEL_VIEWS: Final[tuple[LabelView, ...]] = ("any_tb", "active_tb", "healthy_negatives")
TB_CATEGORIES: Final = frozenset(
    {Category.TB_ACTIVE, Category.TB_INACTIVE, Category.TB_UNSPECIFIED}
)

# Folder names of the TBX11K release. Unknown names raise, so a different release layout is
# noticed instead of silently mislabelled. The release's ``extra/`` folder (unlabelled images
# from other sources) is deliberately not listed: it is never used (Amendment 3 item 3).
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


def tbx11k_category(
    image_class: ImageClass, active_boxes: int, inactive_boxes: int, other_boxes: int
) -> Category:
    if image_class is ImageClass.HEALTHY:
        return Category.HEALTHY
    if image_class is ImageClass.SICK_NON_TB:
        return Category.SICK_NON_TB
    if active_boxes > 0:
        return Category.TB_ACTIVE
    if inactive_boxes > 0 and other_boxes == 0:
        return Category.TB_INACTIVE
    return Category.TB_UNSPECIFIED


def external_category(label: int) -> Category:
    """An external set's published label: TB or normal, with no TB type."""
    if label not in (0, 1):
        raise ValueError("external labels must be 0 or 1")
    return Category.TB_UNSPECIFIED if label == 1 else Category.HEALTHY


def view_label(category: Category, view: LabelView) -> int | None:
    """1 or 0 for ``view``, or None when the image is left out of it."""
    positive = category in TB_CATEGORIES
    if view == "any_tb":
        return int(positive)
    if view == "active_tb":
        if category is Category.TB_ACTIVE:
            return 1
        return None if positive else 0
    return None if category is Category.SICK_NON_TB else int(positive)


def view_mask(
    categories: Sequence[str] | NDArray[np.str_], view: LabelView
) -> tuple[NDArray[np.bool_], NDArray[np.int8]]:
    """(images kept, their 0/1 labels) for ``view``."""
    labels = [view_label(Category(str(c)), view) for c in categories]
    keep = np.array([label is not None for label in labels], dtype=np.bool_)
    kept = np.array([label for label in labels if label is not None], dtype=np.int8)
    return keep, kept
