"""Quality-gate measures and the output contract (protocol v1 Section 4 items 8-9; plan 5.4)."""

from dataclasses import replace

import numpy as np
import pytest
from numpy.typing import NDArray
from scipy import ndimage

from xray import contract
from xray.quality import gate
from xray.uncertainty.selective import DecisionState
from xray.zones.geometry import ZONES, Zone


def _pattern() -> NDArray[np.float64]:
    yy, xx = np.mgrid[0:128, 0:128]
    pattern: NDArray[np.float64] = ((yy // 8 + xx // 8) % 2).astype(np.float64) * 0.8 + 0.1
    return pattern


def test_blur_lowers_the_laplacian_variance_and_glare_counts_saturated_pixels() -> None:
    sharp = _pattern()
    blurred = ndimage.gaussian_filter(sharp, sigma=3)

    assert gate.laplacian_variance(blurred) < 0.1 * gate.laplacian_variance(sharp)
    bright = sharp.copy()
    bright[:32, :] = 1.0
    assert gate.glare_fraction(bright) == pytest.approx(0.25)
    with pytest.raises(ValueError):
        gate.glare_fraction(sharp * 255)
    with pytest.raises(ValueError):
        gate.laplacian_variance(np.zeros((4, 4, 3)))


def test_mahalanobis_distance_grows_away_from_the_training_distribution() -> None:
    rng = np.random.default_rng(11)
    model = gate.EmbeddingModel.fit(rng.normal(0, 1, (500, 4)))

    near, far = model.distance([[0, 0, 0, 0], [6, 6, 6, 6]])
    assert near < 0.5 < 6 < far
    with pytest.raises(ValueError):
        gate.EmbeddingModel.fit(rng.normal(0, 1, (3, 4)))


def test_gate_thresholds_are_percentiles_saved_as_json_and_applied() -> None:
    values = list(np.linspace(0, 100, 101))
    thresholds = gate.fit_thresholds(values, values, values)

    assert (thresholds.blur_min, thresholds.glare_max, thresholds.ood_max) == (1.0, 99.0, 99.0)
    assert gate.GateThresholds.from_json(thresholds.to_json()) == thresholds
    assert gate.apply_gate(thresholds, 50, 50, 50, mask_ok=True) == gate.GateResult(True, ())
    failed = gate.apply_gate(
        thresholds, 0.5, 99.5, 120, mask_ok=False, mask_reason="lungs_too_small"
    )
    assert failed.reasons == ("blurred", "glare", "out_of_distribution", "lungs_too_small")


def _zones(value: float) -> dict[Zone, float]:
    return dict.fromkeys(ZONES, value)


_REJECTED = contract.Prediction(
    quality_status="fail",
    quality_reasons=("blurred",),
    model_score=None,
    calibrated_score=None,
    decision_state=DecisionState.REJECTED_QUALITY,
    zone_probabilities=None,
    involved_zone_count=None,
    uncertainty=None,
    model_version="engine-x-densenet121-crop@0.1.0",
)


def test_a_consistent_prediction_is_accepted_and_zones_are_counted() -> None:
    ok = replace(
        _REJECTED,
        quality_status="pass",
        quality_reasons=(),
        model_score=1.2,
        calibrated_score=0.7,
        decision_state=DecisionState.SCREEN_POSITIVE,
        zone_probabilities={**_zones(0.1), "RU": 0.8, "LU": 0.5},
        involved_zone_count=2,
        uncertainty=0.1,
    )

    assert ok.zone_probabilities is not None
    assert contract.involved_zones(ok.zone_probabilities) == 2


def test_the_output_contract_refuses_inconsistent_results() -> None:
    passed = replace(_REJECTED, quality_status="pass", decision_state=DecisionState.ABSTAIN)
    with pytest.raises(ValueError, match="rejected-quality"):
        replace(_REJECTED, decision_state=DecisionState.ABSTAIN)
    with pytest.raises(ValueError, match="rejected-quality"):
        replace(_REJECTED, quality_status="pass")
    with pytest.raises(ValueError, match="no score"):
        replace(_REJECTED, calibrated_score=0.4)
    with pytest.raises(ValueError, match="model version"):
        replace(_REJECTED, model_version="")
    with pytest.raises(ValueError, match="probability"):
        replace(passed, calibrated_score=1.5)
    with pytest.raises(ValueError, match="six zones"):
        replace(passed, zone_probabilities={"RU": 0.1})
