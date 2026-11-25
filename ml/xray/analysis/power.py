"""Simulation-based power check for RQ1 (protocol Amendment 3 item 7; Amendment 4 item 5).

Each simulated study has the published external-set sizes (Shenzhen 336 TB and 326 normal;
Montgomery 58 TB and 80 normal) and 5 seeds per input. Scores follow a binormal model: for each
image, input and seed,

    score = d * y + sqrt(c) * z_input + sqrt(1 - c) * e_seed

with ``d = sqrt(2) * Phi^-1(AUROC)``, ``z_crop`` and ``z_full`` standard normal with correlation
``rho`` (the same image seen by the two inputs), ``e_seed`` independent standard normal and ``c``
the share of score variance shared by all seeds. Total variance is 1, so each seed's AUROC is the
target. The study is analysed with the RQ1 estimator and two-level bootstrap
(``xray.analysis.rq1``); power is the share of studies whose combined 95% CI lies above zero.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from scipy.stats import norm

from xray.analysis.rq1 import PairedArms, rq1

SITE_SIZES: Final = {"shenzhen": (336, 326), "montgomery": (58, 80)}  # (TB, normal)
SEEDS: Final = 5
FULL_AUROCS: Final = (0.85, 0.90)
DIFFERENCES: Final = (0.02, 0.03, 0.05)
CROP_FULL_CORRELATIONS: Final = (0.5, 0.8)
SEED_SHARED_VARIANCE: Final = 0.9
STUDIES: Final = 200
RESAMPLES: Final = 300
SIMULATION_SEED: Final = 2027


@dataclass(frozen=True)
class Scenario:
    full_auroc: float
    difference: float
    correlation: float
    shared: float = SEED_SHARED_VARIANCE


def _site(
    scenario: Scenario, positives: int, negatives: int, rng: np.random.Generator
) -> PairedArms:
    y = np.concatenate([np.ones(positives), np.zeros(negatives)]).astype(np.int8)
    n = y.size
    d_full = math.sqrt(2) * float(norm.ppf(scenario.full_auroc))
    d_crop = math.sqrt(2) * float(norm.ppf(scenario.full_auroc + scenario.difference))
    z_full = rng.standard_normal(n)
    rho = scenario.correlation
    z_crop = rho * z_full + math.sqrt(1 - rho**2) * rng.standard_normal(n)
    c = scenario.shared

    def arm(d: float, z: np.ndarray) -> np.ndarray:
        noise = rng.standard_normal((SEEDS, n))
        result: np.ndarray = d * y + math.sqrt(c) * z + math.sqrt(1 - c) * noise
        return result

    return PairedArms(y, arm(d_crop, z_crop), arm(d_full, z_full), tuple(range(SEEDS)))


def power(
    scenario: Scenario,
    studies: int = STUDIES,
    resamples: int = RESAMPLES,
    seed: int = SIMULATION_SEED,
) -> float:
    rng = np.random.default_rng(seed)
    detected = 0
    for study in range(studies):
        sites = {name: _site(scenario, *size, rng) for name, size in SITE_SIZES.items()}
        combined = rq1(sites, resamples=resamples, seed=seed + study)["combined"]
        if not isinstance(combined, dict):
            raise TypeError("rq1 result is malformed")
        detected += float(combined["lower"]) > 0
    return detected / studies


def power_table(
    full_aurocs: Sequence[float] = FULL_AUROCS,
    differences: Sequence[float] = DIFFERENCES,
    correlations: Sequence[float] = CROP_FULL_CORRELATIONS,
    studies: int = STUDIES,
    resamples: int = RESAMPLES,
) -> dict[str, object]:
    rows = [
        {
            "full_auroc": a,
            "difference": d,
            "crop_full_correlation": rho,
            "power": power(Scenario(a, d, rho), studies, resamples),
        }
        for a in full_aurocs
        for d in differences
        for rho in correlations
    ]
    return {
        "site_sizes": {
            name: {"tb": tb, "normal": normal} for name, (tb, normal) in SITE_SIZES.items()
        },
        "seeds": SEEDS,
        "seed_shared_variance": SEED_SHARED_VARIANCE,
        "studies_per_scenario": studies,
        "bootstrap_resamples": resamples,
        "simulation_seed": SIMULATION_SEED,
        "rows": rows,
    }
