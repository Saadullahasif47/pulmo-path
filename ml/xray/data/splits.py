"""Frozen splits (protocol v1 Section 3).

Splits are stratified by label and keep near-duplicate groups together. The assignment is
deterministic for a given seed: groups are ordered by their first file name, shuffled with the
seed, then each goes to the split furthest below its target share of that label's images.

TBX11K: the official training set gives ``train`` (90%) and ``selection`` (10%); the official
validation set gives ``calibration`` (40%) and ``internal_test`` (60%). A validation image that
duplicates a training image is removed, so no image is on both sides of the official boundary.
"""

import hashlib
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np

from xray.data.phash import duplicate_groups, matches_any

SPLIT_SEED: Final = 2027
TBX11K_TRAIN_FRACTIONS: Final = {"train": 0.9, "selection": 0.1}
TBX11K_VAL_FRACTIONS: Final = {"calibration": 0.4, "internal_test": 0.6}
SPLIT_HEADER: Final = "split\tlabel\tsha256\tpath"


@dataclass(frozen=True, slots=True)
class Item:
    path: str
    sha256: str
    label: int
    phash: int


@dataclass(frozen=True, slots=True)
class SplitResult:
    assignments: dict[str, list[Item]]
    removed: list[Item]
    conflicting_groups: list[list[str]]


def _groups(items: Sequence[Item]) -> list[list[Item]]:
    linked = duplicate_groups([item.phash for item in items])
    in_group = {index for group in linked for index in group}
    groups = [[items[i] for i in group] for group in linked]
    groups += [[item] for index, item in enumerate(items) if index not in in_group]
    return sorted(groups, key=lambda group: min(item.path for item in group))


def stratified_group_split(
    items: Sequence[Item], fractions: Mapping[str, float], seed: int = SPLIT_SEED
) -> SplitResult:
    if not fractions or abs(sum(fractions.values()) - 1.0) > 1e-9:
        raise ValueError("fractions must sum to 1")
    names = sorted(fractions)
    assignments: dict[str, list[Item]] = {name: [] for name in names}
    removed: list[Item] = []
    conflicts: list[list[str]] = []
    by_label: dict[int, list[list[Item]]] = defaultdict(list)
    for group in _groups(items):
        labels = {item.label for item in group}
        if len(labels) > 1:
            # Near-duplicates with different labels cannot be trusted: leave them all out.
            conflicts.append(sorted(item.path for item in group))
            removed.extend(group)
        else:
            by_label[labels.pop()].append(group)

    rng = np.random.default_rng(seed)
    for label in sorted(by_label):
        groups = by_label[label]
        order = rng.permutation(len(groups))
        total = sum(len(group) for group in groups)
        counts = dict.fromkeys(names, 0)
        for index in order.tolist():
            group = groups[index]
            name = max(names, key=lambda n: (fractions[n] * total - counts[n], -names.index(n)))
            counts[name] += len(group)
            assignments[name].extend(group)
    for name in names:
        assignments[name].sort(key=lambda item: item.path)
    return SplitResult(assignments, sorted(removed, key=lambda i: i.path), sorted(conflicts))


def tbx11k_splits(
    official_train: Sequence[Item], official_val: Sequence[Item], seed: int = SPLIT_SEED
) -> SplitResult:
    train_hashes = [item.phash for item in official_train]
    leaking = set(matches_any([item.phash for item in official_val], train_hashes))
    kept_val = [item for index, item in enumerate(official_val) if index not in leaking]
    train = stratified_group_split(official_train, TBX11K_TRAIN_FRACTIONS, seed)
    val = stratified_group_split(kept_val, TBX11K_VAL_FRACTIONS, seed)
    removed = [official_val[index] for index in sorted(leaking)] + train.removed + val.removed
    return SplitResult(
        {**train.assignments, **val.assignments},
        sorted(removed, key=lambda item: item.path),
        sorted(train.conflicting_groups + val.conflicting_groups),
    )


def remove_external_duplicates(
    items: Sequence[Item], reference: Sequence[int]
) -> tuple[list[Item], list[Item]]:
    """(kept, removed): items within Hamming distance 4 of any ``reference`` hash are removed.

    Used both ways: TBX11K images matching Shenzhen or Montgomery, and Pakistani images matching
    TBX11K, Shenzhen or Montgomery (Amendment 3 items 3 and 8).
    """
    hits = set(matches_any([item.phash for item in items], reference))
    kept = [item for index, item in enumerate(items) if index not in hits]
    return kept, [items[index] for index in sorted(hits)]


def render_split_file(assignments: Mapping[str, Sequence[Item]]) -> str:
    rows = sorted(
        (name, item.label, item.sha256, item.path)
        for name, members in assignments.items()
        for item in members
    )
    lines = [SPLIT_HEADER, *(f"{n}\t{label}\t{sha}\t{path}" for n, label, sha, path in rows)]
    return "\n".join(lines) + "\n"


def split_digest(assignments: Mapping[str, Sequence[Item]]) -> str:
    """The split-manifest hash recorded in every model manifest (Section 5.6)."""
    return hashlib.sha256(render_split_file(assignments).encode("utf-8")).hexdigest()
