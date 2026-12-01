"""run-all: every Paper 1 analysis from the checked results (generated stand-in scores only)."""

import json
from pathlib import Path

import pytest

from ml_tests.test_analysis import _write_scores
from xray.analysis import cli
from xray.analysis.incoming import protocol_runs
from xray.analysis.run_all import SETS


def _incoming(root: Path) -> Path:
    incoming = root / "incoming"
    for run in protocol_runs():
        backbone, mode, seed = run.rsplit("-", 2)
        folder = incoming / run
        folder.mkdir(parents=True)
        signal = 2.5 if mode == "crop" else 1.5  # stand-in scores, not results
        for offset, name in enumerate(("calibration", *SETS)):
            path = _write_scores(
                folder / f"{name}.npz", int(seed), 240, signal, mode=mode, offset=7 * offset
            )
            data = dict(__import__("numpy").load(path))
            data["backbone"] = __import__("numpy").str_(backbone)
            __import__("numpy").savez_compressed(path, **data)
    return incoming


def _frozen(incoming: Path, root: Path) -> Path:
    frozen = root / "frozen"
    for backbone in ("densenet121", "efficientnet_b0", "mobilenet_v3_large"):
        for mode in ("crop", "full"):
            files = sorted(incoming.glob(f"{backbone}-{mode}-*/calibration.npz"))
            argv = ["freeze", "--calibration", *map(str, files)]
            assert cli.main([*argv, "--out", str(frozen / f"{backbone}-{mode}.json")]) == 0
    return frozen


def test_run_all_writes_every_evaluation_rq1_the_report_and_a_summary(tmp_path: Path) -> None:
    incoming = _incoming(tmp_path)
    frozen = _frozen(incoming, tmp_path)
    out = tmp_path / "paper1"

    assert (
        cli.main(
            ["run-all", "--incoming", str(incoming), "--frozen", str(frozen), "--out", str(out)]
        )
        == 0
    )

    assert len(list((out / "eval").glob("*.json"))) == 3 * 2 * 3
    shenzhen = json.loads((out / "eval" / "densenet121-crop-shenzhen.json").read_text())
    assert "site_recalibrated" in shenzhen
    internal = json.loads((out / "eval" / "densenet121-crop-internal_test.json").read_text())
    assert "site_recalibrated" not in internal
    rq1 = json.loads((out / "reports" / "rq1.json").read_text())
    assert set(rq1["sites"]) == {"shenzhen", "montgomery"} and rq1["seeds"] == [7, 13, 42, 99, 2027]
    assert (out / "reports" / "results_tables.md").is_file()
    summary = (out / "summary.md").read_text(encoding="utf-8")
    assert "Combined paired AUROC difference" in summary
    assert summary.count("| densenet121 |") == 6 and "n/a" not in summary.split("## Every")[1]


def test_nothing_is_written_when_inputs_are_missing(tmp_path: Path) -> None:
    incoming = _incoming(tmp_path)
    frozen = _frozen(incoming, tmp_path)
    (incoming / "mobilenet_v3_large-full-42" / "montgomery.npz").unlink()
    out = tmp_path / "paper1"
    with pytest.raises(SystemExit, match="1 inputs missing"):
        cli.main(
            ["run-all", "--incoming", str(incoming), "--frozen", str(frozen), "--out", str(out)]
        )
    assert not out.exists()
