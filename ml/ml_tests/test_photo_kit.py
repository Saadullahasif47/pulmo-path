"""LungGuard-Photo capture kit: deterministic, stratified, blind and verified (Section 7).

Split files and images here are generated fixtures, not the real datasets.
"""

import csv
import hashlib
import json
from pathlib import Path

import pytest

from xray.data import photo_kit
from xray.train import cli

HEADER = "split\tlabel\tsha256\tpath"


def _split_file(path: Path, name: str, labels: list[int], root: Path | None = None) -> None:
    lines = [HEADER]
    for i, label in enumerate(labels):
        image = f"{name}/img{i:04d}.png"
        data = f"{name}-{i}".encode()
        if root is not None:
            (root / name).mkdir(parents=True, exist_ok=True)
            (root / image).write_bytes(data)
        lines.append("\t".join((name, str(label), hashlib.sha256(data).hexdigest(), image)))
    lines.append("\t".join(("train", "1", "0" * 64, "other/never.png")))  # other splits ignored
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _sets(tmp_path: Path, root: Path | None = None) -> dict[str, Path]:
    files = {
        "internal_test": (tmp_path / "splits.tsv", [1] * 300 + [0] * 527),
        "shenzhen": (tmp_path / "shenzhen.tsv", [1] * 336 + [0] * 326),
        "montgomery": (tmp_path / "montgomery.tsv", [1] * 58 + [0] * 80),
    }
    for name, (path, labels) in files.items():
        _split_file(path, name, labels, root)
    return {name: path for name, (path, _) in files.items()}


def test_largest_remainder_shares_exactly_the_total() -> None:
    shares = photo_kit.largest_remainder({"a": 827, "b": 662, "c": 138}, 300)

    # 300 x 827/1627 = 152.49, x 662/1627 = 122.07, x 138/1627 = 25.45: the one left over goes
    # to the largest remainder (0.49).
    assert shares == {"a": 153, "b": 122, "c": 25}
    assert sum(shares.values()) == 300
    with pytest.raises(ValueError, match="not enough"):
        photo_kit.largest_remainder({"a": 5}, 6)


def test_the_kit_is_proportional_stratified_blind_and_reproducible(tmp_path: Path) -> None:
    files = _sets(tmp_path)
    by_set = {name: photo_kit.read_split(path, name) for name, path in files.items()}

    selected = photo_kit.sample(by_set)
    again = photo_kit.sample(by_set)

    assert selected == again  # seed 2027: the same kit every time
    assert len(selected) == 300 and len({s.image.path for s in selected}) == 300
    assert [s.photo_id for s in selected] == [f"P{i:03d}" for i in range(1, 301)]
    counts: dict[tuple[str, int], int] = {}
    for s in selected:
        counts[(s.image.source_set, s.image.label)] = (
            counts.get((s.image.source_set, s.image.label), 0) + 1
        )
    # 153 / 122 / 25 by set; within each, by label: 153 x 300/827 = 55.50 TB and 97.49 normal
    # (56 + 97); 122 x 336/662 = 61.92 and 60.08 (62 + 60); 25 x 58/138 = 10.51 and 14.49 (11 + 14).
    assert counts == {
        ("internal_test", 1): 56,
        ("internal_test", 0): 97,
        ("shenzhen", 1): 62,
        ("shenzhen", 0): 60,
        ("montgomery", 1): 11,
        ("montgomery", 0): 14,
    }
    # Blind: photo IDs are not grouped by set or label.
    first_set = selected[0].image.source_set
    assert any(s.image.source_set != first_set for s in selected[:20])


def test_the_command_writes_lists_sheet_manifest_and_verified_copies(tmp_path: Path) -> None:
    root = tmp_path / "data"
    files = _sets(tmp_path, root)
    out = tmp_path / "kit"

    status = cli.main(
        [
            "photo-kit",
            "--split-file",
            str(files["internal_test"]),
            "--shenzhen",
            str(files["shenzhen"]),
            "--montgomery",
            str(files["montgomery"]),
            "--tbx11k-root",
            str(root),
            "--nlm-root",
            str(root),
            "--out",
            str(out),
        ]
    )

    assert status == 0
    with (out / "capture_list.csv").open(encoding="utf-8") as handle:
        listed = list(csv.DictReader(handle))
    with (out / "capture_sheet.csv").open(encoding="utf-8") as handle:
        sheet = list(csv.DictReader(handle))
    assert len(listed) == 300 and len(sheet) == 1800
    assert {(r["phone"], r["lighting"]) for r in sheet} == {
        (phone, light) for phone in photo_kit.PHONES for light in photo_kit.LIGHTING
    }
    assert sheet[0]["expected_file"] == "P001_vivo_v20_android11_office_overhead.jpg"
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"].startswith("draft") and "PROPOSED" in manifest["allocation_rule"]
    assert manifest["photos_to_take"] == 1800 and manifest["public_images_only"] is True
    copies = sorted(p.name for p in (out / "display").iterdir())
    assert copies[0] == "P001.png" and len(copies) == 300
    first = listed[0]
    assert (out / "display" / "P001.png").read_bytes() == (root / first["source_path"]).read_bytes()


def test_a_source_that_changed_since_the_split_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "data"
    files = _sets(tmp_path, root)
    by_set = {name: photo_kit.read_split(path, name) for name, path in files.items()}
    selected = photo_kit.sample(by_set)
    (root / selected[0].image.path).write_bytes(b"tampered")
    roots = {name: root for name in photo_kit.SOURCES}

    with pytest.raises(ValueError, match="SHA-256"):
        photo_kit.write_kit(selected, tmp_path / "kit", {}, roots)


def test_copying_needs_both_roots(tmp_path: Path) -> None:
    files = _sets(tmp_path)
    with pytest.raises(SystemExit, match="both"):
        cli.main(
            [
                "photo-kit",
                "--split-file",
                str(files["internal_test"]),
                "--shenzhen",
                str(files["shenzhen"]),
                "--montgomery",
                str(files["montgomery"]),
                "--tbx11k-root",
                str(tmp_path),
                "--out",
                str(tmp_path / "kit"),
            ]
        )
