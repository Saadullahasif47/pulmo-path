"""Download the NLM Shenzhen and Montgomery sets file by file from their registered source (S2).

Each file's size is checked against the published folder listing, partial files are never kept,
and files already present with the right size are skipped, so an interrupted run can resume.
Only the official NLM host is ever contacted.
"""

import shutil
import tempfile
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Final
from urllib.parse import urljoin, urlparse

from xray.data.sources import nlm_listing

NLM_ROOT: Final = "https://data.lhncbc.nlm.nih.gov/public/Tuberculosis-Chest-X-ray-Datasets/"
NLM_FOLDERS: Final = {
    "shenzhen": ("Shenzhen-Hospital-CXR-Set/CXR_png/",),
    "montgomery": (
        "Montgomery-County-CXR-Set/MontgomerySet/CXR_png/",
        "Montgomery-County-CXR-Set/MontgomerySet/ManualMask/leftMask/",
        "Montgomery-County-CXR-Set/MontgomerySet/ManualMask/rightMask/",
    ),
}
USER_AGENT: Final = "LungGuard-research-download/0.1"
TIMEOUT_S: Final = 60

Fetch = Callable[[str], bytes]


def _fetch(url: str) -> bytes:
    if urlparse(url).netloc != urlparse(NLM_ROOT).netloc:
        raise ValueError("refusing a host outside the registered NLM source")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
        data: bytes = response.read()
        return data


def download_nlm(dataset: str, out: Path, fetch: Fetch = _fetch) -> list[Path]:
    """Download every file of ``dataset`` into ``out``; returns the files written or kept."""
    if dataset not in NLM_FOLDERS:
        raise ValueError(f"unknown NLM dataset {dataset!r}")
    written: list[Path] = []
    for folder in NLM_FOLDERS[dataset]:
        url = urljoin(NLM_ROOT, folder)
        listing = nlm_listing(fetch(urljoin(url, "index.html")).decode("utf-8"))
        if not listing:
            raise ValueError(f"no files listed at {folder}")
        target_dir = out / folder
        target_dir.mkdir(parents=True, exist_ok=True)
        for name, size in listing:
            target = target_dir / name
            if target.is_file() and target.stat().st_size == size:
                written.append(target)
                continue
            data = fetch(urljoin(url, name))
            if len(data) != size:
                raise ValueError(f"{name}: got {len(data)} bytes, listing says {size}")
            with tempfile.NamedTemporaryFile(dir=target_dir, delete=False) as handle:
                handle.write(data)
            shutil.move(handle.name, target)
            written.append(target)
    return written
