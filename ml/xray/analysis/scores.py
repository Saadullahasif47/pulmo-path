"""Model scores written by ``cls-predict`` and their seed average (Amendment 1 item 8;
Amendment 3 item 2).

Each file is one seed of one backbone and input. Averaging takes the seeds' probabilities per
image, then turns them back into logits for temperature scaling. Seeds must cover exactly the
same images with the same labels and categories, and be distinct runs of the same backbone and
input; anything else raises, so mismatched runs are never mixed.
"""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from xray.data.labels import LabelView, view_mask
from xray.uncertainty.calibration import logit, sigmoid


@dataclass(frozen=True)
class Scores:
    image_ids: NDArray[np.str_]
    labels: NDArray[np.int8]  # any TB
    categories: NDArray[np.str_]  # xray.data.labels.Category values
    tb_logits: NDArray[np.float64]
    zone_logits: NDArray[np.float64]  # (n, 6) in RU, RM, RL, LU, LM, LL order
    zone_labels: NDArray[np.int8]  # (n, 6) weak active-TB zone labels
    seeds: tuple[int, ...]
    backbone: str
    mode: str
    border: float  # share of each side blanked before scoring (0 = none)
    digest: str  # SHA-256 of the source file(s)

    def __post_init__(self) -> None:
        n = self.image_ids.size
        if not (self.labels.shape == self.tb_logits.shape == self.categories.shape == (n,)):
            raise ValueError("labels, categories and TB logits must have one value per image")
        if self.zone_logits.shape != (n, 6) or self.zone_labels.shape != (n, 6):
            raise ValueError("zone arrays must be (images, 6)")
        if np.unique(self.image_ids).size != n:
            raise ValueError("duplicate image ids")
        keep, any_tb = view_mask(self.categories, "any_tb")
        if not keep.all() or not np.array_equal(any_tb, self.labels):
            raise ValueError("labels disagree with categories")

    def subset(self, keep: NDArray[np.bool_]) -> "Scores":
        return replace(
            self,
            image_ids=self.image_ids[keep],
            labels=self.labels[keep],
            categories=self.categories[keep],
            tb_logits=self.tb_logits[keep],
            zone_logits=self.zone_logits[keep],
            zone_labels=self.zone_labels[keep],
        )

    def view(self, view: LabelView) -> tuple["Scores", NDArray[np.int8]]:
        """The images in ``view`` and their labels for it (xray.data.labels)."""
        keep, labels = view_mask(self.categories, view)
        return self.subset(keep), labels


def load_scores(path: Path) -> Scores:
    with np.load(path, allow_pickle=False) as data:
        order = np.argsort(data["image_ids"], kind="stable")
        return Scores(
            image_ids=data["image_ids"][order].astype(np.str_),
            labels=data["labels"][order].astype(np.int8),
            categories=data["categories"][order].astype(np.str_),
            tb_logits=data["tb_logits"][order].astype(np.float64),
            zone_logits=data["zone_logits"][order].astype(np.float64),
            zone_labels=data["zone_labels"][order].astype(np.int8),
            seeds=(int(data["seed"]),),
            backbone=str(data["backbone"]),
            mode=str(data["mode"]),
            border=float(data["border"]),
            digest=hashlib.sha256(path.read_bytes()).hexdigest(),
        )


def check_same_images(runs: Sequence[Scores]) -> None:
    first = runs[0]
    for other in runs[1:]:
        if not np.array_equal(other.image_ids, first.image_ids):
            raise ValueError("runs cover different images")
        if not np.array_equal(other.categories, first.categories):
            raise ValueError("runs disagree on labels")
        if not np.array_equal(other.zone_labels, first.zone_labels):
            raise ValueError("runs disagree on zone labels")


def average_seeds(runs: Sequence[Scores]) -> Scores:
    if not runs:
        raise ValueError("no runs to average")
    first = runs[0]
    check_same_images(runs)
    if {(r.backbone, r.mode, r.border) for r in runs} != {
        (first.backbone, first.mode, first.border)
    }:
        raise ValueError("seed runs of different backbones, inputs or border settings")
    seeds = [s for r in runs for s in r.seeds]
    if len(set(seeds)) != len(seeds):
        raise ValueError("the same seed appears twice")
    tb = np.mean([sigmoid(r.tb_logits) for r in runs], axis=0)
    zones = np.mean([sigmoid(r.zone_logits) for r in runs], axis=0)
    combined = hashlib.sha256("".join(sorted(r.digest for r in runs)).encode()).hexdigest()
    return replace(
        first,
        tb_logits=logit(tb),
        zone_logits=logit(zones),
        seeds=tuple(sorted(seeds)),
        digest=combined,
    )


def subset(scores: Scores, image_ids: Sequence[str]) -> Scores:
    """The same scores restricted to ``image_ids`` (for paired comparisons)."""
    return scores.subset(np.isin(scores.image_ids, np.asarray(image_ids, dtype=np.str_)))
