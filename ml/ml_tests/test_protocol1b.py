"""Paper 1b arms and the plain-Python parts of their options (no PyTorch needed)."""

import numpy as np
import pytest

from xray.data.images import equalise_histogram
from xray.train import protocol1b


def test_the_arms_add_one_change_each() -> None:
    b, c, d = (protocol1b.ARMS[k] for k in "BCD")
    assert (b.balanced, b.harmonise, b.scanner_augment, b.init) == (True, False, False, "imagenet")
    assert (c.harmonise, c.scanner_augment, c.init) == (True, True, "imagenet")
    assert (d.harmonise, d.scanner_augment, d.init) == (True, True, "txv")
    assert protocol1b.SEEDS == (13, 42, 2027)


def test_balanced_weights_give_each_source_and_class_an_equal_share() -> None:
    sources = ["tbx11k"] * 90 + ["tbx11k"] * 10 + ["montgomery"] * 6 + ["montgomery"] * 4
    labels = [0] * 90 + [1] * 10 + [0] * 6 + [1] * 4
    weights = np.array(protocol1b.balanced_weights(sources, labels))

    assert weights.sum() == pytest.approx(1.0)
    for source in ("tbx11k", "montgomery"):
        for label in (0, 1):
            cell = [s == source and y == label for s, y in zip(sources, labels, strict=True)]
            assert weights[cell].sum() == pytest.approx(0.25)


def test_balanced_weights_need_a_source_for_every_image() -> None:
    with pytest.raises(ValueError, match="source"):
        protocol1b.balanced_weights(["tbx11k", ""], [0, 1])
    with pytest.raises(ValueError, match="one source and one label"):
        protocol1b.balanced_weights(["tbx11k"], [0, 1])


def test_histogram_equalisation_spreads_a_narrow_range_over_zero_to_one() -> None:
    rng = np.random.default_rng(0)
    dull = (0.4 + 0.1 * rng.random((40, 30))).astype(np.float32)
    flat = equalise_histogram(dull)

    assert flat.dtype == np.float32 and flat.shape == dull.shape
    assert flat.min() == 0.0 and flat.max() == pytest.approx(1.0)
    order = np.argsort(dull.ravel(), kind="stable")
    assert np.all(np.diff(flat.ravel()[order]) >= 0)  # brightness order kept
    assert not equalise_histogram(np.full((4, 4), 0.5, np.float32)).any()
