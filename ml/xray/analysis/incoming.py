"""Check and unpack the notebook's ``lungguard_runs.zip`` before any analysis (results guide).

The zip holds ``manifest.json`` and ``runs/<run>/{run.json,selection.npz,calibration.npz}``;
from code v0.8 also ``runs/<run>/train.npz`` (DenseNet-121 crop runs: training-split embeddings
for the out-of-distribution gate) and ``quality/selection.tsv`` (blur and glare measures). Every
file must match the SHA-256 in the manifest, and only files the manifest lists, with safe
relative names, are written: anything else in the archive is refused, never extracted. Manifest
names are relative to ``runs/`` except ``quality/...``, which is kept as it is.
"""

import hashlib
import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from xray.train.protocol import BACKBONES, PRIMARY_BACKBONE, seeds_for

_SAFE_NAME: Final = re.compile(
    r"^[a-z0-9_]+-(crop|full)-\d+/"
    r"(run\.json|(selection|calibration|train|internal_test|shenzhen|montgomery)\.npz)$"
    r"|^quality/selection\.tsv$"
)


def _archive_name(name: str) -> str:
    return name if name.startswith("quality/") else f"runs/{name}"


def protocol_runs() -> list[str]:
    """The 22 runs in protocol order (the notebook's queue)."""
    order = (PRIMARY_BACKBONE, *(b for b in BACKBONES if b != PRIMARY_BACKBONE))
    return [
        f"{b}-{mode}-{seed}" for b in order for mode in ("crop", "full") for seed in seeds_for(b)
    ]


@dataclass(frozen=True, slots=True)
class Incoming:
    runs: list[str]
    files: int
    missing: list[str]  # protocol runs not in the zip yet, in protocol order
    code_tag: str
    packed_at: str
    quality: list[str]  # quality-measure files present (none before code v0.8)


def check_and_extract(zip_path: Path, out: Path) -> Incoming:
    with zipfile.ZipFile(zip_path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        listed: dict[str, str] = manifest["files"]
        names = {n for n in archive.namelist() if not n.endswith("/")} - {"manifest.json"}
        expected = {_archive_name(name) for name in listed}
        if names != expected:
            raise ValueError(f"the zip and its manifest disagree: {sorted(names ^ expected)}")
        for name, digest in listed.items():
            if not _SAFE_NAME.match(name):
                raise ValueError(f"unexpected file name in the manifest: {name!r}")
            data = archive.read(_archive_name(name))
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"{name} does not match its SHA-256 in the manifest")
        for name in listed:
            target = out / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(_archive_name(name)))
    runs = sorted(manifest["runs"])
    for run in runs:
        if f"{run}/calibration.npz" not in listed:
            raise ValueError(f"{run} is listed as finished but has no calibration scores")
    return Incoming(
        runs=runs,
        files=len(listed),
        missing=[r for r in protocol_runs() if r not in runs],
        code_tag=str(manifest["code_tag"]),
        packed_at=str(manifest["packed_at"]),
        quality=sorted(name for name in listed if name.startswith("quality/")),
    )
