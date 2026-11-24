"""File manifests: SHA-256 and size of every dataset file (protocol v1 Section 2; ADR-004).

A manifest is a tab-separated file ``sha256<TAB>size<TAB>path`` sorted by path, with POSIX
paths relative to the dataset root. Its own digest goes into split files and model manifests.
"""

import hashlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

CHUNK_BYTES = 1 << 20
HEADER = "sha256\tsize\tpath"


@dataclass(frozen=True, slots=True, order=True)
class FileEntry:
    path: str
    sha256: str
    size: int


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(root: Path, suffixes: Iterable[str] | None = None) -> list[FileEntry]:
    """Every regular file under ``root`` (optionally only these suffixes), sorted by path."""
    wanted = None if suffixes is None else {s.lower() for s in suffixes}
    entries = [
        FileEntry(path.relative_to(root).as_posix(), sha256_file(path), path.stat().st_size)
        for path in root.rglob("*")
        if path.is_file() and (wanted is None or path.suffix.lower() in wanted)
    ]
    return sorted(entries)


def render(entries: Sequence[FileEntry]) -> str:
    lines = [HEADER, *(f"{e.sha256}\t{e.size}\t{e.path}" for e in sorted(entries))]
    return "\n".join(lines) + "\n"


def parse(text: str) -> list[FileEntry]:
    lines = text.splitlines()
    if not lines or lines[0] != HEADER:
        raise ValueError("not a manifest: missing header")
    entries = []
    for number, line in enumerate(lines[1:], start=2):
        parts = line.split("\t")
        if len(parts) != 3 or len(parts[0]) != 64:
            raise ValueError(f"manifest line {number} is malformed")
        entries.append(FileEntry(parts[2], parts[0], int(parts[1])))
    return entries


def digest(entries: Sequence[FileEntry]) -> str:
    """SHA-256 of the rendered manifest: one value that changes if any file changes."""
    return hashlib.sha256(render(entries).encode("utf-8")).hexdigest()


def verify(root: Path, entries: Sequence[FileEntry]) -> list[str]:
    """Problems found (missing or changed files); an empty list means the data match."""
    problems = []
    for entry in entries:
        path = root / entry.path
        if not path.is_file():
            problems.append(f"missing: {entry.path}")
        elif path.stat().st_size != entry.size or sha256_file(path) != entry.sha256:
            problems.append(f"changed: {entry.path}")
    return problems
