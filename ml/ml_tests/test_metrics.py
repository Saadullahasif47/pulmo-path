"""Metrics, bootstrap, DeLong and Holm (protocol v1 Section 5; Amendment 1).

Every metric is checked against a hand-worked example or an independent brute-force computation.
Random arrays here only exercise the code; they are not data for any result.
"""

import math

import numpy as np
import pytest
from numpy.typing import NDArray

from xray.metrics import agreement, inference
from xray.metrics import classification as cls


def _random_scores(n: int, seed: int) -> tuple[NDArray[np.int8], NDArray[np.float64]]:
    rng = np.random.default_rng(seed)
    y = (rng.random(n) < 0.3).astype(np.int8)
    s = np.round(rng.normal(y * 1.0, 1.0), 1)  # rounded: plenty of ties
    return y, s


def _pairwise_auc(y: NDArray[np.int8], s: NDArray[np.float64]) -> float:
    pos, neg = s[y == 1], s[y == 0]
    wins = (pos[:, None] > neg[None, :]) + 0.5 * (pos[:, None] == neg[None, :])
    return float(wins.mean())


def test_auroc_matches_a_hand_example_and_brute_force_with_ties() -> None:
    assert cls.auroc([0, 0, 1, 1], [0.1, 0.4, 0.35, 0.8]) == 0.75
    assert cls.auroc([0, 1], [0.5, 0.5]) == 0.5
    y, s = _random_scores(400, 1)
    assert math.isclose(cls.auroc(y, s), _pairwise_auc(y, s))


@pytest.mark.parametrize(
    ("labels", "scores"),
    [([0, 0], [0.1, 0.2]), ([0, 2], [0.1, 0.2]), ([0, 1], [0.1, float("nan")]), ([0, 1], [0.1])],
)
def test_invalid_inputs_are_refused(labels: list[int], scores: list[float]) -> None:
    with pytest.raises(ValueError):
        cls.auroc(labels, scores)


def test_operating_point_metrics_match_brute_force() -> None:
    y, s = _random_scores(300, 2)
    best_sens, best_spec = 0.0, 0.0
    for t in [*np.unique(s), np.inf]:
        sens, spec = cls.sensitivity_specificity(y, s, float(t))
        if spec >= 0.70:
            best_sens = max(best_sens, sens)
        if sens >= 0.90:
            best_spec = max(best_spec, spec)

    assert cls.sensitivity_at_specificity(y, s, 0.70) == best_sens
    assert cls.specificity_at_sensitivity(y, s, 0.90) == best_spec
    assert cls.sensitivity_specificity([0, 0, 1, 1], [0.2, 0.6, 0.6, 0.9], 0.6) == (1.0, 0.5)


def test_ece_and_brier_match_hand_calculations() -> None:
    # Bin [0.2, 0.267): p = 0.25 twice, observed 1/2 -> gap 0.25; bin [0.933, 1]: p = 1, y = 1.
    labels = [0, 1, 1]
    probabilities = [0.25, 0.25, 1.0]
    assert math.isclose(cls.expected_calibration_error(labels, probabilities), 2 / 3 * 0.25)
    assert math.isclose(cls.brier_score(labels, probabilities), (0.0625 + 0.5625 + 0) / 3)
    with pytest.raises(ValueError):
        cls.brier_score([0, 1], [0.2, 1.5])


def _delong_brute_force(
    y: NDArray[np.int8], a: NDArray[np.float64], b: NDArray[np.float64]
) -> tuple[float, float]:
    """DeLong 1988 from pairwise placement values (O(n^2)), independent of the midrank method."""

    def placements(s: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        pos, neg = s[y == 1], s[y == 0]
        psi = (pos[:, None] > neg[None, :]) + 0.5 * (pos[:, None] == neg[None, :])
        return psi.mean(axis=1), psi.mean(axis=0)

    v10a, v01a = placements(a)
    v10b, v01b = placements(b)
    m, n = v10a.size, v01a.size
    var = (
        np.var(v10a, ddof=1) / m
        + np.var(v01a, ddof=1) / n
        + np.var(v10b, ddof=1) / m
        + np.var(v01b, ddof=1) / n
        - 2 * (np.cov(v10a, v10b)[0, 1] / m + np.cov(v01a, v01b)[0, 1] / n)
    )
    return float(v10a.mean() - v10b.mean()), math.sqrt(float(var))


def test_delong_matches_the_pairwise_definition() -> None:
    y, a = _random_scores(250, 3)
    b = np.round(a + np.random.default_rng(4).normal(0, 0.8, a.size), 1)
    result = inference.delong_test(y, a, b)
    difference, se = _delong_brute_force(y, a, b)

    assert math.isclose(result.difference, difference, abs_tol=1e-12)
    assert math.isclose(result.standard_error, se, rel_tol=1e-9)
    assert math.isclose(result.p_value, math.erfc(abs(difference / se) / math.sqrt(2)))
    same = inference.delong_test(y, a, a)
    assert (same.difference, same.p_value) == (0.0, 1.0)


def test_bootstrap_intervals_are_reproducible_and_contain_the_estimate() -> None:
    y, s = _random_scores(300, 5)
    first = inference.bootstrap_ci(cls.auroc, y, s, resamples=300)
    again = inference.bootstrap_ci(cls.auroc, y, s, resamples=300)
    other = inference.bootstrap_ci(cls.auroc, y, s, resamples=300, seed=1)

    assert first == again
    assert first != other
    assert first.lower < first.estimate < first.upper
    assert 0.03 < first.upper - first.lower < 0.3


def test_holm_adjustment_matches_a_hand_example() -> None:
    assert inference.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert inference.holm([0.5, 0.9]) == [1.0, 1.0]
    assert inference.holm([]) == []


def test_clopper_pearson_bounds_match_the_supervisor_review() -> None:
    # Two-sided 95% lower bounds checked on 2026-11-25 (decision log, DEC-18 and DEC-19).
    for k, n, lower in ((55, 60, 0.816), (54, 60, 0.795), (27, 30, 0.735), (50, 60, 0.715)):
        assert inference.clopper_pearson(k, n)[0] == pytest.approx(lower, abs=5e-4)
    assert inference.clopper_pearson(0, 10)[0] == 0.0 and inference.clopper_pearson(10, 10)[1] == 1
    assert inference.clopper_pearson(0, 0) == (0.0, 1.0)
    assert inference.clopper_pearson_upper(0, 0) == 1.0
    assert inference.clopper_pearson_upper(0, 29) == pytest.approx(1 - 0.05 ** (1 / 29))
    with pytest.raises(ValueError):
        inference.clopper_pearson(5, 4)


def test_kappa_pabak_and_prevalence_per_zone() -> None:
    a = np.array([1, 1, 0, 0, 0, 0, 0, 0, 0, 0])
    b = np.array([1, 0, 0, 0, 0, 0, 0, 0, 0, 1])

    found = agreement.agreement(a, b, resamples=200)

    # Observed 0.8; expected 0.2 x 0.2 + 0.8 x 0.8 = 0.68; kappa = 0.12 / 0.32.
    assert found.kappa == pytest.approx(0.375)
    assert found.pabak == pytest.approx(0.6)
    assert (found.prevalence_a, found.prevalence_b) == (0.2, 0.2)
    assert found.kappa_lower <= found.kappa <= found.kappa_upper
    assert agreement.cohen_kappa([0, 0], [0, 0]) == 1.0
    assert agreement.cohen_kappa([0, 0], [1, 1]) == 0.0
    with pytest.raises(ValueError):
        agreement.pabak([0, 1], [0])
