"""Model scores written by ``cls-predict`` and their seed average (protocol Amendment 1 item 8).

The three seeds' probabilities are averaged per image, then turned back into logits for
temperature scaling. Seeds must cover exactly the same images with the same labels; anything
else raises, so mismatched runs are never mixed.
"""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from xray.uncertainty.calibration import logit, sigmoid


@dataclass(frozen=True)
class Scores:
    image_ids: NDArray[np.str_]
    labels: NDArray[np.int8]
    tb_logits: NDArray[np.float64]
    zone_logits: NDArray[np.float64]  # (n, 6) in RU, RM, RL, LU, LM, LL order
    zone_labels: NDArray[np.int8]  # (n, 6) weak labels
    digest: str  # SHA-256 of the source file(s)

    def __post_init__(self) -> None:
        n = self.image_ids.size
        if not (self.labels.shape == self.tb_logits.shape == (n,)):
            raise ValueError("labels and TB logits must have one value per image")
        if self.zone_logits.shape != (n, 6) or self.zone_labels.shape != (n, 6):
            raise ValueError("zone arrays must be (images, 6)")
        if np.unique(self.image_ids).size != n:
            raise ValueError("duplicate image ids")


def load_scores(path: Path) -> Scores:
    with np.load(path, allow_pickle=False) as data:
        order = np.argsort(data["image_ids"], kind="stable")
        return Scores(
            image_ids=data["image_ids"][order].astype(np.str_),
            labels=data["labels"][order].astype(np.int8),
            tb_logits=data["tb_logits"][order].astype(np.float64),
            zone_logits=data["zone_logits"][order].astype(np.float64),
            zone_labels=data["zone_labels"][order].astype(np.int8),
            digest=hashlib.sha256(path.read_bytes()).hexdigest(),
        )


def average_seeds(runs: Sequence[Scores]) -> Scores:
    if not runs:
        raise ValueError("no runs to average")
    first = runs[0]
    for other in runs[1:]:
        if not np.array_equal(other.image_ids, first.image_ids):
            raise ValueError("seed runs cover different images")
        if not np.array_equal(other.labels, first.labels):
            raise ValueError("seed runs disagree on labels")
        if not np.array_equal(other.zone_labels, first.zone_labels):
            raise ValueError("seed runs disagree on zone labels")
    tb = np.mean([sigmoid(r.tb_logits) for r in runs], axis=0)
    zones = np.mean([sigmoid(r.zone_logits) for r in runs], axis=0)
    combined = hashlib.sha256("".join(sorted(r.digest for r in runs)).encode()).hexdigest()
    return Scores(
        first.image_ids, first.labels, logit(tb), logit(zones), first.zone_labels, combined
    )


def subset(scores: Scores, image_ids: Sequence[str]) -> Scores:
    """The same scores restricted to ``image_ids`` (for paired comparisons)."""
    keep = np.isin(scores.image_ids, np.asarray(image_ids, dtype=np.str_))
    return Scores(
        scores.image_ids[keep],
        scores.labels[keep],
        scores.tb_logits[keep],
        scores.zone_logits[keep],
        scores.zone_labels[keep],
        scores.digest,
    )
