"""LungGuard-Zone reading kit for RQ3 (Study 4; protocol Amendment 3 item 6). Plain Python.

The protocol fixes a 40-image radiologist **pilot**, which only checks the weak-label zone rule,
and an RQ3 **main** reading of at least 150 different images, read blind to the model's output.
It does not fix which images. ``SELECTION_RULE`` is the **proposed** rule (decision log,
2026-11-29): both parts come from the TBX11K internal test, only images that passed the
lung-mask check (zones exist only there), drawn at seed 2027 with TB images enriched because
zones are rarely involved otherwise; the pilot first, then the main reading from the rest. It
must be approved and recorded as a dated amendment before any reading, and the manifest says so.

Each image gets a blind reading ID in a shuffled order (``ZP01``... pilot, ``ZR001``... main), so
the radiologist sees neither the label, the category nor the source file name; ``key.csv`` holds
the link back and is never given to the reader. The reader fills one sheet per part: for each of
the six zones, 1 when it shows active TB and 0 when not, and ``readable`` 0 when the image cannot
be read (left out of agreement, and counted).
"""

import csv
import hashlib
import io
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

import numpy as np

from xray.data.labels import TB_CATEGORIES, Category
from xray.zones.geometry import ZONES

SEED: Final = 2027
Part = Literal["pilot", "main"]
PARTS: Final[tuple[Part, ...]] = ("pilot", "main")
PREFIX: Final[dict[Part, tuple[str, int]]] = {"pilot": ("ZP", 2), "main": ("ZR", 3)}
# PROPOSED: TB images (any TB category) and images without TB, per part.
PROPOSED_COUNTS: Final[dict[Part, dict[str, int]]] = {
    "pilot": {"tb": 30, "no_tb": 10},
    "main": {"tb": 100, "no_tb": 50},
}
MIN_PILOT: Final = 40  # Amendment 3 item 6
MIN_MAIN: Final = 150
SELECTION_RULE: Final = (
    "PROPOSED, pending approval as a dated amendment: TBX11K internal test, lung-mask check "
    "passed; pilot first, then main from the remaining images; each part drawn at seed 2027 "
    "within two strata (any TB category, no TB) in the counts given"
)
SHEET_HEADER: Final = ("reading_id", *ZONES, "readable", "reader", "read_at", "notes")


@dataclass(frozen=True, slots=True)
class Candidate:
    path: str
    category: Category
    sha256: str
    weak_zones: tuple[int, ...]  # active-TB weak labels, RU..LL (records.json)

    @property
    def stratum(self) -> str:
        return "tb" if self.category in TB_CATEGORIES else "no_tb"


@dataclass(frozen=True, slots=True)
class Chosen:
    reading_id: str
    part: Part
    image: Candidate


def candidates(split_text: str, records: Mapping[str, Mapping[str, object]]) -> list[Candidate]:
    """Internal-test images that passed the lung-mask check, sorted by path."""
    rows = []
    for line in split_text.splitlines()[1:]:
        name, _, sha, path = line.split("\t")
        record = records.get(path)
        if name != "internal_test" or record is None or not record["mask_ok"]:
            continue
        zones = record["zones"]
        if not isinstance(zones, Mapping):
            raise ValueError(f"{path}: records.json has no zone labels")
        rows.append(
            Candidate(
                path,
                Category(str(record["category"])),
                sha,
                tuple(int(zones[z]) for z in ZONES),
            )
        )
    return sorted(rows, key=lambda c: c.path)


def check_counts(counts: Mapping[Part, Mapping[str, int]]) -> None:
    least_for: dict[Part, int] = {"pilot": MIN_PILOT, "main": MIN_MAIN}
    for part, least in least_for.items():
        if sum(counts[part].values()) < least:
            raise ValueError(f"the protocol needs at least {least} {part} images")


def sample(
    pool: Sequence[Candidate],
    counts: Mapping[Part, Mapping[str, int]] = PROPOSED_COUNTS,
    seed: int = SEED,
) -> list[Chosen]:
    check_counts(counts)
    rng = np.random.default_rng(seed)
    left = list(pool)
    chosen: list[Chosen] = []
    for part in PARTS:
        picked: list[Candidate] = []
        for stratum in ("tb", "no_tb"):
            members = [c for c in left if c.stratum == stratum]
            wanted = counts[part][stratum]
            if wanted > len(members):
                raise ValueError(f"{part}: {wanted} {stratum} images wanted, {len(members)} left")
            picks = rng.choice(len(members), wanted, replace=False)
            picked.extend(members[i] for i in sorted(picks.tolist()))
        taken = {c.path for c in picked}
        left = [c for c in left if c.path not in taken]
        prefix, digits = PREFIX[part]
        order = rng.permutation(len(picked))
        chosen += [
            Chosen(f"{prefix}{rank + 1:0{digits}d}", part, picked[i])
            for rank, i in enumerate(order.tolist())
        ]
    return chosen


def _csv(rows: Sequence[Sequence[object]]) -> str:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def key(chosen: Sequence[Chosen]) -> str:
    """The link back to each image: never given to the reader."""
    rows: list[Sequence[object]] = [
        ("reading_id", "part", "category", "source_sha256", "source_path")
    ]
    rows += [
        (c.reading_id, c.part, c.image.category.value, c.image.sha256, c.image.path)
        for c in sorted(chosen, key=lambda c: c.reading_id)
    ]
    return _csv(rows)


def blank_sheet(chosen: Sequence[Chosen], part: Part) -> str:
    rows: list[Sequence[object]] = [SHEET_HEADER]
    rows += [
        (c.reading_id, *([""] * (len(SHEET_HEADER) - 1)))
        for c in sorted(chosen, key=lambda c: c.reading_id)
        if c.part == part
    ]
    return _csv(rows)


def manifest(
    chosen: Sequence[Chosen],
    key_text: str,
    counts: Mapping[Part, Mapping[str, int]],
    inputs_sha256: Mapping[str, str],
) -> dict[str, object]:
    return {
        "protocol_section": "Paper 1 protocol Amendment 3 item 6 (LungGuard-Zone, RQ3, Study 4)",
        "status": "draft: the selection rule needs approval before any reading",
        "selection_rule": SELECTION_RULE,
        "seed": SEED,
        "counts": {part: dict(counts[part]) for part in PARTS},
        "images": {part: sum(c.part == part for c in chosen) for part in PARTS},
        "zones": list(ZONES),
        "key_sha256": hashlib.sha256(key_text.encode("utf-8")).hexdigest(),
        "inputs_sha256": dict(inputs_sha256),
        "public_images_only": True,
    }


def write_kit(
    chosen: Sequence[Chosen],
    out: Path,
    counts: Mapping[Part, Mapping[str, int]],
    inputs_sha256: Mapping[str, str],
    root: Path | None = None,
) -> dict[str, object]:
    """Key, blank sheets and manifest; with ``root``, a display copy of each image by its ID."""
    out.mkdir(parents=True, exist_ok=True)
    key_text = key(chosen)
    (out / "key.csv").write_text(key_text, encoding="utf-8", newline="\n")
    for part in PARTS:
        text = blank_sheet(chosen, part)
        (out / f"{part}_sheet.csv").write_text(text, encoding="utf-8", newline="\n")
    found = manifest(chosen, key_text, counts, inputs_sha256)
    (out / "manifest.json").write_text(
        json.dumps(found, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    if root is not None:
        for c in chosen:
            source = root / c.image.path
            data = source.read_bytes()
            if hashlib.sha256(data).hexdigest() != c.image.sha256:
                raise ValueError(f"{c.image.path} does not match its split-file SHA-256")
            target = out / "display" / c.part / f"{c.reading_id}{source.suffix.lower()}"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    return found


# --- reading the filled sheets back -----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class KeyRow:
    reading_id: str
    part: Part
    category: Category
    path: str


def read_key(text: str) -> list[KeyRow]:
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or tuple(rows[0]) != (
        "reading_id",
        "part",
        "category",
        "source_sha256",
        "source_path",
    ):
        raise ValueError("not a zone-reading key")
    found = []
    for reading_id, part, category, _, path in rows[1:]:
        if part not in PARTS:
            raise ValueError(f"{reading_id}: unknown part {part!r}")
        found.append(
            KeyRow(reading_id, "pilot" if part == "pilot" else "main", Category(category), path)
        )
    return found


@dataclass(frozen=True, slots=True)
class Reading:
    path: str
    zones: tuple[int, ...] | None  # None when the radiologist marked the image unreadable


def read_sheet(text: str, part: Part, key_rows: Sequence[KeyRow]) -> list[Reading]:
    """The filled sheet of one part, checked: every image once, each zone 0 or 1."""
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or tuple(rows[0]) != SHEET_HEADER:
        raise ValueError(f"not a zone-reading sheet (header must be {','.join(SHEET_HEADER)})")
    paths = {k.reading_id: k.path for k in key_rows if k.part == part}
    seen: set[str] = set()
    readings = []
    for row in rows[1:]:
        if len(row) != len(SHEET_HEADER):
            raise ValueError(f"row {row[:1]} has {len(row)} columns, not {len(SHEET_HEADER)}")
        reading_id, readable = row[0].strip(), row[len(ZONES) + 1].strip()
        if reading_id not in paths:
            raise ValueError(f"{reading_id!r} is not a {part} reading ID")
        if reading_id in seen:
            raise ValueError(f"{reading_id} is read twice")
        seen.add(reading_id)
        if readable == "0":
            readings.append(Reading(paths[reading_id], None))
            continue
        if readable != "1":
            raise ValueError(f"{reading_id}: readable must be 1 or 0, not {readable!r}")
        values = [v.strip() for v in row[1 : len(ZONES) + 1]]
        if any(v not in ("0", "1") for v in values):
            raise ValueError(f"{reading_id}: every zone must be 1 (active TB) or 0, got {values}")
        readings.append(Reading(paths[reading_id], tuple(int(v) for v in values)))
    if missing := sorted(set(paths) - seen):
        raise ValueError(f"not read yet: {', '.join(missing)}")
    return sorted(readings, key=lambda r: r.path)
