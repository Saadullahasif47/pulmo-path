"""LungGuard-Photo capture kit for RQ2 (protocol Section 7). Plain Python, no PyTorch.

The protocol fixes 300 source images, sampled at seed 2027 and stratified by label, from the
TBX11K internal test, Shenzhen and Montgomery, each photographed with 3 phones under 2 lighting
conditions. It does not fix how the 300 are shared between the three sets. ``ALLOCATION_RULE``
is the **proposed** rule (proportional to each set's size, then to each label within the set,
largest remainders); it must be approved and recorded as a dated amendment before any capture,
and the kit's manifest says so.

Photo IDs are assigned in a shuffled order, so the person photographing sees neither the set nor
the label; ``capture_list.csv`` holds the link back to each source image.
"""

import csv
import hashlib
import io
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np

SEED: Final = 2027
TOTAL: Final = 300
SOURCES: Final = ("internal_test", "shenzhen", "montgomery")
ALLOCATION_RULE: Final = (
    "PROPOSED, pending approval as a dated amendment: proportional to each set's image count, "
    "then to each label within the set, largest remainders (ties to the earlier set or label)"
)
# Section 7: the reference vivo V20 on Android 11 and two phones named before capture.
PHONES: Final = ("vivo_v20_android11", "phone_2", "phone_3")
LIGHTING: Final = ("office_overhead", "daylight_window")


@dataclass(frozen=True, slots=True)
class SourceImage:
    source_set: str
    path: str
    label: int
    sha256: str


@dataclass(frozen=True, slots=True)
class Selected:
    photo_id: str
    image: SourceImage


def read_split(path: Path, split: str) -> list[SourceImage]:
    """Rows of one split (``split\\tlabel\\tsha256\\tpath``), sorted by path."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        name, label, sha, image = line.split("\t")
        if name == split:
            rows.append(SourceImage(split, image, int(label), sha))
    return sorted(rows, key=lambda r: r.path)


def largest_remainder(weights: Mapping[str, int], total: int) -> dict[str, int]:
    """Integer shares of ``total`` proportional to ``weights`` (Hamilton's method)."""
    whole = sum(weights.values())
    if whole <= 0 or total > whole:
        raise ValueError("not enough images to draw from")
    exact = {key: total * w / whole for key, w in weights.items()}
    shares = {key: int(value) for key, value in exact.items()}
    order = sorted(weights, key=lambda key: (-(exact[key] - shares[key]), list(weights).index(key)))
    for key in order[: total - sum(shares.values())]:
        shares[key] += 1
    return shares


def sample(
    by_set: Mapping[str, Sequence[SourceImage]], total: int = TOTAL, seed: int = SEED
) -> list[Selected]:
    rng = np.random.default_rng(seed)
    per_set = largest_remainder({name: len(by_set[name]) for name in SOURCES}, total)
    chosen: list[SourceImage] = []
    for name in SOURCES:
        rows = list(by_set[name])
        labels = sorted({r.label for r in rows})
        per_label = largest_remainder(
            {str(label): sum(r.label == label for r in rows) for label in labels}, per_set[name]
        )
        for label in labels:
            members = [r for r in rows if r.label == label]
            picks = rng.choice(len(members), per_label[str(label)], replace=False)
            chosen.extend(members[i] for i in sorted(picks.tolist()))
    order = rng.permutation(len(chosen))
    return [Selected(f"P{rank + 1:03d}", chosen[i]) for rank, i in enumerate(order.tolist())]


def _csv(rows: Sequence[Sequence[object]]) -> str:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def capture_list(selected: Sequence[Selected]) -> str:
    rows: list[Sequence[object]] = [
        ("photo_id", "source_set", "label", "source_sha256", "source_path")
    ]
    rows += [
        (s.photo_id, s.image.source_set, s.image.label, s.image.sha256, s.image.path)
        for s in sorted(selected, key=lambda s: s.photo_id)
    ]
    return _csv(rows)


def capture_sheet(selected: Sequence[Selected]) -> str:
    """One row per photo to take; the operator fills ``captured_at``, ``operator`` and notes."""
    rows: list[Sequence[object]] = [
        ("photo_id", "phone", "lighting", "expected_file", "captured_at", "operator", "notes")
    ]
    for phone in PHONES:
        for light in LIGHTING:
            rows += [
                (s.photo_id, phone, light, f"{s.photo_id}_{phone}_{light}.jpg", "", "", "")
                for s in sorted(selected, key=lambda s: s.photo_id)
            ]
    return _csv(rows)


def manifest(
    selected: Sequence[Selected], list_text: str, split_digests: Mapping[str, str]
) -> dict[str, object]:
    counts: dict[str, dict[str, int]] = {}
    for s in selected:
        by_label = counts.setdefault(s.image.source_set, {})
        by_label[str(s.image.label)] = by_label.get(str(s.image.label), 0) + 1
    return {
        "protocol_section": "Paper 1 protocol Section 7 (LungGuard-Photo, RQ2)",
        "status": "draft: the allocation rule needs approval before capture",
        "allocation_rule": ALLOCATION_RULE,
        "seed": SEED,
        "images": len(selected),
        "counts": counts,
        "phones": list(PHONES),
        "lighting": list(LIGHTING),
        "photos_to_take": len(selected) * len(PHONES) * len(LIGHTING),
        "capture_list_sha256": hashlib.sha256(list_text.encode("utf-8")).hexdigest(),
        "split_files_sha256": dict(split_digests),
        "public_images_only": True,
    }


def write_kit(
    selected: Sequence[Selected],
    out: Path,
    split_digests: Mapping[str, str],
    roots: Mapping[str, Path] | None = None,
) -> dict[str, object]:
    """Write the lists and manifest; with ``roots``, copy each source as ``display/<photo_id>``."""
    out.mkdir(parents=True, exist_ok=True)
    list_text = capture_list(selected)
    (out / "capture_list.csv").write_text(list_text, encoding="utf-8")
    (out / "capture_sheet.csv").write_text(capture_sheet(selected), encoding="utf-8")
    found = manifest(selected, list_text, split_digests)
    (out / "manifest.json").write_text(
        json.dumps(found, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    if roots is not None:
        display = out / "display"
        display.mkdir(exist_ok=True)
        for s in selected:
            source = roots[s.image.source_set] / s.image.path
            data = source.read_bytes()
            if hashlib.sha256(data).hexdigest() != s.image.sha256:
                raise ValueError(f"{s.image.path} does not match its split-file SHA-256")
            (display / f"{s.photo_id}{source.suffix.lower()}").write_bytes(data)
    return found
