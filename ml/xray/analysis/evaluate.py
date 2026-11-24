"""Evaluate a frozen operating point on one scored set (protocol Section 5), and compare two
inputs on the same images (RQ1: lung crop minus full image, DeLong).

Nothing is refitted: probabilities use the frozen temperatures; decisions use the frozen
threshold and band. Results are reported as they are, poor ones included (Section 10.4).
"""

from typing import Final

import numpy as np

from xray.analysis.freeze import FrozenPoint
from xray.analysis.scores import Scores, subset
from xray.contract import ZONE_INVOLVED_AT
from xray.metrics import classification as cls
from xray.metrics import inference
from xray.uncertainty import calibration, selective
from xray.zones.geometry import ZONES

WHO_SENSITIVITY: Final = 0.90  # WHO screening target, reported against (not a claim)
WHO_SPECIFICITY: Final = 0.70


def _interval(interval: inference.Interval) -> dict[str, float]:
    return {"estimate": interval.estimate, "lower": interval.lower, "upper": interval.upper}


def evaluate(frozen: FrozenPoint, scores: Scores, set_name: str) -> dict[str, object]:
    y = scores.labels
    p = calibration.apply_temperature(scores.tb_logits, frozen.temperature)
    sensitivity, specificity = cls.sensitivity_specificity(y, p, frozen.threshold)
    coverage, selective_error = selective.band_performance(
        y, p, frozen.band_lower, frozen.band_upper
    )
    curve = selective.risk_coverage(y, p, frozen.threshold)
    zones: dict[str, object] = {}
    involved_true = scores.zone_labels.sum(axis=1)
    involved_pred = np.zeros(y.size, dtype=np.int64)
    for i, zone in enumerate(ZONES):
        zp = calibration.apply_temperature(scores.zone_logits[:, i], frozen.zone_temperatures[i])
        involved_pred += zp >= ZONE_INVOLVED_AT
        labels = scores.zone_labels[:, i]
        both = labels.min() != labels.max()
        zones[zone] = {
            "auroc": cls.auroc(labels, zp) if both else None,
            "positives": int(labels.sum()),
        }
    return {
        "protocol": frozen.protocol,
        "set": set_name,
        "backbone": frozen.backbone,
        "mode": frozen.mode,
        "scores_digest": scores.digest,
        "images": int(y.size),
        "positives": int(y.sum()),
        "auroc": _interval(inference.bootstrap_ci(cls.auroc, y, p)),
        "sensitivity_at_70_specificity": cls.sensitivity_at_specificity(y, p, WHO_SPECIFICITY),
        "specificity_at_90_sensitivity": cls.specificity_at_sensitivity(y, p, WHO_SENSITIVITY),
        "at_frozen_threshold": {"sensitivity": sensitivity, "specificity": specificity},
        "ece": cls.expected_calibration_error(y, p),
        "brier": cls.brier_score(y, p),
        "abstention": {"coverage": coverage, "selective_error": selective_error},
        "aurc": curve.aurc,
        "selective_risk_at_80_coverage": curve.risk_at_reported_coverage,
        "zones": zones,
        "involved_count_mae_vs_weak_labels": float(np.abs(involved_pred - involved_true).mean()),
    }


def compare_inputs(crop: Scores, full: Scores) -> dict[str, object]:
    """RQ1: DeLong test of AUROC(lung crop) - AUROC(full image) on the images both scored."""
    common = sorted(set(crop.image_ids.tolist()) & set(full.image_ids.tolist()))
    a, b = subset(crop, common), subset(full, common)
    if not np.array_equal(a.labels, b.labels):
        raise ValueError("the two inputs disagree on labels")
    result = inference.delong_test(a.labels, a.tb_logits, b.tb_logits)
    return {
        "images": len(common),
        "auroc_crop": result.auc_a,
        "auroc_full": result.auc_b,
        "difference": result.difference,
        "standard_error": result.standard_error,
        "z": result.z,
        "p_value": result.p_value,
        "crop_digest": crop.digest,
        "full_digest": full.digest,
    }
