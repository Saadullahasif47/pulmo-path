"""Paper 1b data steps: external sets as training sources, and combined folds (fixtures only)."""

import json
from pathlib import Path

import pytest

from xray.data import multisource
from xray.data.multisource import Row, Source
from xray.train import cli

HEADER = multisource.HEADER


def _external(name: str, tb: int, normal: int) -> str:
    lines = [HEADER]
    for i in range(tb + normal):
        label = 1 if i < tb else 0
        lines.append(f"{name}\t{label}\t{i:064x}\t{name}/img{i:03d}_{label}.png")
    return "\n".join(lines) + "\n"


def test_partition_is_70_15_15_per_label_and_reproducible() -> None:
    rows = multisource.read_rows(_external("montgomery", 58, 80))
    parts = multisource.partition(rows)

    assert parts == multisource.partition(rows)
    assert sorted(r.path for r in parts) == sorted(r.path for r in rows)
    for label, total in ((1, 58), (0, 80)):
        counts = {
            name: sum(r.split == name and r.label == label for r in parts)
            for name in multisource.FIT_PARTITIONS
        }
        assert sum(counts.values()) == total
        assert abs(counts["train"] - 0.70 * total) < 1
        assert abs(counts["selection"] - 0.15 * total) < 1
    assert multisource.partition(rows, seed=1) != parts


def test_partition_needs_one_external_set() -> None:
    rows = [Row("a", 1, "0" * 64, "x.png"), Row("b", 0, "1" * 64, "y.png")]
    with pytest.raises(ValueError, match="one external set"):
        multisource.partition(rows)


def _records(rows: list[Row]) -> list[dict[str, object]]:
    return [{"path": r.path, "category": "healthy", "mask_ok": True} for r in rows]


def test_combine_keeps_fit_partitions_prefixes_paths_and_names_the_source() -> None:
    tbx = [
        Row("train", 1, "a" * 64, "tb/t1.png"),
        Row("selection", 0, "b" * 64, "health/h1.png"),
        Row("calibration", 0, "c" * 64, "health/h2.png"),
        Row("internal_test", 1, "d" * 64, "tb/t9.png"),
    ]
    shenzhen = multisource.partition(multisource.read_rows(_external("shenzhen", 10, 10)))
    split_text, records_text = multisource.combine(
        [
            Source("tbx11k", "tbx11k", tbx, _records(tbx), zone_labels=True),
            Source("shenzhen", "nlm", shenzhen, _records(shenzhen)),
        ]
    )
    rows = multisource.read_rows(split_text)
    paths = [r.path for r in rows]

    assert "tbx11k/tb/t9.png" not in paths  # a source's own test image never trains
    assert "tbx11k/tb/t1.png" in paths and len(rows) == 3 + 20
    assert all(p.startswith(("tbx11k/", "nlm/shenzhen/")) for p in paths)
    records = json.loads(records_text)
    assert records["sources"] == ["tbx11k", "shenzhen"]
    by_path = {r["path"]: r for r in records["records"]}
    assert by_path["tbx11k/tb/t1.png"]["source"] == "tbx11k"
    assert by_path["tbx11k/tb/t1.png"]["zones_known"] is True
    assert by_path["nlm/shenzhen/img000_1.png"]["zones_known"] is False  # no TB boxes
    assert set(by_path) == set(paths)


def test_combine_refuses_a_path_in_two_sources_and_empty_folds() -> None:
    row = [Row("train", 1, "a" * 64, "same.png")]
    with pytest.raises(ValueError, match="two sources"):
        multisource.combine([Source("a", "p", row, []), Source("b", "p", row, [])])
    test_only = [Row("internal_test", 1, "a" * 64, "x.png")]
    with pytest.raises(ValueError, match="no training images"):
        multisource.combine([Source("a", "p", test_only, [])])


def test_the_two_pipeline_steps(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    external = tmp_path / "montgomery.tsv"
    external.write_text(_external("montgomery", 6, 8), encoding="utf-8")
    parts = tmp_path / "parts" / "montgomery.tsv"
    args = cli.build_parser().parse_args(
        ["partition-source", "--split-file", str(external), "--out", str(parts)]
    )
    assert args.run(args) == 0
    assert b"\r" not in parts.read_bytes()
    assert '"train"' in capsys.readouterr().out

    tbx_split = tmp_path / "splits.tsv"
    tbx_split.write_text(HEADER + "\ntrain\t1\t" + "a" * 64 + "\ttb/t1.png\n", encoding="utf-8")
    tbx_records = tmp_path / "records.json"
    tbx_records.write_text(
        json.dumps(
            {"records": _records(multisource.read_rows(tbx_split.read_text(encoding="utf-8")))}
        ),
        encoding="utf-8",
    )
    mont_records = tmp_path / "mont_records.json"
    mont_records.write_text(
        json.dumps({"records": _records(multisource.read_rows(parts.read_text(encoding="utf-8")))}),
        encoding="utf-8",
    )
    config = tmp_path / "fold.json"
    config.write_text(
        json.dumps(
            {
                "sources": [
                    {
                        "name": "tbx11k",
                        "prefix": "tbx11k",
                        "split_file": str(tbx_split),
                        "records": str(tbx_records),
                    },
                    {
                        "name": "montgomery",
                        "prefix": "nlm",
                        "split_file": str(parts),
                        "records": str(mont_records),
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "fold"
    args = cli.build_parser().parse_args(
        ["combine-sources", "--config", str(config), "--out", str(out)]
    )
    assert args.run(args) == 0
    rows = multisource.read_rows((out / "splits.tsv").read_text(encoding="utf-8"))
    assert len(rows) == 1 + 14
    assert "15 images from tbx11k, montgomery" in capsys.readouterr().out
