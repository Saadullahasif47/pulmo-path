"""Temperature scaling, operating point, abstention band and risk-coverage (protocol v1 Section 4
items 6-7; DEC-12; Amendment 1). Generated arrays only exercise the code."""

import math
from itertools import product

import numpy as np
import pytest
from numpy.typing import NDArray

from xray.metrics.classification import sensitivity_specificity
from xray.uncertainty import calibration, selective
from xray.uncertainty.selective import DecisionState


def test_logit_and_sigmoid_are_inverse_and_stable() -> None:
    p = np.array([0.001, 0.2, 0.5, 0.9, 0.999])
    assert np.allclose(calibration.sigmoid(calibration.logit(p)), p)
    assert calibration.sigmoid(np.array([-1000.0, 1000.0])).tolist() == [0.0, 1.0]


def test_temperature_scaling_recovers_a_known_temperature() -> None:
    rng = np.random.default_rng(7)
    logits = rng.normal(0, 3, 20_000)
    labels = (rng.random(logits.size) < calibration.sigmoid(logits / 2.0)).astype(np.int8)

    temperature = calibration.fit_temperature(labels, logits)

    assert math.isclose(temperature, 2.0, rel_tol=0.08)
    assert np.allclose(
        calibration.apply_temperature(logits, temperature),
        calibration.sigmoid(logits / temperature),
    )
    with pytest.raises(ValueError):
        calibration.apply_temperature(logits, 0.0)


def _scores(n: int, seed: int) -> tuple[NDArray[np.int8], NDArray[np.float64]]:
    rng = np.random.default_rng(seed)
    y = (rng.random(n) < 0.4).astype(np.int8)
    p = np.clip(rng.normal(0.35 + 0.3 * y, 0.15), 0, 1)
    return y, p


def test_the_operating_threshold_is_the_highest_with_ninety_percent_sensitivity() -> None:
    y, p = _scores(200, 8)
    threshold = selective.operating_threshold(y, p)

    assert sensitivity_specificity(y, p, threshold)[0] >= 0.90
    higher = np.unique(p[p > threshold])
    assert all(sensitivity_specificity(y, p, float(t))[0] < 0.90 for t in higher)


def _brute_force_band(
    y: NDArray[np.int8], p: NDArray[np.float64], threshold: float
) -> tuple[float, float]:
    """Narrowest band meeting 10% error at >= 50% coverage, by trying every pair."""
    lowers = sorted({threshold, *p[p < threshold].tolist()})
    uppers = sorted({threshold, *np.nextafter(p[p >= threshold], np.inf).tolist()})
    best = (math.inf, 0.0, 0.0)
    for lower, upper in product(lowers, uppers):
        neg, pos = p < lower, p >= upper
        answered = int(neg.sum() + pos.sum())
        if answered < 0.5 * y.size:
            continue
        error = ((neg & (y == 1)).sum() + (pos & (y == 0)).sum()) / answered
        if error <= 0.10 and upper - lower < best[0]:
            best = (upper - lower, lower, upper)
    return best[1], best[2]


def test_band_stats_count_missed_tb_among_answered_and_referrals_as_positive() -> None:
    y = np.array([1, 1, 1, 1, 0, 0, 0, 0], dtype=np.int8)
    p = np.array([0.9, 0.8, 0.45, 0.1, 0.5, 0.2, 0.1, 0.05])

    stats = selective.band_stats(y, p, lower=0.4, upper=0.6)

    assert stats.coverage == pytest.approx(6 / 8)  # 0.45 and 0.5 are referred
    assert (stats.answered_tb, stats.missed_tb) == (3, 1)  # 0.9, 0.8 positive; 0.1 missed
    assert stats.selective_fnr == pytest.approx(1 / 3)
    assert stats.sensitivity_referral_positive == pytest.approx(3 / 4)
    assert stats.specificity_referral_positive == pytest.approx(3 / 4)
    assert stats.fnr_upper_bound == pytest.approx(0.8647, abs=1e-4)  # one-sided 95%, 1 of 3


def _ltt_by_hand(y: NDArray[np.int8], p: NDArray[np.float64], t: float) -> tuple[float, bool]:
    """The Learn-then-Test rule written out directly."""
    from scipy.stats import beta

    eligible = []
    for k in range(100, -1, -1):
        h = k * 0.005
        neg, pos = p < t - h, p >= t + h
        if (neg | pos).mean() >= 0.5:
            tb = (neg | pos) & (y == 1)
            missed = int((neg & (y == 1)).sum())
            n = int(tb.sum())
            ucb = 1.0 if n == 0 or missed == n else float(beta.ppf(0.95, missed + 1, n - missed))
            eligible.append((h, ucb))
    accepted = None
    for h, ucb in eligible:
        if ucb > 0.10:
            break
        accepted = h
    if accepted is not None:
        return accepted, True
    return min(eligible, key=lambda e: (e[1], e[0]))[0], False


def test_the_abstention_band_follows_learn_then_test() -> None:
    y, p = _scores(400, 9)
    threshold = selective.operating_threshold(y, p)
    band = selective.abstention_band(y, p, threshold)

    assert (band.half_width, band.target_met) == _ltt_by_hand(y, p, threshold)
    assert band.target_met
    assert band.lower <= threshold <= band.upper
    assert band.stats.coverage >= 0.5 and band.stats.fnr_upper_bound <= 0.10


def test_when_the_target_is_unreachable_the_lowest_bound_half_coverage_band_is_reported() -> None:
    rng = np.random.default_rng(10)
    y = (rng.random(200) < 0.5).astype(np.int8)
    p = rng.random(200)  # no signal: a 10% bound is impossible at 50% coverage

    band = selective.abstention_band(y, p, 0.5)

    assert (band.half_width, band.target_met) == _ltt_by_hand(y, p, 0.5)
    assert not band.target_met
    assert band.stats.coverage >= 0.5 and band.stats.fnr_upper_bound > 0.10


def test_decisions_follow_the_band_and_the_quality_gate() -> None:
    assert selective.decide(0.6, 0.3, 0.6, quality_ok=True) is DecisionState.SCREEN_POSITIVE
    assert selective.decide(0.29, 0.3, 0.6, quality_ok=True) is DecisionState.SCREEN_NEGATIVE
    assert selective.decide(0.3, 0.3, 0.6, quality_ok=True) is DecisionState.ABSTAIN
    assert selective.decide(0.9, 0.3, 0.6, quality_ok=False) is DecisionState.REJECTED_QUALITY


def test_risk_coverage_orders_by_confidence_and_aurc_is_the_mean_risk() -> None:
    labels = [1, 0, 1, 0]
    probabilities = [0.95, 0.05, 0.45, 0.55]  # the two least confident are both wrong
    curve = selective.risk_coverage(labels, probabilities, threshold=0.5)

    assert curve.coverage.tolist() == [0.25, 0.5, 0.75, 1.0]
    assert curve.risk.tolist() == pytest.approx([0.0, 0.0, 1 / 3, 0.5])
    assert curve.aurc == pytest.approx((0 + 0 + 1 / 3 + 0.5) / 4)
    # At least 80% answered: ceil(0.8 x 4) = all 4 images, so the risk is 2 errors in 4.
    assert curve.risk_at_reported_coverage == pytest.approx(0.5)
