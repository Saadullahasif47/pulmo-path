"""The Paper 1 report: curves, SVG figures and tables regenerated from score files.

The score files are the synthetic fixtures of test_analysis.py (generated numbers, not data).
"""

import itertools
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

from ml_tests.test_analysis import _seeds
from xray.analysis import cli
from xray.analysis.report import (
    Series,
    build_report,
    line_chart,
    reliability,
    roc_points,
    rq1_table,
)
from xray.metrics.classification import auroc, expected_calibration_error

SVG = "{http://www.w3.org/2000/svg}"


def test_roc_points_trace_the_curve_and_match_auroc() -> None:
    rng = np.random.default_rng(7)
    y = (rng.random(200) < 0.4).astype(np.int8)
    s = rng.normal(y * 1.5, 1.0)

    fpr, tpr = roc_points(y, s)

    assert (fpr[0], tpr[0], fpr[-1], tpr[-1]) == (0.0, 0.0, 1.0, 1.0)
    assert all(a <= b for a, b in itertools.pairwise(fpr))
    assert np.trapezoid(tpr, fpr) == pytest.approx(auroc(y, s))


def test_tied_scores_make_one_diagonal_step() -> None:
    fpr, tpr = roc_points(np.array([1, 0, 1, 0], dtype=np.int8), np.array([0.5, 0.5, 0.9, 0.1]))

    assert list(zip(fpr, tpr, strict=True)) == [(0, 0), (0, 0.5), (0.5, 1.0), (1, 1)]


def test_roc_needs_both_classes() -> None:
    with pytest.raises(ValueError, match="both classes"):
        roc_points(np.ones(4, dtype=np.int8), np.arange(4.0))


def test_reliability_bins_are_the_ece_bins() -> None:
    rng = np.random.default_rng(3)
    p = rng.random(500)
    y = (rng.random(500) < p).astype(np.int8)

    bins = reliability(y, p)

    ece = sum(b.images / 500 * abs(b.observed_rate - b.mean_probability) for b in bins)
    assert ece == pytest.approx(expected_calibration_error(y, p))
    assert sum(b.images for b in bins) == 500


def test_charts_are_valid_accessible_svg() -> None:
    svg = line_chart(
        "ROC, test & <set>",
        "False-positive rate",
        "Sensitivity",
        [
            Series("Lung crop", [0, 0.5, 1], [0, 0.8, 1], "#0F6F74"),
            Series("Full", [0, 1], [0, 1], "#B35C00", "6 4"),
        ],
        diagonal=True,
    )

    root = ET.fromstring(svg)
    assert root.tag == f"{SVG}svg" and root.get("role") == "img"
    title = root.find(f"{SVG}title")
    assert title is not None and title.text == "ROC, test & <set>"
    assert len(root.findall(f"{SVG}polyline")) == 2


def test_the_report_regenerates_tables_and_figures(tmp_path: Path) -> None:
    cal = _seeds(tmp_path, "cal")
    cal_full = _seeds(tmp_path, "calfull", mode="full", signal=1.0, offset=3)
    frozen = tmp_path / "frozen"
    assert (
        cli.main(["freeze", "--calibration", *map(str, cal), "--out", str(frozen / "crop.json")])
        == 0
    )
    assert (
        cli.main(
            ["freeze", "--calibration", *map(str, cal_full), "--out", str(frozen / "full.json")]
        )
        == 0
    )
    internal = _seeds(tmp_path, "int", offset=11)
    internal_full = _seeds(tmp_path, "intfull", mode="full", signal=1.0, offset=17)
    external = _seeds(tmp_path, "ext", categories=("tb_unspecified", "healthy"), offset=23)
    external_full = _seeds(
        tmp_path,
        "extfull",
        categories=("tb_unspecified", "healthy"),
        mode="full",
        signal=1.0,
        offset=29,
    )
    rq1_config = tmp_path / "rq1.json"
    rq1_config.write_text(
        json.dumps(
            {
                "sites": {
                    "ext": {
                        "crop": [str(p) for p in external],
                        "full": [str(p) for p in external_full],
                    }
                },
                "internal": {
                    "crop": [str(p) for p in internal],
                    "full": [str(p) for p in internal_full],
                },
            }
        )
    )
    assert (
        cli.main(["rq1", "--config", str(rq1_config), "--out", str(tmp_path / "rq1.out.json")]) == 0
    )
    config = tmp_path / "report.json"
    config.write_text(
        json.dumps(
            {
                "frozen": {"crop": "frozen/crop.json", "full": "frozen/full.json"},
                "sets": {
                    "internal_test": {
                        "crop": [p.name for p in internal],
                        "full": [p.name for p in internal_full],
                    },
                    "ext": {
                        "crop": [p.name for p in external],
                        "full": [p.name for p in external_full],
                    },
                },
                "rq1": "rq1.out.json",
            }
        )
    )
    out = tmp_path / "reports"

    assert cli.main(["report", "--config", str(config), "--out", str(out)]) == 0

    tables = (out / "results_tables.md").read_text(encoding="utf-8")
    assert "| internal_test | Lung crop | any_tb |" in tables
    assert "| internal_test | Lung crop | active_tb |" in tables
    assert "| ext | Full image | any_tb |" in tables
    assert "**Combined (fixed effect)**" in tables and "Difference-in-differences" in tables
    figures = sorted(p.name for p in (out / "figures").iterdir())
    assert figures == [
        f"{kind}_{name}.svg"
        for kind in ("reliability", "risk_coverage", "roc")
        for name in ("ext", "internal_test")
    ]
    results = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert set(results) == {
        "internal_test/crop",
        "internal_test/full",
        "ext/crop",
        "ext/full",
        "rq1",
    }
    # The same numbers as evaluate: the table quotes the evaluated AUROC.
    crop_auroc = results["internal_test/crop"]["views"]["any_tb"]["auroc"]["estimate"]
    assert f"{crop_auroc:.3f}" in tables

    assert all(b"\r" not in p.read_bytes() for p in out.rglob("*.*"))  # LF everywhere
    # Rebuilding gives byte-identical output (Section 10.4: results regenerate).
    again = build_report(config)
    assert again.markdown == tables


def test_rq1_table_handles_a_result_without_difference_in_differences() -> None:
    table = rq1_table(
        {
            "sites": {
                "a": {
                    "images": 10,
                    "positives": 4,
                    "difference": {"estimate": 0.02, "lower": -0.01, "upper": 0.05},
                    "weight": 1.0,
                }
            },
            "combined": {"estimate": 0.02, "lower": -0.01, "upper": 0.05, "p_value": 0.2},
        }
    )
    assert "0.020 (-0.010-0.050)" in table
    assert "Difference-in-differences" not in table
