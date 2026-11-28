"""Zone agreement with the radiologist (RQ3, Study 4; protocol Amendment 3 item 6).

The **pilot** compares the radiologist with the weak-label rule only (active-TB boxes inside the
lung mask covering at least 10% of a zone): it checks the rule and never touches the model. The
**main** reading compares the radiologist with the model's zones (the frozen temperatures and the
output contract's cut-off, the five seeds averaged) and, alongside, with the weak labels. Per
zone: Cohen's kappa with its bootstrap CI, PABAK and each reading's prevalence; the mean absolute
error of the 0-6 involved-zone count is secondary. Images marked unreadable are left out and
counted.
"""

from collections.abc import Mapping, Sequence

import numpy as np
from numpy.typing import NDArray

from xray.data.zone_reading import Reading
from xray.metrics import agreement as agree
from xray.zones.geometry import ZONES


def _per_zone(radiologist: NDArray[np.int8], other: NDArray[np.int8]) -> dict[str, object]:
    found: dict[str, object] = {}
    for i, zone in enumerate(ZONES):
        a = agree.agreement(radiologist[:, i], other[:, i])
        found[zone] = {
            "kappa": a.kappa,
            "kappa_lower": a.kappa_lower,
            "kappa_upper": a.kappa_upper,
            "pabak": a.pabak,
            "prevalence_radiologist": a.prevalence_a,
            "prevalence_other": a.prevalence_b,
        }
    counts = np.abs(radiologist.sum(axis=1) - other.sum(axis=1))
    found["involved_count_mae"] = float(counts.mean())
    return found


def _rows(
    paths: Sequence[str], by_path: Mapping[str, Sequence[int]], what: str
) -> NDArray[np.int8]:
    missing = [p for p in paths if p not in by_path]
    if missing:
        raise ValueError(f"{what} has no zones for {len(missing)} read images, e.g. {missing[0]}")
    return np.array([list(by_path[p]) for p in paths], dtype=np.int8).reshape(-1, len(ZONES))


def agreement_report(
    readings: Sequence[Reading],
    weak_labels: Mapping[str, Sequence[int]],
    model: Mapping[str, Sequence[int]] | None = None,
) -> dict[str, object]:
    read = [r for r in readings if r.zones is not None]
    if not read:
        raise ValueError("no readable images")
    paths = [r.path for r in read]
    radiologist = np.array([r.zones for r in read], dtype=np.int8)
    report: dict[str, object] = {
        "images_read": len(read),
        "images_unreadable": len(readings) - len(read),
        "zones": list(ZONES),
        "vs_weak_labels": _per_zone(radiologist, _rows(paths, weak_labels, "records.json")),
    }
    if model is not None:
        report["vs_model"] = _per_zone(radiologist, _rows(paths, model, "the model's scores"))
    return report
