"""RQ1, the primary estimand (protocol Amendment 3 item 1; DEC-11).

For each external site (Shenzhen, Montgomery) and each DenseNet-121 seed, the paired AUROC
difference is lung crop minus full image on the same images. A site's difference is the mean over
seeds. The two sites are combined by a fixed-effect inverse-variance weighted mean (no random
effects with two sites).

Uncertainty comes from a two-level bootstrap (2,000 resamples, seed 2027): each resample draws the
seeds with replacement (shared by every site, since the same models score every site), then
images within each site, stratified by class. A site's variance, and so its weight, is the
variance of its bootstrap values; the combined CI is the percentile interval of the weighted
combination. Per-seed paired DeLong tests are supporting analyses.

Secondary, when internal-test scores are given: the difference-in-differences, (internal AUROC
minus external AUROC) for full images minus the same for lung crops, per site and combined the
same way. A positive value means cropping reduces the drop on external data. AUROC needs only
the ranks, so raw logits are used.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray
from scipy.stats import rankdata

from xray.analysis.scores import Scores, check_same_images
from xray.metrics.inference import BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED, delong_test

LEVEL: Final = 0.95


@dataclass(frozen=True)
class PairedArms:
    """One set scored by both inputs: rows are seeds (sorted), columns images."""

    labels: NDArray[np.int8]
    crop: NDArray[np.float64]
    full: NDArray[np.float64]
    seeds: tuple[int, ...]

    def __post_init__(self) -> None:
        if self.crop.shape != self.full.shape or self.crop.shape[1] != self.labels.size:
            raise ValueError("both inputs need one row per seed and one column per image")
        if self.labels.min() == self.labels.max():
            raise ValueError("both classes are needed")


def paired_arms(crop_runs: Sequence[Scores], full_runs: Sequence[Scores]) -> PairedArms:
    """Per-seed runs of the two inputs on the same images and the same seeds."""
    runs = [*crop_runs, *full_runs]
    if not crop_runs or not full_runs:
        raise ValueError("both inputs need runs")
    check_same_images(runs)
    if {r.mode for r in crop_runs} != {"crop"} or {r.mode for r in full_runs} != {"full"}:
        raise ValueError("crop runs must be lung-crop inputs and full runs full images")
    if len({r.backbone for r in runs}) != 1 or any(r.border for r in runs):
        raise ValueError("one backbone and unmodified images only")
    crop = sorted(crop_runs, key=lambda r: r.seeds)
    full = sorted(full_runs, key=lambda r: r.seeds)
    seeds = [r.seeds for r in crop]
    if any(len(s) != 1 for s in seeds) or seeds != [r.seeds for r in full]:
        raise ValueError("one run per seed, the same seeds for both inputs")
    if len(set(seeds)) != len(seeds):
        raise ValueError("the same seed appears twice")
    return PairedArms(
        crop[0].labels,
        np.vstack([r.tb_logits for r in crop]),
        np.vstack([r.tb_logits for r in full]),
        tuple(s[0] for s in seeds),
    )


def aurocs(labels: NDArray[np.int8], rows: NDArray[np.float64]) -> NDArray[np.float64]:
    """AUROC of each row of scores (Mann-Whitney, ties counted as one half)."""
    ranks = rankdata(rows, axis=1)
    n_pos = int(labels.sum())
    n_neg = labels.size - n_pos
    positive_ranks = ranks[:, labels == 1].sum(axis=1)
    result: NDArray[np.float64] = (positive_ranks - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)
    return result


def seed_differences(
    arms: PairedArms, index: NDArray[np.int64] | None = None
) -> NDArray[np.float64]:
    """Per-seed AUROC(crop) - AUROC(full), on all images or on ``index``."""
    y, crop, full = arms.labels, arms.crop, arms.full
    if index is not None:
        y, crop, full = y[index], crop[:, index], full[:, index]
    both = aurocs(y, np.vstack([crop, full]))
    seeds = crop.shape[0]
    return both[:seeds] - both[seeds:]


def _stratified(labels: NDArray[np.int8], rng: np.random.Generator) -> NDArray[np.int64]:
    pos, neg = np.flatnonzero(labels == 1), np.flatnonzero(labels == 0)
    return np.concatenate([rng.choice(pos, pos.size), rng.choice(neg, neg.size)])


@dataclass(frozen=True)
class Estimate:
    estimate: float
    lower: float
    upper: float
    standard_error: float

    def as_dict(self) -> dict[str, float]:
        return {
            "estimate": self.estimate,
            "lower": self.lower,
            "upper": self.upper,
            "standard_error": self.standard_error,
        }


def _percentiles(values: NDArray[np.float64]) -> tuple[float, float]:
    tail = (1 - LEVEL) / 2 * 100
    lower, upper = np.percentile(values, [tail, 100 - tail])
    return float(lower), float(upper)


def _estimate(point: float, draws: NDArray[np.float64]) -> Estimate:
    lower, upper = _percentiles(draws)
    return Estimate(point, lower, upper, float(draws.std(ddof=1)))


def _combine(
    points: Mapping[str, float], draws: Mapping[str, NDArray[np.float64]]
) -> tuple[Estimate, dict[str, float], float]:
    """Fixed-effect inverse-variance combination; returns (estimate, weights, two-sided p)."""
    variances = {name: float(draws[name].var(ddof=1)) for name in points}
    if any(v <= 0 for v in variances.values()):
        raise ValueError("a site's bootstrap variance is zero")
    raw = {name: 1 / v for name, v in variances.items()}
    total = sum(raw.values())
    weights = {name: w / total for name, w in raw.items()}
    point = sum(weights[n] * points[n] for n in points)
    combined = sum(weights[n] * draws[n] for n in points)
    lower, upper = _percentiles(np.asarray(combined, dtype=np.float64))
    se = math.sqrt(1 / total)
    p_value = math.erfc(abs(point / se) / math.sqrt(2))
    return Estimate(point, lower, upper, se), weights, p_value


def rq1(
    sites: Mapping[str, PairedArms],
    internal: PairedArms | None = None,
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, object]:
    if not sites:
        raise ValueError("at least one external site is needed")
    seeds = {arms.seeds for arms in [*sites.values(), *([internal] if internal else [])]}
    if len(seeds) != 1:
        raise ValueError("every set must be scored by the same seeds")
    n_seeds = len(next(iter(seeds)))
    rng = np.random.default_rng(seed)
    site_draws = {name: np.empty(resamples) for name in sites}
    did_draws = {name: np.empty(resamples) for name in sites}
    for r in range(resamples):
        drawn = rng.integers(0, n_seeds, n_seeds)
        internal_diff = (
            seed_differences(internal, _stratified(internal.labels, rng)) if internal else None
        )
        for name, arms in sites.items():
            differences = seed_differences(arms, _stratified(arms.labels, rng))
            site_draws[name][r] = differences[drawn].mean()
            if internal_diff is not None:
                did_draws[name][r] = (differences - internal_diff)[drawn].mean()

    points = {name: float(seed_differences(arms).mean()) for name, arms in sites.items()}
    combined, weights, p_value = _combine(points, site_draws)
    result: dict[str, object] = {
        "estimand": "paired AUROC difference, lung crop minus full image (Amendment 3 item 1)",
        "seeds": list(next(iter(seeds))),
        "resamples": resamples,
        "sites": {
            name: {
                "images": int(arms.labels.size),
                "positives": int(arms.labels.sum()),
                "per_seed_difference": seed_differences(arms).tolist(),
                "difference": _estimate(points[name], site_draws[name]).as_dict(),
                "weight": weights[name],
                "per_seed_delong": [_delong(arms, row) for row in range(arms.crop.shape[0])],
            }
            for name, arms in sites.items()
        },
        "combined": {**combined.as_dict(), "p_value": p_value},
    }
    if internal is not None:
        internal_diff = seed_differences(internal)
        did_points = {
            name: float((seed_differences(arms) - internal_diff).mean())
            for name, arms in sites.items()
        }
        did, did_weights, did_p = _combine(did_points, did_draws)
        result["difference_in_differences"] = {
            "definition": "(internal - external AUROC) full minus the same for crop",
            "sites": {
                name: {
                    **_estimate(did_points[name], did_draws[name]).as_dict(),
                    "weight": did_weights[name],
                }
                for name in sites
            },
            "combined": {**did.as_dict(), "p_value": did_p},
        }
    return result


def _delong(arms: PairedArms, row: int) -> dict[str, float]:
    found = delong_test(arms.labels, arms.crop[row], arms.full[row])
    return {
        "seed": float(arms.seeds[row]),
        "difference": found.difference,
        "standard_error": found.standard_error,
        "p_value": found.p_value,
    }
