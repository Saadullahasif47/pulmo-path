"""Seed averaging, freezing, evaluation, RQ1, the power check and the Pakistani-set checks
(protocol Sections 4-6; Amendments 1, 3 and 4; DEC-11, DEC-12, DEC-22). Generated score files
only exercise the code."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from xray.analysis import cli, power, rq1, shortcut
from xray.analysis.evaluate import evaluate, recalibration_halves, site_recalibrated
from xray.analysis.freeze import FrozenPoint, freeze, sha256_text
from xray.analysis.scores import Scores, average_seeds, load_scores, subset
from xray.metrics.classification import auroc
from xray.train.protocol import PRIMARY_SEEDS
from xray.uncertainty.calibration import sigmoid

# Internal sets: TBX11K categories in a fixed cycle (1 in 6 images is sick-but-not-TB).
CYCLE = ("tb_active", "healthy", "sick_non_tb", "tb_active", "healthy", "tb_inactive")


def _write_scores(
    path: Path,
    seed: int,
    n: int = 300,
    signal: float = 2.0,
    categories: tuple[str, ...] = CYCLE,
    mode: str = "crop",
    offset: int = 0,
) -> Path:
    rng = np.random.default_rng(seed + offset)
    cats = np.array([categories[i % len(categories)] for i in range(n)])
    labels = np.isin(cats, ("tb_active", "tb_inactive", "tb_unspecified")).astype(np.int8)
    tb = rng.normal(labels * signal, 1.0)
    zone_labels = np.zeros((n, 6), dtype=np.int8)
    zone_labels[:, 0] = cats == "tb_active"  # RU involved in every active-TB image
    zone_logits = rng.normal(zone_labels * 2.0 - 1.0, 1.0)
    ids = np.array([f"img{i:04d}.png" for i in range(n)])[::-1]  # unsorted on purpose
    np.savez_compressed(
        path,
        image_ids=ids,
        labels=labels[::-1],
        categories=cats[::-1],
        tb_logits=tb[::-1],
        zone_logits=zone_logits[::-1],
        zone_labels=zone_labels[::-1],
        embeddings=np.zeros((n, 4)),
        seed=np.int64(seed),
        backbone=np.str_("densenet121"),
        mode=np.str_(mode),
        border=np.float64(0.0),
    )
    return path


def _seeds(
    tmp_path: Path,
    name: str,
    signal: float = 2.0,
    categories: tuple[str, ...] = CYCLE,
    mode: str = "crop",
    n: int = 300,
    offset: int = 0,
) -> list[Path]:
    return [
        _write_scores(tmp_path / f"{name}-{s}.npz", s, n, signal, categories, mode, offset)
        for s in PRIMARY_SEEDS
    ]


def _at(value: object, *keys: str) -> object:
    """``value[k1][k2]...`` through the JSON-like results, checking each level is a dict."""
    for key in keys:
        assert isinstance(value, dict), key
        value = value[key]
    return value


def _number(value: object) -> float:
    assert isinstance(value, float | int)
    return float(value)


EXTERNAL = ("tb_unspecified", "healthy")


def test_scores_load_sorted_and_seeds_average_in_probability_space(tmp_path: Path) -> None:
    runs = [load_scores(p) for p in _seeds(tmp_path, "cal")]
    averaged = average_seeds(runs)

    assert averaged.image_ids.tolist() == sorted(averaged.image_ids.tolist())
    expected = np.mean([sigmoid(r.tb_logits) for r in runs], axis=0)
    assert np.allclose(sigmoid(averaged.tb_logits), expected)
    assert averaged.seeds == tuple(sorted(PRIMARY_SEEDS)) and averaged.digest != runs[0].digest
    assert subset(averaged, ["img0003.png", "img0001.png"]).image_ids.tolist() == [
        "img0001.png",
        "img0003.png",
    ]
    active, y = averaged.view("active_tb")
    assert active.image_ids.size == 250 and int(y.sum()) == 100  # inactive TB left out


def test_mismatched_seed_runs_are_never_mixed(tmp_path: Path) -> None:
    run = load_scores(_write_scores(tmp_path / "a.npz", 1))
    other = load_scores(_write_scores(tmp_path / "b.npz", 2))
    fewer = subset(other, other.image_ids[:-1].tolist())
    relabelled = replace(
        other, categories=np.roll(other.categories, 1), labels=np.roll(other.labels, 1)
    )
    full = replace(other, mode="full")

    for mismatched in (fewer, relabelled, full, run):
        with pytest.raises(ValueError):
            average_seeds([run, mismatched])
    with pytest.raises(ValueError):
        average_seeds([])
    with pytest.raises(ValueError, match="duplicate"):
        replace(run, image_ids=np.array(["a"] * run.image_ids.size))
    with pytest.raises(ValueError, match="categories"):
        replace(run, labels=1 - run.labels)


def test_freezing_fits_on_calibration_only_with_the_active_tb_definition(tmp_path: Path) -> None:
    calibration = average_seeds([load_scores(p) for p in _seeds(tmp_path, "cal")])
    frozen = freeze(calibration)

    assert frozen.protocol == "paper1-protocol-v1.4"
    assert (frozen.calibration_images, frozen.definition, frozen.definition_images) == (
        300,
        "active_tb",
        250,
    )
    assert frozen.seeds == tuple(sorted(PRIMARY_SEEDS)) and frozen.temperature > 0
    assert frozen.band_lower <= frozen.threshold <= frozen.band_upper
    assert frozen.zone_temperatures[1:] == (1.0,) * 5  # zones with one class are not scaled
    assert FrozenPoint.from_json(frozen.to_json()) == frozen
    assert len(sha256_text(frozen.to_json())) == 64
    three = average_seeds([load_scores(p) for p in _seeds(tmp_path, "cal")[:3]])
    with pytest.raises(ValueError, match="protocol seeds"):
        freeze(three)
    with pytest.raises(ValueError, match="unmodified"):
        freeze(replace(calibration, border=0.05))


def test_evaluation_uses_the_frozen_point_and_reports_every_view(tmp_path: Path) -> None:
    calibration = average_seeds([load_scores(p) for p in _seeds(tmp_path, "cal")])
    frozen = freeze(calibration)
    test = average_seeds([load_scores(p) for p in _seeds(tmp_path, "t", offset=100)])

    result = evaluate(frozen, test, "internal_test")

    assert result["set"] == "internal_test"
    views = _at(result, "views")
    assert isinstance(views, dict) and set(views) == {"any_tb", "active_tb", "healthy_negatives"}
    assert _at(views, "any_tb", "images") == 300
    assert _at(views, "healthy_negatives", "images") == 250  # 50 sick-but-not-TB left out
    lower, estimate, upper = (
        _number(_at(views, "any_tb", "auroc", k)) for k in ("lower", "estimate", "upper")
    )
    assert lower < estimate < upper
    for key in ("selective_fnr", "referral_rate", "sensitivity_referral_positive"):
        assert isinstance(_at(views, "any_tb", "abstention", key), float)
    assert "not WHO approval" in str(result["tpp_comparison"])
    assert _number(_at(result, "zones", "RU", "auroc")) > 0.5
    assert _at(result, "zones", "RM", "auroc") is None
    # Evaluating never changes the frozen point.
    assert freeze(calibration) == frozen
    with pytest.raises(ValueError, match="another backbone"):
        evaluate(frozen, replace(test, mode="full"), "x")


def test_external_sets_report_any_tb_and_the_secondary_site_recalibration(tmp_path: Path) -> None:
    frozen = freeze(average_seeds([load_scores(p) for p in _seeds(tmp_path, "cal")]))
    external = average_seeds([load_scores(p) for p in _seeds(tmp_path, "ext", categories=EXTERNAL)])

    result = evaluate(frozen, external, "shenzhen")
    recalibrated = site_recalibrated(external, "shenzhen")

    views = _at(result, "views")
    assert isinstance(views, dict) and set(views) == {"any_tb"}
    halves = recalibration_halves(external.labels)
    assert int(halves.sum()) == 150 and int(external.labels[halves].sum()) == 75
    assert recalibrated["fitted_on"] == 150
    assert _at(recalibrated, "any_tb", "images") == 150


def _pair(
    tmp_path: Path,
    name: str,
    crop: float,
    full: float,
    categories: tuple[str, ...] = CYCLE,
    n: int = 300,
) -> rq1.PairedArms:
    crops = _seeds(tmp_path, f"{name}-c", crop, categories, "crop", n)
    fulls = _seeds(tmp_path, f"{name}-f", full, categories, "full", n, offset=50)
    return rq1.paired_arms([load_scores(p) for p in crops], [load_scores(p) for p in fulls])


def test_rq1_combines_per_site_paired_differences_over_seeds(tmp_path: Path) -> None:
    sites = {
        "shenzhen": _pair(tmp_path, "sz", 2.5, 0.8, EXTERNAL),
        "montgomery": _pair(tmp_path, "mc", 2.0, 1.5, EXTERNAL, n=120),
    }
    internal = _pair(tmp_path, "int", 2.6, 2.6)

    result = rq1.rq1(sites, internal, resamples=200)

    shenzhen = sites["shenzhen"]
    pairs = zip(shenzhen.crop, shenzhen.full, strict=True)
    by_hand = np.mean([auroc(shenzhen.labels, c) - auroc(shenzhen.labels, f) for c, f in pairs])
    assert _at(result, "sites", "shenzhen", "difference", "estimate") == pytest.approx(by_hand)
    delong = _at(result, "sites", "shenzhen", "per_seed_delong")
    assert isinstance(delong, list) and len(delong) == 5
    assert _number(_at(result, "combined", "lower")) > 0
    assert _number(_at(result, "combined", "p_value")) < 0.05
    weights = [_number(_at(result, "sites", s, "weight")) for s in ("shenzhen", "montgomery")]
    assert sum(weights) == pytest.approx(1.0)
    assert weights[0] > weights[1]  # more images, less variance
    did = _number(_at(result, "difference_in_differences", "combined", "estimate"))
    assert did > 0  # cropping shrinks the drop


def test_rq1_refuses_unpaired_or_mixed_runs(tmp_path: Path) -> None:
    crops = [load_scores(p) for p in _seeds(tmp_path, "c")]
    fulls = [load_scores(p) for p in _seeds(tmp_path, "f", mode="full", offset=7)]

    with pytest.raises(ValueError, match="lung-crop"):
        rq1.paired_arms(fulls, crops)
    with pytest.raises(ValueError, match="same seeds"):
        rq1.paired_arms(crops, fulls[:4])
    with pytest.raises(ValueError, match="external site"):
        rq1.rq1({})


def test_the_power_simulation_detects_a_large_difference_and_not_a_null_one() -> None:
    big = power.power(power.Scenario(0.85, 0.08, 0.8), studies=4, resamples=100)
    none = power.power(power.Scenario(0.85, 0.0, 0.8), studies=4, resamples=100)

    assert big == 1.0 and none <= 0.5
    table = power.power_table((0.85,), (0.08,), (0.8,), studies=2, resamples=50)
    expected = {"full_auroc": 0.85, "difference": 0.08, "crop_full_correlation": 0.8, "power": 1.0}
    assert table["rows"] == [expected]


def test_the_shortcut_probe_finds_a_border_shortcut_and_not_noise() -> None:
    rng = np.random.default_rng(4)
    features, labels = [], []
    for i in range(80):
        pixels = rng.random((64, 48)).astype(np.float32)
        if i % 2:
            pixels[:4] = 1.0  # TB images carry a white top band: a non-clinical cue
        features.append(shortcut.image_features(pixels))
        labels.append(i % 2)

    report = shortcut.shortcut_report(features, labels)

    assert report.probe_auroc["border"] > 0.95 and report.probe_auroc["size"] == 0.5
    assert set(report.distributions["border_bright"]) == {"normal", "tb"}
    with pytest.raises(ValueError):
        shortcut.image_features(np.zeros((4, 4), dtype=np.float32))
    with pytest.raises(ValueError, match="per fold"):
        shortcut.probe_auroc(np.zeros((6, 1)), np.array([0, 0, 0, 0, 1, 1], dtype=np.int8))


def test_the_analysis_command_runs_every_step(tmp_path: Path) -> None:
    cal = [str(p) for p in _seeds(tmp_path, "cal")]
    frozen = tmp_path / "frozen" / "densenet121-crop.json"
    assert cli.main(["freeze", "--calibration", *cal, "--out", str(frozen)]) == 0
    out = tmp_path / "eval.json"
    args = ["evaluate", "--frozen", str(frozen), "--scores", *cal, "--set-name", "calibration"]
    assert cli.main([*args, "--recalibrate", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["site_recalibrated"]["fitted_on"] == 150

    full = [str(p) for p in _seeds(tmp_path, "full", signal=1.0, mode="full", offset=3)]
    config = tmp_path / "rq1.json"
    config.write_text(json.dumps({"sites": {"a": {"crop": cal, "full": full}}}))
    assert cli.main(["rq1", "--config", str(config), "--out", str(tmp_path / "rq1.out")]) == 0
    assert json.loads((tmp_path / "rq1.out").read_text())["combined"]["estimate"] > 0

    pw = tmp_path / "power.json"
    assert cli.main(["power", "--studies", "1", "--resamples", "20", "--out", str(pw)]) == 0
    assert len(json.loads(pw.read_text())["rows"]) == 12

    root = tmp_path / "pak"
    lines = ["split\tlabel\tsha256\tpath"]
    for i in range(10):
        (root / "c").mkdir(parents=True, exist_ok=True)
        pixels = np.full((40, 40), 60 + 120 * (i % 2), dtype=np.uint8)
        Image.fromarray(pixels).save(root / "c" / f"{i}.png")
        lines.append(f"pakistan\t{i % 2}\t{'0' * 64}\tc/{i}.png")
    (tmp_path / "pak.tsv").write_text("\n".join(lines) + "\n")
    report = tmp_path / "shortcut.json"
    args = ["shortcut", "--split-file", str(tmp_path / "pak.tsv"), "--root", str(root)]
    assert cli.main([*args, "--out", str(report)]) == 0
    assert json.loads(report.read_text())["probe_auroc"]["intensity"] == 1.0


def test_scores_reject_misshaped_arrays() -> None:
    n = 2
    with pytest.raises(ValueError, match="one value per image"):
        Scores(
            np.array(["a", "b"]),
            np.array([0], dtype=np.int8),
            np.array(["healthy", "tb_active"]),
            np.zeros(n),
            np.zeros((n, 6)),
            np.zeros((n, 6), dtype=np.int8),
            (1,),
            "densenet121",
            "crop",
            0.0,
            "x",
        )
    with pytest.raises(ValueError, match="zone arrays"):
        Scores(
            np.array(["a", "b"]),
            np.array([0, 1], dtype=np.int8),
            np.array(["healthy", "tb_active"]),
            np.zeros(n),
            np.zeros((n, 5)),
            np.zeros((n, 6), dtype=np.int8),
            (1,),
            "densenet121",
            "crop",
            0.0,
            "x",
        )
