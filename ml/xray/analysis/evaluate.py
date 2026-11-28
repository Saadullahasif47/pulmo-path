"""Evaluate a frozen operating point on one scored set (protocol Section 5; Amendment 3 items 3-5).

Nothing is refitted: probabilities use the frozen temperatures; decisions use the frozen
threshold and band. Every label view the set supports is reported: ``any_tb`` always;
``active_tb`` and ``healthy_negatives`` where the set has TB types and sick-but-not-TB images
(TBX11K). External sets have healthy negatives only, so their ``any_tb`` view already mirrors
``healthy_negatives``.

``site_recalibrated`` is the secondary external analysis: temperature, threshold and band refitted
with the same rules on a random half of the set (stratified by class, seed 2027) and evaluated on
the other half; the model is never retrained. Results are reported as they are, poor ones
included (Section 10.4).
"""

from typing import Final

import numpy as np
from numpy.typing import NDArray

from xray.analysis.freeze import FrozenPoint, fit_operating_point
from xray.analysis.scores import Scores
from xray.contract import ZONE_INVOLVED_AT
from xray.data.labels import LABEL_VIEWS, view_mask
from xray.metrics import agreement as agree
from xray.metrics import classification as cls
from xray.metrics import inference
from xray.uncertainty import calibration, selective
from xray.zones.geometry import ZONES

TPP_SENSITIVITY: Final = 0.90  # WHO 2014 community triage TPP, a descriptive comparison only
TPP_SPECIFICITY: Final = 0.70
TPP_NOTE: Final = (
    "Descriptive comparison with the WHO 2014 target product profile for a community-based "
    "triage test; not WHO approval, and not against its bacteriological reference standard."
)
RECALIBRATION_SEED: Final = 2027


def _interval(interval: inference.Interval) -> dict[str, float]:
    return {"estimate": interval.estimate, "lower": interval.lower, "upper": interval.upper}


def view_metrics(
    y: NDArray[np.int8],
    logits: NDArray[np.float64],
    temperature: float,
    threshold: float,
    lower: float,
    upper: float,
) -> dict[str, object]:
    p = calibration.apply_temperature(logits, temperature)
    sensitivity, specificity = cls.sensitivity_specificity(y, p, threshold)
    stats = selective.band_stats(y, p, lower, upper)
    curve = selective.risk_coverage(y, p, threshold)
    return {
        "images": int(y.size),
        "positives": int(y.sum()),
        "auroc": _interval(inference.bootstrap_ci(cls.auroc, y, p)),
        "sensitivity_at_70_specificity": cls.sensitivity_at_specificity(y, p, TPP_SPECIFICITY),
        "specificity_at_90_sensitivity": cls.specificity_at_sensitivity(y, p, TPP_SENSITIVITY),
        "at_frozen_threshold": {"sensitivity": sensitivity, "specificity": specificity},
        "ece": cls.expected_calibration_error(y, p),
        "brier": cls.brier_score(y, p),
        "abstention": {
            "coverage": stats.coverage,
            "referral_rate": stats.referral_rate,
            "selective_fnr": stats.selective_fnr,
            "selective_fnr_upper_bound": stats.fnr_upper_bound,
            "answered_tb": stats.answered_tb,
            "missed_tb": stats.missed_tb,
            "selective_error": stats.selective_error,
            "sensitivity_referral_positive": stats.sensitivity_referral_positive,
            "specificity_referral_positive": stats.specificity_referral_positive,
        },
        "aurc": curve.aurc,
        "selective_risk_at_80_coverage": curve.risk_at_reported_coverage,
    }


def zone_probabilities(frozen: FrozenPoint, scores: Scores) -> NDArray[np.float64]:
    """(n, 6) calibrated zone probabilities, RU..LL, with the frozen temperatures."""
    columns = [
        calibration.apply_temperature(scores.zone_logits[:, i], frozen.zone_temperatures[i])
        for i in range(len(ZONES))
    ]
    result: NDArray[np.float64] = np.stack(columns, axis=1)
    return result


def zone_predictions(frozen: FrozenPoint, scores: Scores) -> NDArray[np.int8]:
    """(n, 6) involved (1) or not (0), at the output contract's ``ZONE_INVOLVED_AT``."""
    result: NDArray[np.int8] = (zone_probabilities(frozen, scores) >= ZONE_INVOLVED_AT).astype(
        np.int8
    )
    return result


def _zones(frozen: FrozenPoint, scores: Scores) -> dict[str, object]:
    zones: dict[str, object] = {}
    involved_true = scores.zone_labels.sum(axis=1)
    probabilities = zone_probabilities(frozen, scores)
    involved_pred = np.zeros(scores.image_ids.size, dtype=np.int64)
    for i, zone in enumerate(ZONES):
        zp = probabilities[:, i]
        predicted = (zp >= ZONE_INVOLVED_AT).astype(np.int8)
        involved_pred += predicted
        labels = scores.zone_labels[:, i]
        both = labels.min() != labels.max()
        found = agree.agreement(predicted, labels)
        zones[zone] = {
            "auroc": cls.auroc(labels, zp) if both else None,
            "positives": int(labels.sum()),
            "kappa_vs_weak_labels": found.kappa,
            "pabak_vs_weak_labels": found.pabak,
        }
    zones["involved_count_mae_vs_weak_labels"] = float(np.abs(involved_pred - involved_true).mean())
    return zones


def evaluate(frozen: FrozenPoint, scores: Scores, set_name: str) -> dict[str, object]:
    if (scores.backbone, scores.mode, scores.seeds) != (frozen.backbone, frozen.mode, frozen.seeds):
        raise ValueError("scores come from another backbone, input or set of seeds")
    views: dict[str, object] = {}
    for view in LABEL_VIEWS:
        keep, y = view_mask(scores.categories, view)
        if y.size == 0 or y.min() == y.max() or (view != "any_tb" and keep.all()):
            continue  # the set cannot support this view, or it equals any_tb
        views[view] = view_metrics(
            y,
            scores.tb_logits[keep],
            frozen.temperature,
            frozen.threshold,
            frozen.band_lower,
            frozen.band_upper,
        )
    return {
        "protocol": frozen.protocol,
        "set": set_name,
        "backbone": frozen.backbone,
        "mode": frozen.mode,
        "seeds": list(frozen.seeds),
        "border": scores.border,
        "scores_digest": scores.digest,
        "views": views,
        "tpp_comparison": {
            "sensitivity": TPP_SENSITIVITY,
            "specificity": TPP_SPECIFICITY,
            "note": TPP_NOTE,
        },
        "zones": _zones(frozen, scores),
    }


def recalibration_halves(labels: NDArray[np.int8]) -> NDArray[np.bool_]:
    """True for the fitting half: half of each class, drawn at seed 2027."""
    rng = np.random.default_rng(RECALIBRATION_SEED)
    fit = np.zeros(labels.size, dtype=np.bool_)
    for value in (0, 1):
        members = np.flatnonzero(labels == value)
        chosen = rng.choice(members, members.size // 2, replace=False)
        fit[chosen] = True
    return fit


def site_recalibrated(scores: Scores, set_name: str) -> dict[str, object]:
    """Secondary: refit on one half of an external set, evaluate on the other (any-TB labels)."""
    y = scores.labels
    fit = recalibration_halves(y)
    point = fit_operating_point(
        scores.tb_logits[fit], y[fit], np.ones(int(fit.sum()), dtype=np.bool_), y[fit]
    )
    test = ~fit
    return {
        "set": set_name,
        "analysis": "site-recalibrated (secondary)",
        "fitted_on": int(fit.sum()),
        "temperature": point.temperature,
        "threshold": point.threshold,
        "band": [point.band.lower, point.band.upper],
        "any_tb": view_metrics(
            y[test],
            scores.tb_logits[test],
            point.temperature,
            point.threshold,
            point.band.lower,
            point.band.upper,
        ),
    }
