"""Manifests, perceptual hashing, labels and frozen splits (protocol v1 Sections 2-3)."""

from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray
from PIL import Image

from xray.data import labels, manifest, phash, splits

# --- manifests -------------------------------------------------------------------------


def _tree(root: Path) -> None:
    (root / "a").mkdir()
    (root / "a" / "one.png").write_bytes(b"first image bytes")
    (root / "two.png").write_bytes(b"second image bytes")
    (root / "notes.txt").write_text("not an image", encoding="utf-8")


def test_a_manifest_round_trips_and_detects_changes(tmp_path: Path) -> None:
    _tree(tmp_path)
    entries = manifest.build_manifest(tmp_path, suffixes=[".PNG"])

    assert [e.path for e in entries] == ["a/one.png", "two.png"]
    assert manifest.parse(manifest.render(entries)) == entries
    assert manifest.verify(tmp_path, entries) == []
    before = manifest.digest(entries)

    (tmp_path / "two.png").write_bytes(b"tampered")
    (tmp_path / "a" / "one.png").unlink()
    assert manifest.verify(tmp_path, entries) == ["missing: a/one.png", "changed: two.png"]
    assert manifest.digest(manifest.build_manifest(tmp_path, [".png"])) != before


@pytest.mark.parametrize("text", ["", "wrong header\n", f"{manifest.HEADER}\nabc\t1\tx\n"])
def test_malformed_manifests_are_refused(text: str) -> None:
    with pytest.raises(ValueError):
        manifest.parse(text)


# --- perceptual hash -------------------------------------------------------------------


def _scene(seed: int, size: int = 256) -> NDArray[np.float64]:
    """A structured test pattern (shapes on a gradient); not data for any result."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size] / size
    image = 0.3 * yy + 0.2 * xx
    for _ in range(6):
        cy, cx = rng.uniform(0.15, 0.85, 2).tolist()
        r = float(rng.uniform(0.05, 0.2))
        image = image + 0.5 * (((yy - cy) ** 2 + (xx - cx) ** 2) < r**2)
    result: NDArray[np.float64] = np.clip(image, 0, 1) * 255
    return result


def test_near_copies_hash_close_and_different_images_far() -> None:
    original = _scene(1)
    noisy = np.clip(original + np.random.default_rng(9).normal(0, 2, original.shape), 0, 255)
    brighter = np.clip(original * 1.05 + 3, 0, 255)

    h = phash.phash_array(original)
    assert phash.hamming(h, phash.phash_array(noisy)) <= phash.DUPLICATE_MAX_DISTANCE
    assert phash.hamming(h, phash.phash_array(brighter)) <= phash.DUPLICATE_MAX_DISTANCE
    assert phash.hamming(h, phash.phash_array(_scene(2))) > 12
    with pytest.raises(ValueError):
        phash.phash_array(np.zeros((4, 4, 3)))


def test_hashing_a_file_matches_hashing_its_pixels(tmp_path: Path) -> None:
    pixels = _scene(3).astype(np.uint8)
    Image.fromarray(pixels).save(tmp_path / "x.png")

    assert phash.phash_file(tmp_path / "x.png") == phash.phash_array(pixels.astype(np.float32))


def test_duplicate_groups_are_transitive_and_cross_set_matches_are_found() -> None:
    hashes = [0b0, 0b111, 0b111_1111, 1 << 40 | 0xFF00FF, 0xFFFF_FFFF_FFFF_FFFF]

    # 0 ~ 7 (3 bits) and 7 ~ 127 (4 bits): one group by transitivity, although 0 vs 127 is 7.
    assert phash.duplicate_groups(hashes) == [[0, 1, 2]]
    assert phash.matches_any([0b1, 0xFFFF_FFFF_FFFF_FFF0, 0x0F0F_0F0F], [0, 2**64 - 1]) == [0, 1]
    assert phash.matches_any([], [1]) == []


# --- labels ----------------------------------------------------------------------------


def test_tbx11k_labels_follow_dec_10_as_revised() -> None:
    tb = labels.class_from_folder("TB")
    assert labels.binary_label(tb) == 1
    assert labels.binary_label(labels.class_from_folder("sick")) == 0
    assert labels.binary_label(labels.class_from_folder("health")) == 0
    C = labels.Category
    assert labels.tbx11k_category(tb, 1, 1, 0) is C.TB_ACTIVE
    assert labels.tbx11k_category(tb, 0, 2, 0) is C.TB_INACTIVE
    assert labels.tbx11k_category(tb, 0, 1, 1) is C.TB_UNSPECIFIED
    assert labels.tbx11k_category(labels.ImageClass.SICK_NON_TB, 0, 0, 0) is C.SICK_NON_TB
    assert labels.external_category(1) is C.TB_UNSPECIFIED
    assert labels.external_category(0) is C.HEALTHY
    with pytest.raises(ValueError):
        labels.external_category(2)
    # The release's extra/ folder is never used (Amendment 3 item 3).
    with pytest.raises(ValueError, match="unknown"):
        labels.class_from_folder("extra")


def test_the_three_label_views() -> None:
    C = labels.Category
    categories = [C.HEALTHY, C.SICK_NON_TB, C.TB_ACTIVE, C.TB_INACTIVE, C.TB_UNSPECIFIED]
    expected: dict[labels.LabelView, list[int | None]] = {
        "any_tb": [0, 0, 1, 1, 1],
        "active_tb": [0, 0, 1, None, None],
        "healthy_negatives": [0, None, 1, 1, 1],
    }
    for view, wanted in expected.items():
        assert [labels.view_label(c, view) for c in categories] == wanted
    keep, y = labels.view_mask([c.value for c in categories], "active_tb")
    assert keep.tolist() == [True, True, True, False, False] and y.tolist() == [0, 0, 1]


# --- splits ----------------------------------------------------------------------------


def _items(count: int, positive_every: int = 4, start: int = 0) -> list[splits.Item]:
    # Random 64-bit hashes: two of them fall within 4 bits with odds of about 1 in 10^13.
    hashes = np.random.default_rng(start).integers(0, 2**63, size=count, dtype=np.int64)
    return [
        splits.Item(
            path=f"img/{start + i:05d}.png",
            sha256=f"{start + i:064x}",
            label=int(i % positive_every == 0),
            phash=int(hashes[i]),
        )
        for i in range(count)
    ]


def test_splits_are_stratified_deterministic_and_seed_dependent() -> None:
    items = _items(1000)
    first = splits.stratified_group_split(items, splits.TBX11K_VAL_FRACTIONS)
    again = splits.stratified_group_split(items, splits.TBX11K_VAL_FRACTIONS)
    other = splits.stratified_group_split(items, splits.TBX11K_VAL_FRACTIONS, seed=1)

    sizes = {k: len(v) for k, v in first.assignments.items()}
    assert sizes == {"calibration": 400, "internal_test": 600}
    positives = {k: sum(i.label for i in v) for k, v in first.assignments.items()}
    assert positives == {"calibration": 100, "internal_test": 150}
    assert splits.split_digest(first.assignments) == splits.split_digest(again.assignments)
    assert splits.split_digest(first.assignments) != splits.split_digest(other.assignments)


def test_duplicates_stay_together_and_conflicting_labels_are_left_out() -> None:
    items = _items(200)
    twin = splits.Item("img/twin.png", "f" * 64, items[0].label, items[0].phash ^ 0b11)
    clash = splits.Item("img/clash.png", "e" * 64, 1 - items[1].label, items[1].phash)
    result = splits.stratified_group_split([*items, twin, clash], {"a": 0.5, "b": 0.5})

    home = [name for name, members in result.assignments.items() if items[0] in members]
    assert twin in result.assignments[home[0]]
    assert result.conflicting_groups == [["img/00001.png", "img/clash.png"]]
    assert {i.path for i in result.removed} == {"img/00001.png", "img/clash.png"}


def test_tbx11k_validation_never_duplicates_training_and_externals_are_cleaned() -> None:
    train = _items(300)
    val = _items(100, start=10_000)
    leak = splits.Item("val/leak.png", "d" * 64, train[5].label, train[5].phash)
    result = splits.tbx11k_splits(train, [*val, leak])

    assert set(result.assignments) == {"train", "selection", "calibration", "internal_test"}
    assert leak in result.removed
    assert sum(len(v) for v in result.assignments.values()) == 400
    kept, removed = splits.remove_external_duplicates([leak, *val[:3]], [i.phash for i in train])
    assert removed == [leak] and kept == val[:3]


def test_split_files_list_every_image_once_with_its_hash() -> None:
    result = splits.stratified_group_split(_items(10), {"x": 0.5, "y": 0.5})
    lines = splits.render_split_file(result.assignments).splitlines()

    assert lines[0] == splits.SPLIT_HEADER
    assert len(lines) == 11
    assert len({line.split("\t")[3] for line in lines[1:]}) == 10
    with pytest.raises(ValueError):
        splits.stratified_group_split(_items(4), {"x": 0.5, "y": 0.4})
