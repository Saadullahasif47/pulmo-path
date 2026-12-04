"""Engine X inference for one image, and the model bundle (research service, ADR-002).

Runners here are small NumPy functions standing in for ONNX Runtime sessions; no model weights.
"""

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from xray.analysis.freeze import FrozenPoint
from xray.analysis.gate_fit import save_ood_models
from xray.contract import ZONE_INVOLVED_AT
from xray.data.images import Letterbox, crop
from xray.inference import Bundle, Runner, model_input, predict
from xray.inference import bundle as bundles
from xray.quality.gate import EmbeddingModel, GateThresholds
from xray.train.protocol import PRIMARY_SEEDS, PROTOCOL_TAG
from xray.uncertainty.calibration import logit, sigmoid
from xray.uncertainty.selective import DecisionState
from xray.zones.geometry import ZONES, lung_crop_box

SIZE = 64
DIMS = 4


def _lungs_mask() -> NDArray[np.bool_]:
    mask = np.zeros((SIZE, SIZE), dtype=bool)
    mask[10:50, 8:28] = True  # patient's right lung, on the image's left
    mask[10:50, 36:56] = True
    return mask


def _segmenter(mask: NDArray[np.bool_] | None = None) -> Runner:
    logits = np.where(_lungs_mask() if mask is None else mask, 10.0, -10.0).astype(np.float32)

    def run(image: NDArray[np.float32]) -> Mapping[str, NDArray[np.float32]]:
        assert image.shape == (1, 3, SIZE, SIZE) and image.dtype == np.float32
        return {"mask_logits": logits[None, None]}

    return run


class Classifier:
    def __init__(self, seed: int, tb: float, embedding_shift: float = 0.0) -> None:
        self.tb = tb
        rng = np.random.default_rng(seed)
        self.zones = rng.normal(size=(1, 6)).astype(np.float32)
        self.embedding = (rng.normal(size=(1, DIMS)) + embedding_shift).astype(np.float32)
        self.inputs: list[NDArray[np.float32]] = []

    def __call__(self, image: NDArray[np.float32]) -> Mapping[str, NDArray[np.float32]]:
        self.inputs.append(image)
        return {
            "tb_logit": np.array([self.tb], dtype=np.float32),
            "zone_logits": self.zones,
            "embedding": self.embedding,
        }


def _frozen(**changes: object) -> FrozenPoint:
    point = FrozenPoint(
        protocol=PROTOCOL_TAG,
        backbone="densenet121",
        mode="crop",
        seeds=tuple(PRIMARY_SEEDS),
        calibration_digest="c" * 64,
        calibration_images=533,
        definition="active_tb",
        definition_images=400,
        temperature=1.7,
        zone_temperatures=(1.0, 1.2, 0.9, 1.1, 1.3, 0.8),
        threshold=0.4,
        band_lower=0.3,
        band_upper=0.6,
        band_half_width=0.15,
        calibration_coverage=0.8,
        calibration_selective_fnr=0.05,
        calibration_fnr_upper_bound=0.1,
        calibration_selective_error=0.08,
        band_target_met=True,
    )
    return replace(point, **changes)  # type: ignore[arg-type]  # FrozenPoint fields vary by test


def _ood_models() -> dict[int, EmbeddingModel]:
    rng = np.random.default_rng(0)
    return {s: EmbeddingModel.fit(rng.normal(size=(60, DIMS))) for s in PRIMARY_SEEDS}


def _image() -> NDArray[np.float32]:
    rng = np.random.default_rng(1)
    return (rng.random((80, 64)) * 0.8).astype(np.float32)


OPEN_GATE = GateThresholds(blur_min=0.0, glare_max=1.0, ood_max=1e6)


def _bundle(
    tb: tuple[float, ...] = (0.5, 1.0, 1.5, 2.0, 2.5),
    gate: GateThresholds = OPEN_GATE,
    segmenter: Runner | None = None,
    shift: float = 0.0,
) -> tuple[Bundle, dict[int, Classifier]]:
    classifiers = {s: Classifier(s, t, shift) for s, t in zip(PRIMARY_SEEDS, tb, strict=True)}
    found = Bundle(
        model_version="densenet121-crop-5seeds-abcdef123456",
        segmenter=segmenter or _segmenter(),
        classifiers=dict(classifiers),
        ood_models=_ood_models(),
        frozen=_frozen(),
        gate=gate,
        size=SIZE,
    )
    return found, classifiers


def test_seeds_are_averaged_in_probability_space_then_calibrated() -> None:
    bundle, classifiers = _bundle()
    result = predict(bundle, _image())

    raw = float(np.mean(sigmoid(np.array([0.5, 1.0, 1.5, 2.0, 2.5]))))
    calibrated = float(sigmoid(logit(np.array([raw])) / 1.7)[0])
    assert result.quality_status == "pass" and result.quality_reasons == ()
    assert result.model_score == pytest.approx(raw)
    assert result.calibrated_score == pytest.approx(calibrated)
    assert result.decision_state is DecisionState.SCREEN_POSITIVE  # above the band's upper 0.6
    mean_zones = np.mean([sigmoid(c.zones[0]) for c in classifiers.values()], axis=0)
    assert result.zone_probabilities is not None
    for i, zone in enumerate(ZONES):
        expected = sigmoid(logit(mean_zones[i : i + 1]) / bundle.frozen.zone_temperatures[i])[0]
        assert result.zone_probabilities[zone] == pytest.approx(expected)
    involved = sum(p >= ZONE_INVOLVED_AT for p in result.zone_probabilities.values())
    assert result.involved_zone_count == involved
    assert result.uncertainty is None  # not defined by the protocol yet; never invented
    assert result.model_version == bundle.model_version


def test_classifiers_see_the_lung_crop_mapped_back_to_source_pixels() -> None:
    bundle, classifiers = _bundle()
    pixels = _image()
    predict(bundle, pixels)
    box = Letterbox.for_shape(pixels.shape, SIZE).to_source_box(lung_crop_box(_lungs_mask()))
    expected = model_input(crop(pixels, box), SIZE)
    for classifier in classifiers.values():
        assert len(classifier.inputs) == 1
        np.testing.assert_array_equal(classifier.inputs[0], expected)


def test_the_band_decides_between_negative_abstain_and_positive() -> None:
    low, _ = _bundle(tb=(-3.0,) * 5)
    middle, _ = _bundle(tb=(0.0,) * 5)
    assert predict(low, _image()).decision_state is DecisionState.SCREEN_NEGATIVE
    assert predict(middle, _image()).decision_state is DecisionState.ABSTAIN  # 0.5 in [0.3, 0.6)


def test_a_failed_lung_mask_is_rejected_before_any_classifier_runs() -> None:
    empty = np.zeros((SIZE, SIZE), dtype=bool)
    bundle, classifiers = _bundle(segmenter=_segmenter(empty))
    result = predict(bundle, _image())
    assert result.decision_state is DecisionState.REJECTED_QUALITY
    assert result.quality_reasons == ("two_lungs_not_found",)
    assert result.calibrated_score is None and result.zone_probabilities is None
    assert all(not c.inputs for c in classifiers.values())


def test_blur_glare_and_out_of_distribution_reject_with_their_reasons() -> None:
    strict = GateThresholds(blur_min=1e9, glare_max=-1.0, ood_max=1e6)
    bundle, _ = _bundle(gate=strict)
    assert predict(bundle, _image()).quality_reasons == ("blurred", "glare")
    far, _ = _bundle(gate=GateThresholds(0.0, 1.0, ood_max=5.0), shift=100.0)
    result = predict(far, _image())
    assert result.quality_reasons == ("out_of_distribution",)
    assert result.model_score is None


def test_the_bundle_refuses_mismatched_seeds_a_full_image_model_and_missing_outputs() -> None:
    bundle, _ = _bundle()
    with pytest.raises(ValueError, match="each frozen seed"):
        replace(bundle, classifiers={13: bundle.classifiers[13]})
    with pytest.raises(ValueError, match="lung-crop model"):
        replace(bundle, frozen=_frozen(mode="full"))
    broken = replace(bundle, segmenter=lambda image: {"other": image})
    with pytest.raises(ValueError, match="mask_logits"):
        predict(broken, _image())


def test_model_input_letterboxes_and_normalises_like_training() -> None:
    pixels = np.full((40, 20), 0.5, dtype=np.float32)
    image = model_input(pixels, 8)
    assert image.shape == (1, 3, 8, 8) and image.dtype == np.float32
    mean, std = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)
    for c in range(3):
        assert image[0, c, 4, 4] == pytest.approx((0.5 - mean[c]) / std[c], rel=1e-6)
        assert image[0, c, 4, 0] == pytest.approx((0.0 - mean[c]) / std[c], rel=1e-6)  # padding


# --- the bundle ---------------------------------------------------------------------------------


def _files(tmp_path: Path) -> dict[str, Path]:
    src = tmp_path / "src"
    src.mkdir()
    files = {"segmenter": src / "seg.onnx"}
    files["segmenter"].write_bytes(b"segmenter weights")
    for seed in PRIMARY_SEEDS:
        files[f"c{seed}"] = src / f"cls-{seed}.onnx"
        files[f"c{seed}"].write_bytes(f"classifier {seed}".encode())
    files["frozen"] = src / "frozen.json"
    files["frozen"].write_text(_frozen().to_json(), encoding="utf-8")
    files["ood"] = src / "ood.npz"
    digest = save_ood_models(_ood_models(), files["ood"])
    files["gate"] = src / "gate.json"
    gate = {"blur_min": 0.0, "glare_max": 1.0, "ood_max": 1e6, "ood_models_sha256": digest}
    files["gate"].write_text(json.dumps(gate), encoding="utf-8")
    return files


def _pack(tmp_path: Path, files: dict[str, Path], alias: str = "research-current") -> Path:
    out = tmp_path / "bundle"
    bundles.pack(
        out,
        alias,
        files["segmenter"],
        {s: files[f"c{s}"] for s in PRIMARY_SEEDS},
        files["frozen"],
        files["gate"],
        files["ood"],
    )
    return out


def _runner(path: Path) -> Runner:
    if path.name == "segmenter.onnx":
        return _segmenter()
    return Classifier(int(path.stem.split("-")[1]), 1.0)


def test_a_packed_bundle_loads_and_predicts(tmp_path: Path) -> None:
    folder = _pack(tmp_path, _files(tmp_path))
    manifest = json.loads((folder / "bundle.json").read_text(encoding="utf-8"))
    assert manifest["model_version"].startswith("densenet121-crop-5seeds-")
    loaded = bundles.load(folder, "research-current", _runner)
    assert loaded.model_version == manifest["model_version"]
    assert sorted(loaded.classifiers) == sorted(PRIMARY_SEEDS)
    assert np.allclose(loaded.ood_models[13].mean, _ood_models()[13].mean)
    loaded = replace(loaded, size=SIZE)
    assert predict(loaded, _image()).quality_status == "pass"


def test_only_the_approved_alias_and_intact_files_load(tmp_path: Path) -> None:
    files = _files(tmp_path)
    folder = _pack(tmp_path, files)
    with pytest.raises(ValueError, match="not the approved"):
        bundles.load(folder, "research-other", _runner)
    for alias in ("latest", "research-latest", "research-current; rm"):
        with pytest.raises(ValueError, match="approved alias"):
            bundles.load(folder, alias, _runner)
    (folder / "classifier-42.onnx").write_bytes(b"swapped")
    with pytest.raises(ValueError, match="damaged"):
        bundles.load(folder, "research-current", _runner)


def test_a_gate_frozen_with_other_embedding_models_is_refused(tmp_path: Path) -> None:
    files = _files(tmp_path)
    gate = json.loads(files["gate"].read_text(encoding="utf-8"))
    gate["ood_models_sha256"] = "0" * 64
    files["gate"].write_text(json.dumps(gate), encoding="utf-8")
    folder = _pack(tmp_path, files)
    with pytest.raises(ValueError, match="other embedding models"):
        bundles.load(folder, "research-current", _runner)


def test_packing_needs_one_classifier_per_frozen_seed(tmp_path: Path) -> None:
    files = _files(tmp_path)
    with pytest.raises(ValueError, match="frozen seeds"):
        bundles.pack(
            tmp_path / "b",
            "research-current",
            files["segmenter"],
            {13: files["c13"]},
            files["frozen"],
            files["gate"],
            files["ood"],
        )


def test_the_pack_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = _files(tmp_path)
    argv = ["--segmenter", str(files["segmenter"]), "--classifier"]
    argv += [f"{s}={files[f'c{s}']}" for s in PRIMARY_SEEDS]
    argv += ["--frozen", str(files["frozen"]), "--gate", str(files["gate"])]
    argv += ["--ood-models", str(files["ood"]), "--alias", "research-current"]
    assert bundles.main([*argv, "--out", str(tmp_path / "b")]) == 0
    assert "densenet121-crop-5seeds-" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        bundles.main(["--segmenter", "s", "--classifier", "x", "--frozen", "f", "--gate", "g"])


# --- serving one upload ---------------------------------------------------------------------------


def test_score_png_decodes_a_cleaned_upload_and_returns_the_contract() -> None:
    import io

    from PIL import Image

    from xray.inference import serve

    pixels = (_image() * 255).astype(np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(pixels, mode="L").save(buffer, format="PNG")
    bundle, _ = _bundle()

    result = serve.score_png(bundle, buffer.getvalue())

    assert np.allclose(serve.decode(buffer.getvalue()), pixels / 255.0, atol=1e-6)
    assert result["model_version"] == bundle.model_version
    assert result["decision_state"] in {
        "screen-positive-research",
        "screen-negative-research",
        "abstain",
    }
    assert 0.0 <= result["calibrated_score"] <= 1.0
    assert set(result["zone_probabilities"]) == {"RU", "RM", "RL", "LU", "LM", "LL"}
    assert result["quality_reasons"] == []


def test_load_bundle_uses_the_given_runner(tmp_path: Path) -> None:
    from xray.inference import serve

    folder = _pack(tmp_path, _files(tmp_path))
    loaded = serve.load_bundle(folder, "research-current", _runner)
    assert sorted(loaded.classifiers) == sorted(PRIMARY_SEEDS)


def test_a_demo_glare_limit_changes_only_glare() -> None:
    from xray.inference import serve

    bundle, _ = _bundle(gate=GateThresholds(blur_min=0.0, glare_max=0.0001, ood_max=1e6))
    bright = _image()
    bright[:20, :] = 1.0  # a white band, like a label or border on a real film

    assert predict(bundle, bright).quality_reasons == ("glare",)
    looser = serve.with_glare_max(bundle, 0.5)
    assert looser.gate.glare_max == 0.5
    assert looser.gate.blur_min == bundle.gate.blur_min
    assert looser.gate.ood_max == bundle.gate.ood_max
    assert predict(looser, bright).quality_status == "pass"
    with pytest.raises(ValueError, match="between 0 and 1"):
        serve.with_glare_max(bundle, 1.5)
