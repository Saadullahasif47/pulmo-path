"""The quality gate's measures and its frozen thresholds (ML-4)."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from xray.analysis import cli
from xray.analysis.gate_fit import (
    Embeddings,
    freeze_gate,
    load_embeddings,
    load_ood_models,
    ood_scores,
)
from xray.quality import measures
from xray.quality.gate import EmbeddingModel, GateThresholds
from xray.train import cli as train_cli
from xray.train.protocol import PRIMARY_SEEDS, PROTOCOL_TAG

DIMS = 6


def _ids(n: int) -> list[str]:
    return [f"img/{i:03d}.png" for i in range(n)]


def _embeddings(seed: int, ids: list[str], *, shift: float = 0.0, draw: int = 0) -> Embeddings:
    rng = np.random.default_rng(seed + draw)
    values = rng.normal(size=(len(ids), DIMS)) + shift
    return Embeddings(seed, np.array(ids, dtype=np.str_), values, f"sha-{seed}")


def _save(path: Path, e: Embeddings) -> Path:
    np.savez_compressed(path, image_ids=e.image_ids, seed=np.int64(e.seed), embeddings=e.values)
    return path


def _measures_text(ids: list[str], *, failed: tuple[str, ...] = ()) -> str:
    rows = [
        measures.Measures(
            image, 0.01 + i / 1000, i / 10_000, image not in failed, "no_lung" * (image in failed)
        )
        for i, image in enumerate(ids)
    ]
    return measures.render(rows)


# --- the view the measures are taken on -------------------------------------------------------


def test_gate_view_is_the_resized_image_without_padding() -> None:
    pixels = np.full((300, 100), 0.5, dtype=np.float32)
    view = measures.gate_view(pixels, longest=60)
    assert view.shape == (60, 20)  # 300x100 scaled to a longer side of 60, no black borders
    assert view.dtype == np.float64
    assert np.allclose(view, 0.5)


def test_padding_would_have_changed_both_measures() -> None:
    from xray.data.images import Letterbox
    from xray.quality.gate import glare_fraction, laplacian_variance

    pixels = np.full((300, 100), 0.99, dtype=np.float32)
    padded = Letterbox.for_shape((300, 100), 60).apply(pixels).astype(np.float64)
    view = measures.gate_view(pixels, longest=60)
    assert laplacian_variance(view) == pytest.approx(0.0)
    assert laplacian_variance(np.clip(padded, 0, 1)) > 0.0  # the border edges look like detail
    assert glare_fraction(view) == 1.0
    assert glare_fraction(np.clip(padded, 0, 1)) < 0.5


def test_measures_round_trip_and_reject_other_files() -> None:
    rows = [
        measures.Measures("a/1.png", 0.0123456789012, 0.25, True, ""),
        measures.Measures("a/2.png", 1.5, 0.0, False, "lung_mask_too_small"),
    ]
    text = measures.render(rows)
    assert text.endswith("\n") and "\r" not in text
    back = list(measures.read(text))
    assert [(r.image, r.mask_ok, r.mask_reason) for r in back] == [
        ("a/1.png", True, ""),
        ("a/2.png", False, "lung_mask_too_small"),
    ]
    assert back[0].blur == pytest.approx(0.0123456789012, rel=1e-9)
    with pytest.raises(ValueError, match="not a quality-measures file"):
        list(measures.read("image\tblur\n"))


def test_quality_measures_step_measures_every_image_of_one_split(tmp_path: Path) -> None:
    root = tmp_path / "data"
    (root / "img").mkdir(parents=True)
    rng = np.random.default_rng(0)
    for name in ("a.png", "b.png", "c.png"):
        noise = (rng.random((80, 64)) * 255).astype(np.uint8)
        Image.fromarray(noise).save(root / "img" / name)
    split = tmp_path / "split.tsv"
    split.write_text(
        "split\tlabel\tsource\tpath\n"
        "selection\t0\tx\timg/a.png\n"
        "selection\t1\tx\timg/b.png\n"
        "train\t0\tx\timg/c.png\n",
        encoding="utf-8",
    )
    records = tmp_path / "records.json"
    records.write_text(
        json.dumps(
            {
                "records": [
                    {"path": "img/a.png", "mask_ok": True, "mask_reason": None},
                    {"path": "img/b.png", "mask_ok": False, "mask_reason": "lung_mask_too_small"},
                    {"path": "img/c.png", "mask_ok": True, "mask_reason": None},
                ]
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "quality" / "selection.tsv"
    args = train_cli.build_parser().parse_args(
        [
            "quality-measures",
            "--split-file",
            str(split),
            "--records",
            str(records),
            "--root",
            str(root),
            "--split",
            "selection",
            "--out",
            str(out),
        ]
    )
    assert args.run(args) == 0
    assert b"\r" not in out.read_bytes()
    rows = list(measures.read(out.read_text(encoding="utf-8")))
    assert [r.image for r in rows] == ["img/a.png", "img/b.png"]  # train image left out
    assert [r.mask_ok for r in rows] == [True, False]
    assert rows[1].mask_reason == "lung_mask_too_small"
    blur, glare = measures.measure(root / "img" / "a.png")
    assert rows[0].blur == pytest.approx(blur, rel=1e-9)
    assert rows[0].glare == pytest.approx(glare, rel=1e-9)


# --- the out-of-distribution score ------------------------------------------------------------


def test_ood_score_is_the_mean_of_each_seeds_own_distance() -> None:
    fit_ids, score_ids = _ids(50), _ids(10)
    fit = [_embeddings(s, fit_ids) for s in PRIMARY_SEEDS]
    score = [_embeddings(s, score_ids, shift=0.5, draw=1000) for s in PRIMARY_SEEDS]
    expected = np.mean(
        [EmbeddingModel.fit(f.values).distance(s.values) for f, s in zip(fit, score, strict=True)],
        axis=0,
    )
    assert np.allclose(ood_scores(fit, score), expected)
    assert np.allclose(ood_scores(fit[::-1], score[::-1]), expected)  # matched by seed


def test_ood_needs_one_file_per_seed_and_the_same_images() -> None:
    fit = [_embeddings(s, _ids(50)) for s in PRIMARY_SEEDS]
    score = [_embeddings(s, _ids(10)) for s in PRIMARY_SEEDS]
    with pytest.raises(ValueError, match="one file for each"):
        ood_scores(fit[:4], score)
    with pytest.raises(ValueError, match="one file for each"):
        ood_scores([*fit[:4], fit[0]], score)
    other = _embeddings(PRIMARY_SEEDS[2], _ids(11)[1:])
    with pytest.raises(ValueError, match="different images"):
        ood_scores(fit, [*score[:2], other, *score[3:]])


def test_fewer_embeddings_than_dimensions_is_refused_not_guessed() -> None:
    small = [_embeddings(s, _ids(DIMS)) for s in PRIMARY_SEEDS]  # n == d: singular covariance
    score = [_embeddings(s, _ids(10)) for s in PRIMARY_SEEDS]
    with pytest.raises(ValueError, match="more embeddings than dimensions"):
        ood_scores(small, score)


# --- freezing ---------------------------------------------------------------------------------


def test_freeze_gate_uses_mask_passing_selection_images_only(tmp_path: Path) -> None:
    ids = _ids(30)
    failed = ("img/000.png", "img/001.png")
    kept = [i for i in ids if i not in failed]
    selection = [_embeddings(s, kept, draw=7) for s in PRIMARY_SEEDS]
    fit = [_embeddings(s, _ids(60)) for s in PRIMARY_SEEDS]
    text = _measures_text(ids, failed=failed)
    models = tmp_path / "ood_models.npz"
    gate = freeze_gate(text, selection, fit, "train", models)
    rows = [r for r in measures.read(text) if r.mask_ok]
    assert gate.selection_images == 28
    assert gate.blur_min == pytest.approx(np.percentile([r.blur for r in rows], 1))
    assert gate.glare_max == pytest.approx(np.percentile([r.glare for r in rows], 99))
    assert gate.ood_max == pytest.approx(np.percentile(ood_scores(fit, selection), 99))
    assert gate.ood_fit_on == "train" and gate.protocol == PROTOCOL_TAG
    assert gate.measures_sha256 == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert gate.fit_sha256 == {str(s): f"sha-{s}" for s in PRIMARY_SEEDS}
    # the deployed gate reads the same file, and the saved models give the same distances
    thresholds = GateThresholds.from_json(gate.to_json())
    assert thresholds.ood_max == gate.ood_max
    assert gate.ood_models_sha256 == hashlib.sha256(models.read_bytes()).hexdigest()
    loaded = load_ood_models(models)
    assert sorted(loaded) == sorted(PRIMARY_SEEDS)
    again = np.mean(
        [loaded[e.seed].distance(e.values) for e in sorted(selection, key=lambda e: e.seed)], axis=0
    )
    assert np.allclose(again, ood_scores(fit, selection))


def test_freeze_gate_refuses_measures_for_other_images(tmp_path: Path) -> None:
    selection = [_embeddings(s, _ids(20)) for s in PRIMARY_SEEDS]
    fit = [_embeddings(s, _ids(60)) for s in PRIMARY_SEEDS]
    with pytest.raises(ValueError, match="cover different images"):
        freeze_gate(_measures_text(_ids(21)), selection, fit, "train", tmp_path / "m.npz")


def test_freeze_gate_step_writes_the_gate_and_its_digest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ids = _ids(25)
    measures_file = tmp_path / "selection.tsv"
    measures_file.write_text(_measures_text(ids), encoding="utf-8", newline="\n")
    sel = [
        _save(tmp_path / f"sel-{s}.npz", _embeddings(s, ids[::-1], draw=3)) for s in PRIMARY_SEEDS
    ]
    fit = [_save(tmp_path / f"fit-{s}.npz", _embeddings(s, _ids(40))) for s in PRIMARY_SEEDS]
    out = tmp_path / "gate" / "quality_gate.json"
    argv = ["freeze-gate", "--measures", str(measures_file), "--selection"]
    argv += [str(p) for p in sel] + ["--fit-on"] + [str(p) for p in fit]
    argv += ["--fit-on-name", "train", "--out", str(out)]
    argv += ["--models-out", str(tmp_path / "gate" / "ood_models.npz")]
    assert cli.main(argv) == 0
    data = out.read_bytes()
    assert b"\r" not in data
    assert hashlib.sha256(data).hexdigest() in capsys.readouterr().out
    gate = json.loads(data)
    assert gate["selection_images"] == 25 and gate["ood_fit_on"] == "train"
    assert (
        gate["selection_sha256"][str(PRIMARY_SEEDS[0])]
        == hashlib.sha256(sel[0].read_bytes()).hexdigest()
    )
    # files are sorted by image on load, so saving in reverse order changes nothing
    loaded = load_embeddings(sel[0])
    assert loaded.image_ids.tolist() == sorted(ids)
