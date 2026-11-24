"""Lung-mask checks, crops, six zones and weak labels (protocol v1 Section 4; Amendment 1)."""

import numpy as np
import pytest

from xray.zones import geometry, weak_labels
from xray.zones.geometry import Mask


def _two_lungs(size: int = 100) -> Mask:
    """Patient-right lung on the image left (rows 10-69), patient-left lung on the right (20-79)."""
    mask = np.zeros((size, size), dtype=np.bool_)
    mask[10:70, 10:40] = True
    mask[20:80, 60:90] = True
    return mask


def test_a_good_mask_passes_and_bad_masks_say_why() -> None:
    assert geometry.check_mask(_two_lungs()) == geometry.MaskCheck(True, None, 0.36, 2)

    one = np.zeros((100, 100), dtype=np.bool_)
    one[10:80, 10:90] = True
    tiny = np.zeros((100, 100), dtype=np.bool_)
    tiny[10:30, 10:30] = tiny[10:30, 60:80] = True
    huge = np.ones((100, 100), dtype=np.bool_)
    huge[:, 49:51] = False
    speck = _two_lungs()
    speck[95, 95] = True  # noise below 1% of the image is ignored

    assert geometry.check_mask(one).reason == "two_lungs_not_found"
    assert geometry.check_mask(tiny).reason == "lungs_too_small"
    assert geometry.check_mask(huge).reason == "lungs_too_large"
    assert geometry.check_mask(speck).ok
    with pytest.raises(ValueError):
        geometry.check_mask(np.zeros((2, 2, 2), dtype=np.bool_))


def test_the_crop_is_the_lung_box_plus_a_five_percent_margin() -> None:
    assert geometry.lung_crop_box(_two_lungs()) == geometry.Box(5, 5, 85, 95)
    edge = np.zeros((100, 100), dtype=np.bool_)
    edge[0:50, 0:30] = edge[0:50, 70:100] = True
    assert geometry.lung_crop_box(edge) == geometry.Box(0, 0, 55, 100)
    with pytest.raises(ValueError):
        geometry.lung_crop_box(np.zeros((10, 10), dtype=np.bool_))


def test_zones_are_thirds_of_each_lung_with_the_patients_right_on_the_image_left() -> None:
    zones = geometry.zone_masks(_two_lungs())

    assert set(zones) == set(geometry.ZONES)
    ru_rows = np.flatnonzero(zones["RU"].any(axis=1))
    ll_rows = np.flatnonzero(zones["LL"].any(axis=1))
    assert (ru_rows[0], ru_rows[-1]) == (10, 29)  # right lung rows 10-69, upper third
    assert (ll_rows[0], ll_rows[-1]) == (60, 79)  # left lung rows 20-79, lower third
    assert zones["RU"][:, 50:].sum() == 0 and zones["LU"][:, :50].sum() == 0
    union = np.logical_or.reduce([zones[z] for z in geometry.ZONES])
    assert np.array_equal(union, _two_lungs())
    assert sum(int(zones[z].sum()) for z in geometry.ZONES) == int(_two_lungs().sum())
    with pytest.raises(ValueError, match="not usable"):
        geometry.zone_masks(np.zeros((100, 100), dtype=np.bool_))


def test_weak_zone_labels_follow_the_overlap_share() -> None:
    zones = geometry.zone_masks(_two_lungs())
    # RU is rows 10-29, cols 10-39 (600 px). A 10 x 9 box inside covers 90 px = 15%.
    box = weak_labels.TbBox(x=10, y=10, width=9, height=10)

    primary = weak_labels.zone_labels(zones, [box])
    assert primary == {"RU": 1, "RM": 0, "RL": 0, "LU": 0, "LM": 0, "LL": 0}
    assert weak_labels.zone_labels(zones, [box], share=0.20)["RU"] == 0
    assert weak_labels.involved_count(primary) == 1
    assert weak_labels.PRIMARY_SHARE in weak_labels.SHARE_GRID
    with pytest.raises(ValueError):
        weak_labels.zone_labels(zones, [box], share=0)
    with pytest.raises(ValueError):
        weak_labels.TbBox(0, 0, 0, 5)


def test_boxes_are_clipped_and_scaled_between_image_sizes() -> None:
    covered = weak_labels.boxes_mask((10, 10), [weak_labels.TbBox(8.5, -2, 5, 3.2)])

    assert covered.sum() == 2 * 2  # rows 0-1, cols 8-9
    scaled = weak_labels.scale_boxes([weak_labels.TbBox(100, 50, 20, 10)], (1024, 1024), (512, 512))
    assert scaled == [weak_labels.TbBox(50, 25, 10, 5)]
