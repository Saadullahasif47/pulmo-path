"""LungGuard-Zone reading kit and agreement (RQ3, Study 4). Generated fixtures only."""

import csv
import hashlib
import io
import json
from pathlib import Path

import numpy as np
import pytest

from ml_tests.test_analysis import CYCLE, _seeds
from xray.analysis import cli as analysis_cli
from xray.analysis.zone_agreement import agreement_report
from xray.data import zone_reading
from xray.data.zone_reading import Reading
from xray.train import cli as train_cli
from xray.zones.geometry import ZONES

N = 300


def _fixture(tmp_path: Path, root: Path | None = None) -> tuple[Path, Path]:
    """Internal test of 300 images in the analysis tests' category cycle; RU = active TB."""
    lines = ["split\tlabel\tsha256\tpath"]
    records = []
    for i in range(N):
        path, category = f"img{i:04d}.png", CYCLE[i % len(CYCLE)]
        data = f"image-{i}".encode()
        if root is not None:
            root.mkdir(parents=True, exist_ok=True)
            (root / path).write_bytes(data)
        lines.append(f"internal_test\t{int(category.startswith('tb'))}\t")
        lines[-1] += f"{hashlib.sha256(data).hexdigest()}\t{path}"
        zones = {z: int(z == "RU" and category == "tb_active") for z in ZONES}
        records.append({"path": path, "category": category, "mask_ok": True, "zones": zones})
    lines.append("train\t1\t" + "0" * 64 + "\tother.png")
    records.append({"path": "other.png", "category": "tb_active", "mask_ok": True, "zones": {}})
    records[7]["mask_ok"] = False  # no zones without a lung mask: never offered for reading
    split, rec = tmp_path / "splits.tsv", tmp_path / "records.json"
    split.write_text("\n".join(lines) + "\n", encoding="utf-8")
    rec.write_text(json.dumps({"records": records}), encoding="utf-8")
    return split, rec


def _pool(tmp_path: Path) -> list[zone_reading.Candidate]:
    split, rec = _fixture(tmp_path)
    by_path = {r["path"]: r for r in json.loads(rec.read_text("utf-8"))["records"]}
    return zone_reading.candidates(split.read_text("utf-8"), by_path)


def test_candidates_are_mask_passing_internal_test_images(tmp_path: Path) -> None:
    pool = _pool(tmp_path)
    assert len(pool) == N - 1 and "img0007.png" not in {c.path for c in pool}
    assert "other.png" not in {c.path for c in pool}
    assert pool[0].weak_zones == (1, 0, 0, 0, 0, 0) and pool[0].stratum == "tb"
    assert pool[1].stratum == "no_tb" and pool[5].stratum == "tb"  # inactive TB is TB too


def test_the_two_parts_are_stratified_disjoint_blind_and_reproducible(tmp_path: Path) -> None:
    pool = _pool(tmp_path)
    chosen = zone_reading.sample(pool)
    assert chosen == zone_reading.sample(pool)
    parts: tuple[tuple[zone_reading.Part, str, int], ...] = (("pilot", "ZP", 2), ("main", "ZR", 3))
    for part, prefix, digits in parts:
        mine = [c for c in chosen if c.part == part]
        wanted = zone_reading.PROPOSED_COUNTS[part]
        assert len(mine) == sum(wanted.values())
        assert sum(c.image.stratum == "tb" for c in mine) == wanted["tb"]
        ids = [c.reading_id for c in mine]
        assert sorted(ids) == [f"{prefix}{i:0{digits}d}" for i in range(1, len(mine) + 1)]
        # reading order is not path order, so neighbours in the sheet are not neighbours on disk
        by_id = [c.image.path for c in sorted(mine, key=lambda c: c.reading_id)]
        assert by_id != sorted(by_id)
    pilot = {c.image.path for c in chosen if c.part == "pilot"}
    main = {c.image.path for c in chosen if c.part == "main"}
    assert not pilot & main  # the pilot is disjoint from the RQ3 test set


def test_the_protocol_minimums_and_the_pool_size_are_enforced(tmp_path: Path) -> None:
    pool = _pool(tmp_path)
    with pytest.raises(ValueError, match="at least 40 pilot"):
        zone_reading.sample(
            pool, {"pilot": {"tb": 20, "no_tb": 10}, "main": {"tb": 100, "no_tb": 50}}
        )
    with pytest.raises(ValueError, match="at least 150 main"):
        zone_reading.sample(
            pool, {"pilot": {"tb": 30, "no_tb": 10}, "main": {"tb": 99, "no_tb": 50}}
        )
    with pytest.raises(ValueError, match="tb images wanted"):
        zone_reading.sample(
            pool, {"pilot": {"tb": 30, "no_tb": 10}, "main": {"tb": 130, "no_tb": 50}}
        )


def _kit(tmp_path: Path, root: Path | None = None) -> Path:
    split, rec = _fixture(tmp_path, root)
    out = tmp_path / "kit"
    argv = ["zone-reading-kit", "--split-file", str(split), "--records", str(rec)]
    argv += ["--out", str(out)] + (["--root", str(root)] if root else [])
    args = train_cli.build_parser().parse_args(argv)
    assert args.run(args) == 0
    return out


def test_the_kit_hides_everything_but_the_reading_id(tmp_path: Path) -> None:
    root = tmp_path / "imgs"
    out = _kit(tmp_path, root)
    for name in ("key.csv", "pilot_sheet.csv", "main_sheet.csv", "manifest.json"):
        assert b"\r" not in (out / name).read_bytes(), name
    for part, count in (("pilot", 40), ("main", 150)):
        sheet = (out / f"{part}_sheet.csv").read_text(encoding="utf-8")
        assert "img0" not in sheet and "tb_" not in sheet and "healthy" not in sheet
        rows = list(csv.reader(io.StringIO(sheet)))
        assert tuple(rows[0]) == zone_reading.SHEET_HEADER and len(rows) == count + 1
        shown = sorted((out / "display" / part).iterdir())
        assert len(shown) == count and all(p.name.startswith(("ZP", "ZR")) for p in shown)
    key_rows = zone_reading.read_key((out / "key.csv").read_text(encoding="utf-8"))
    first = next(k for k in key_rows if k.reading_id == "ZR001")
    copy = (out / "display" / "main" / "ZR001.png").read_bytes()
    assert copy == (root / first.path).read_bytes()
    found = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert found["status"].startswith("draft") and found["images"] == {"pilot": 40, "main": 150}
    assert found["key_sha256"] == hashlib.sha256((out / "key.csv").read_bytes()).hexdigest()


def test_a_changed_image_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "imgs"
    split, rec = _fixture(tmp_path, root)
    for i in range(N):
        (root / f"img{i:04d}.png").write_bytes(b"changed")
    pool = zone_reading.candidates(
        split.read_text("utf-8"),
        {r["path"]: r for r in json.loads(rec.read_text("utf-8"))["records"]},
    )
    with pytest.raises(ValueError, match="SHA-256"):
        zone_reading.write_kit(
            zone_reading.sample(pool), tmp_path / "k", zone_reading.PROPOSED_COUNTS, {}, root
        )


def _fill(out: Path, part: zone_reading.Part, *, unreadable: str = "") -> Path:
    """The radiologist's sheet, here copying the weak labels (RU = active TB)."""
    key_rows = zone_reading.read_key((out / "key.csv").read_text(encoding="utf-8"))
    cats = {k.reading_id: k.category.value for k in key_rows}
    rows = list(csv.reader(io.StringIO((out / f"{part}_sheet.csv").read_text("utf-8"))))
    for row in rows[1:]:
        zones = [int(z == "RU" and cats[row[0]] == "tb_active") for z in ZONES]
        readable = "0" if row[0] == unreadable else "1"
        row[1:] = [*map(str, zones), readable, "reader 1", "2026-12-01", ""]
    filled = out / f"{part}_filled.csv"
    with filled.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)
    return filled


def test_filled_sheets_are_checked_before_anything_is_computed(tmp_path: Path) -> None:
    out = _kit(tmp_path)
    key_rows = zone_reading.read_key((out / "key.csv").read_text(encoding="utf-8"))
    good = _fill(out, "pilot", unreadable="ZP03").read_text(encoding="utf-8")
    readings = zone_reading.read_sheet(good, "pilot", key_rows)
    assert len(readings) == 40 and sum(r.zones is None for r in readings) == 1

    lines = good.splitlines()
    cases = {
        "not a pilot reading ID": [*lines, "ZR001,0,0,0,0,0,0,1,,,"],
        "read twice": [*lines, lines[1]],
        "not read yet": lines[:-1],
        "every zone must be": [lines[0], lines[1].replace(",0,", ",2,", 1), *lines[2:]],
        "readable must be": [lines[0], *(ln.replace(",1,reader", ",,reader") for ln in lines[1:])],
        "not a zone-reading sheet": ["id,RU", *lines[1:]],
    }
    for message, broken in cases.items():
        with pytest.raises(ValueError, match=message):
            zone_reading.read_sheet("\n".join(broken) + "\n", "pilot", key_rows)


def test_agreement_per_zone_with_unreadable_images_left_out() -> None:
    readings = [
        Reading("a", (1, 0, 0, 0, 0, 0)),
        Reading("b", (0, 0, 0, 0, 0, 0)),
        Reading("c", (1, 1, 0, 0, 0, 0)),
        Reading("d", None),
    ]
    weak = {"a": (1, 0, 0, 0, 0, 0), "b": (0, 0, 0, 0, 0, 0), "c": (1, 1, 0, 0, 0, 0)}
    model = {"a": (1, 0, 0, 0, 0, 0), "b": (1, 0, 0, 0, 0, 0), "c": (1, 0, 0, 0, 0, 1)}
    report = agreement_report(readings, weak, model)
    assert report["images_read"] == 3 and report["images_unreadable"] == 1
    vs_weak, vs_model = report["vs_weak_labels"], report["vs_model"]
    assert isinstance(vs_weak, dict) and isinstance(vs_model, dict)
    assert vs_weak["RU"]["kappa"] == 1.0 and vs_weak["involved_count_mae"] == 0.0
    assert vs_model["RU"]["pabak"] == pytest.approx(2 * (2 / 3) - 1)
    assert vs_model["RU"]["prevalence_radiologist"] == pytest.approx(2 / 3)
    assert vs_model["RU"]["prevalence_other"] == 1.0
    assert vs_model["involved_count_mae"] == pytest.approx((0 + 1 + 0) / 3)
    with pytest.raises(ValueError, match="no zones for 1 read images"):
        agreement_report(readings, {"a": weak["a"], "b": weak["b"]})


def test_the_pilot_and_main_commands(tmp_path: Path) -> None:
    out = _kit(tmp_path)
    common = ["--key", str(out / "key.csv"), "--records", str(tmp_path / "records.json")]
    pilot = tmp_path / "pilot.json"
    argv = ["zone-agreement", *common, "--part", "pilot", "--out", str(pilot)]
    assert analysis_cli.main([*argv, "--sheet", str(_fill(out, "pilot"))]) == 0
    result = json.loads(pilot.read_text(encoding="utf-8"))
    assert result["part"] == "pilot" and "vs_model" not in result
    assert result["vs_weak_labels"]["RU"]["kappa"] == 1.0  # the sheet copied the weak labels

    cal = [str(p) for p in _seeds(tmp_path, "cal")]
    frozen = tmp_path / "frozen.json"
    assert analysis_cli.main(["freeze", "--calibration", *cal, "--out", str(frozen)]) == 0
    with pytest.raises(SystemExit, match="weak-label rule only"):
        analysis_cli.main(
            [*argv, "--sheet", str(out / "pilot_filled.csv"), "--frozen", str(frozen)]
        )

    main = tmp_path / "main.json"
    argv = ["zone-agreement", *common, "--part", "main", "--sheet", str(_fill(out, "main"))]
    with pytest.raises(SystemExit, match="needs --frozen and --scores"):
        analysis_cli.main([*argv, "--out", str(main)])
    scored = [str(p) for p in _seeds(tmp_path, "test", offset=11)]
    argv += ["--frozen", str(frozen), "--scores", *scored, "--out", str(main)]
    assert analysis_cli.main(argv) == 0
    result = json.loads(main.read_text(encoding="utf-8"))
    assert result["images_read"] == 150
    ru = result["vs_model"]["RU"]
    assert 0.0 < ru["kappa"] <= 1.0 and ru["kappa_lower"] <= ru["kappa"] <= ru["kappa_upper"]
    assert np.isfinite(result["vs_model"]["involved_count_mae"])
