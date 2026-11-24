"""Seed averaging, freezing and evaluation of operating points (protocol Sections 4-6;
Amendment 1; DEC-12). Generated score files only exercise the code."""

import json
from pathlib import Path

import numpy as np
import pytest

from xray.analysis import cli
from xray.analysis.evaluate import compare_inputs, evaluate
from xray.analysis.freeze import FrozenPoint, freeze
from xray.analysis.scores import Scores, average_seeds, load_scores, subset
from xray.uncertainty.calibration import sigmoid


def _write_scores(path: Path, seed: int, n: int = 300, signal: float = 2.0) -> Path:
    rng = np.random.default_rng(seed)
    labels = (np.arange(n) % 3 == 0).astype(np.int8)  # same labels for every seed
    tb = rng.normal(labels * signal, 1.0)
    zone_labels = np.zeros((n, 6), dtype=np.int8)
    zone_labels[:, 0] = labels  # RU involved in every TB image
    zone_logits = rng.normal(zone_labels * 2.0 - 1.0, 1.0)
    ids = np.array([f"img{i:04d}.png" for i in range(n)])[::-1]  # unsorted on purpose
    np.savez_compressed(
        path,
        image_ids=ids,
        labels=labels[::-1],
        tb_logits=tb[::-1],
        zone_logits=zone_logits[::-1],
        zone_labels=zone_labels[::-1],
        embeddings=np.zeros((n, 4)),
    )
    return path


def _seeds(tmp_path: Path, name: str, signal: float = 2.0) -> list[Path]:
    return [_write_scores(tmp_path / f"{name}-{s}.npz", s, signal=signal) for s in (13, 42, 2027)]


def test_scores_load_sorted_and_seeds_average_in_probability_space(tmp_path: Path) -> None:
    runs = [load_scores(p) for p in _seeds(tmp_path, "cal")]
    averaged = average_seeds(runs)

    assert averaged.image_ids.tolist() == sorted(averaged.image_ids.tolist())
    expected = np.mean([sigmoid(r.tb_logits) for r in runs], axis=0)
    assert np.allclose(sigmoid(averaged.tb_logits), expected)
    assert averaged.digest != runs[0].digest
    assert subset(averaged, ["img0003.png", "img0001.png"]).image_ids.tolist() == [
        "img0001.png",
        "img0003.png",
    ]


def test_mismatched_seed_runs_are_never_mixed(tmp_path: Path) -> None:
    run = load_scores(_write_scores(tmp_path / "a.npz", 1))
    fewer = subset(run, run.image_ids[:-1].tolist())
    relabelled = Scores(
        run.image_ids, 1 - run.labels, run.tb_logits, run.zone_logits, run.zone_labels, "x"
    )

    for other in (fewer, relabelled):
        with pytest.raises(ValueError):
            average_seeds([run, other])
    with pytest.raises(ValueError):
        average_seeds([])
    with pytest.raises(ValueError, match="duplicate"):
        Scores(
            np.array(["a", "a"]),
            np.array([0, 1], dtype=np.int8),
            np.zeros(2),
            np.zeros((2, 6)),
            np.zeros((2, 6), dtype=np.int8),
            "x",
        )


def test_freezing_fits_on_calibration_only_and_round_trips_as_json(tmp_path: Path) -> None:
    calibration = average_seeds([load_scores(p) for p in _seeds(tmp_path, "cal")])
    frozen = freeze(calibration, "densenet121", "crop")

    assert frozen.protocol == "paper1-protocol-v1.2"
    assert frozen.calibration_images == 300
    assert frozen.temperature > 0
    assert frozen.band_lower <= frozen.threshold <= frozen.band_upper
    assert frozen.zone_temperatures[1:] == (1.0,) * 5  # zones with one class are not scaled
    assert FrozenPoint.from_json(frozen.to_json()) == frozen


def test_evaluation_uses_the_frozen_point_and_reports_every_metric(tmp_path: Path) -> None:
    calibration = average_seeds([load_scores(p) for p in _seeds(tmp_path, "cal")])
    frozen = freeze(calibration, "densenet121", "crop")
    test = average_seeds(
        [load_scores(_write_scores(tmp_path / f"t{s}.npz", 100 + s)) for s in (1, 2, 3)]
    )

    result = evaluate(frozen, test, "internal_test")

    assert result["set"] == "internal_test" and result["images"] == 300
    auroc = result["auroc"]
    assert isinstance(auroc, dict) and auroc["lower"] < auroc["estimate"] < auroc["upper"]
    assert 0.5 < auroc["estimate"] < 1.0
    for key in ("ece", "brier", "aurc", "selective_risk_at_80_coverage"):
        assert isinstance(result[key], float)
    zones = result["zones"]
    assert isinstance(zones, dict) and zones["RU"]["auroc"] > 0.5 and zones["RM"]["auroc"] is None
    # Evaluating never changes the frozen point.
    assert freeze(calibration, "densenet121", "crop") == frozen


def test_rq1_compares_crop_and_full_on_the_same_images(tmp_path: Path) -> None:
    crop = average_seeds([load_scores(p) for p in _seeds(tmp_path, "crop", signal=2.5)])
    full = average_seeds([load_scores(p) for p in _seeds(tmp_path, "full", signal=0.8)])

    result = compare_inputs(crop, full)

    assert result["images"] == 300
    difference, p_value = result["difference"], result["p_value"]
    assert isinstance(difference, float) and difference > 0
    assert isinstance(p_value, float) and p_value < 0.05


def test_the_analysis_command_freezes_evaluates_and_compares(tmp_path: Path) -> None:
    cal = [str(p) for p in _seeds(tmp_path, "cal")]
    frozen = tmp_path / "frozen" / "densenet121-crop.json"
    assert (
        cli.main(
            [
                "freeze",
                "--calibration",
                *cal,
                "--backbone",
                "densenet121",
                "--mode",
                "crop",
                "--out",
                str(frozen),
            ]
        )
        == 0
    )
    out = tmp_path / "eval.json"
    assert (
        cli.main(
            [
                "evaluate",
                "--frozen",
                str(frozen),
                "--scores",
                *cal,
                "--set-name",
                "calibration",
                "--out",
                str(out),
            ]
        )
        == 0
    )
    assert json.loads(out.read_text())["set"] == "calibration"
    compared = tmp_path / "rq1.json"
    assert cli.main(["compare", "--crop", *cal, "--full", *cal, "--out", str(compared)]) == 0
    assert json.loads(compared.read_text())["p_value"] == 1.0  # identical inputs
