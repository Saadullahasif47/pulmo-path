"""Paper 1b: training on several sources (protocol paper1b v1, Sections 3-4). Plain Python.

Two steps, both deterministic:

- ``partition``: an external set's split file (one partition named after the set) is divided
  into training, model selection and calibration, 70/15/15, stratified by label, at seed 2027
  (Section 3), so it can serve as a training source in a leave-one-source-out fold.
- ``combine``: the chosen sources become one split file and one records file. Each source's
  image paths get a prefix (``tbx11k/``, ``nlm/``) so that one root folder, holding a link per
  prefix, reaches every image; only the training, selection and calibration partitions are
  kept, so no test image of any source can enter a fold's training.

Each combined record also names its ``source``, which balanced sampling reads, and says whether
its zone labels are known: only TBX11K has TB boxes, so for the other sources the zone head's
loss leaves the image out (``zones_known``). Two NLM sets may
share the ``nlm`` prefix: their paths differ below it, and a path in two sources is refused.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np

SEED: Final = 2027
FRACTIONS: Final = {"train": 0.70, "selection": 0.15, "calibration": 0.15}
FIT_PARTITIONS: Final = ("train", "selection", "calibration")
HEADER: Final = "split\tlabel\tsha256\tpath"


@dataclass(frozen=True, slots=True)
class Row:
    split: str
    label: int
    sha256: str
    path: str

    def line(self) -> str:
        return f"{self.split}\t{self.label}\t{self.sha256}\t{self.path}"


def read_rows(text: str) -> list[Row]:
    lines = text.splitlines()
    if not lines or lines[0] != HEADER:
        raise ValueError("not a split file")
    rows = []
    for line in lines[1:]:
        split, label, sha, path = line.split("\t")
        rows.append(Row(split, int(label), sha, path))
    return rows


def render(rows: Sequence[Row]) -> str:
    return "\n".join([HEADER, *(r.line() for r in rows)]) + "\n"


def _counts(n: int) -> dict[str, int]:
    """Largest remainders, so the three parts add up to ``n`` exactly."""
    exact = {name: n * share for name, share in FRACTIONS.items()}
    counts = {name: int(value) for name, value in exact.items()}
    for name in sorted(exact, key=lambda k: -(exact[k] - counts[k]))[: n - sum(counts.values())]:
        counts[name] += 1
    return counts


def partition(rows: Sequence[Row], seed: int = SEED) -> list[Row]:
    """Every row of one external set, re-labelled train / selection / calibration."""
    names = {r.split for r in rows}
    if len(names) != 1:
        raise ValueError(f"expected one external set, found {sorted(names)}")
    rng = np.random.default_rng(seed)
    result: list[Row] = []
    for label in sorted({r.label for r in rows}):
        members = sorted((r for r in rows if r.label == label), key=lambda r: r.path)
        order = rng.permutation(len(members)).tolist()
        counts = _counts(len(members))
        start = 0
        for name in FIT_PARTITIONS:
            for i in order[start : start + counts[name]]:
                result.append(Row(name, label, members[i].sha256, members[i].path))
            start += counts[name]
    return sorted(result, key=lambda r: r.path)


@dataclass(frozen=True, slots=True)
class Source:
    name: str
    prefix: str  # first folder of the combined path; the root holds a link with this name
    rows: Sequence[Row]
    records: Sequence[Mapping[str, object]]
    zone_labels: bool = False  # True only for a source with TB boxes (TBX11K)


def combine(sources: Sequence[Source]) -> tuple[str, str]:
    """(split file text, records JSON text) of the sources' fit partitions, paths prefixed."""
    rows: list[Row] = []
    records: list[dict[str, object]] = []
    seen: set[str] = set()
    for source in sources:
        by_path = {str(r["path"]): r for r in source.records}
        for row in source.rows:
            if row.split not in FIT_PARTITIONS:
                continue  # a source's own test images never enter training
            path = f"{source.prefix}/{row.path}"
            if path in seen:
                raise ValueError(f"{path} appears in two sources")
            seen.add(path)
            rows.append(Row(row.split, row.label, row.sha256, path))
            record = by_path.get(row.path)
            if record is not None:
                extra = {"path": path, "source": source.name, "zones_known": source.zone_labels}
                records.append({**record, **extra})
    if not rows:
        raise ValueError("no training images in these sources")
    records_text = json.dumps({"sources": [s.name for s in sources], "records": records}, indent=1)
    return render(rows), records_text + "\n"
