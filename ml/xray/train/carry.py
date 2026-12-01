"""Carry a Kaggle session's work into the next session (ml/notebooks/README.md).

Kaggle empties ``/kaggle/working`` when a session ends and keeps it only as a saved version's
output, which another session can attach as input. That output is capped (about 20 GB) and
should hold few files, so:

- bulky data (TBX11K, the NLM sets, NIH links, CheXmask masks, the code) lives in a scratch folder
  outside ``/kaggle/working`` and is never saved directly;
- ``pack`` writes TBX11K and the NLM sets as two tar archives in ``/kaggle/working/carry``, with a
  manifest holding each archive's SHA-256, the code tag and where TBX11K sits;
- in a later session ``find_saved`` locates the attached version's ``carry/manifest.json`` and
  ``restore`` checks every archive's SHA-256, unpacks them into the scratch folder and copies the
  small results (lung model, splits, records, runs) back into ``/kaggle/working``, together with
  the archives, so the next saved version carries everything again.

No PyTorch here (ADR-004): it only moves files.
"""

import json
import shutil
import tarfile
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from xray.data.manifest import sha256_file

ARCHIVES: Final = {"tbx11k.tar": "tbx11k_raw", "nlm.tar": "nlm"}  # archive -> folder in scratch
# Small results in working: Paper 1's, then the NLM sets' lung records (section 5c) and Paper 1b.
RESULTS: Final = (
    "seg",
    "splits",
    "external",
    "records",
    "runs",
    "quality",
    "external_records",
    "p1b",
)
OLD_BULKY: Final = ("nlm", "tbx11k_raw")  # moved out of working by ``tidy_old_layout``
OLD_DISPOSABLE: Final = ("nih", "seg_data", "splits", "records", "external")
MAX_DEPTH: Final = 4


@dataclass(frozen=True)
class Carry:
    created: str
    code_tag: str
    tbx11k: str  # TBX11K root (imgs/, lists/, annotations/), relative to the scratch folder
    archives: dict[str, str]  # archive name -> SHA-256

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True) + "\n"

    def tbx11k_in(self, data: Path) -> Path:
        """Where TBX11K is once the archives are unpacked into ``data``."""
        return data / self.tbx11k


def pack(
    data: Path,
    carry: Path,
    code_tag: str,
    tbx11k: Path,
    archives: Mapping[str, str] = ARCHIVES,
) -> Carry:
    if not tbx11k.is_relative_to(data):
        raise ValueError("TBX11K must sit inside the scratch folder")
    carry.mkdir(parents=True, exist_ok=True)
    digests: dict[str, str] = {}
    for name, folder in archives.items():
        source = data / folder
        if not source.is_dir():
            raise FileNotFoundError(f"{source} is missing: nothing to pack")
        with tarfile.open(carry / name, "w") as archive:
            archive.add(source, arcname=folder)
        digests[name] = sha256_file(carry / name)
    created = datetime.now(UTC).isoformat(timespec="seconds")
    found = Carry(created, code_tag, tbx11k.relative_to(data).as_posix(), digests)
    (carry / "manifest.json").write_text(found.to_json(), encoding="utf-8")
    return found


def find_saved(inputs: Path, max_depth: int = MAX_DEPTH) -> Path | None:
    """The attached saved ``/kaggle/working`` (the folder holding ``carry/``), if any."""
    found = sorted(
        path.parent.parent
        for depth in range(max_depth + 1)
        for path in inputs.glob("*/" * depth + "carry/manifest.json")
    )
    if len(found) > 1:
        raise ValueError(f"more than one saved version is attached: {found}")
    return found[0] if found else None


def read_carry(saved: Path) -> Carry:
    values = json.loads((saved / "carry" / "manifest.json").read_text(encoding="utf-8"))
    return Carry(**values)


def restore(saved: Path, data: Path, work: Path) -> Carry:
    """Check, unpack and copy a saved version's work into this session."""
    carry = read_carry(saved)
    for name, digest in carry.archives.items():
        if sha256_file(saved / "carry" / name) != digest:
            raise ValueError(f"{name} does not match its SHA-256: the saved copy is damaged")
    data.mkdir(parents=True, exist_ok=True)
    for name in carry.archives:
        # Every member is checked first, the "data" filter (PEP 706) refuses absolute paths, ".."
        # and links leaving the target, and the archive is our own, verified by SHA-256.
        # nosemgrep: tarfile-extractall-traversal
        with tarfile.open(saved / "carry" / name) as archive:
            _check_members(archive, data)
            archive.extractall(data, filter="data")
    for folder in RESULTS:
        if (saved / folder).is_dir():
            shutil.copytree(saved / folder, work / folder, dirs_exist_ok=True)
    shutil.copytree(saved / "carry", work / "carry", dirs_exist_ok=True)
    return carry


def _check_members(archive: tarfile.TarFile, target: Path) -> None:
    """Refuse any member that would land outside ``target`` or is not a file or folder."""
    root = target.resolve()
    for member in archive.getmembers():
        if not (member.isfile() or member.isdir()):
            raise ValueError(f"{member.name}: only files and folders are expected")
        if not (root / member.name).resolve().is_relative_to(root):
            raise ValueError(f"{member.name}: would be written outside {target}")


def tidy_old_layout(work: Path, data: Path) -> list[str]:
    """Move a v0.2 session's bulky folders out of ``work`` and drop what the new code redoes.

    Returns what was moved or removed. The lung model (``seg/``) is kept.
    """
    data.mkdir(parents=True, exist_ok=True)
    done = []
    for folder in OLD_BULKY:
        if (work / folder).is_dir():
            shutil.move(work / folder, data / folder)
            done.append(f"moved {folder}")
    for folder in OLD_DISPOSABLE:
        if (work / folder).exists():
            shutil.rmtree(work / folder)  # NIH entries are symbolic links: never followed
            done.append(f"removed {folder}")
    return done
