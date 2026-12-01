"""The pipeline command's PyTorch steps end to end on tiny generated images (ADR-004 item 3).
Skipped where PyTorch is not installed; the ml-torch CI job runs it."""

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

pytest.importorskip("torch")

from xray.analysis.scores import load_scores
from xray.train import cli

SPLIT_HEADER = "split\tlabel\tsha256\tpath"


def _images(root: Path, count: int) -> list[str]:
    rng = np.random.default_rng(3)
    paths = []
    for i in range(count):
        path = f"tb/img{i:02d}.png"
        (root / "tb").mkdir(parents=True, exist_ok=True)
        Image.fromarray((rng.random((96, 80)) * 255).astype(np.uint8)).save(root / path)
        paths.append(path)
    return paths


def test_classifier_training_and_prediction_steps(tmp_path: Path) -> None:
    root = tmp_path / "imgs"
    paths = _images(root, 8)
    lines = [SPLIT_HEADER]
    records = []
    for i, path in enumerate(paths):
        split = "train" if i < 4 else "selection"
        lines.append(f"{split}\t{i % 2}\t{'0' * 64}\t{path}")
        zones = {"RU": i % 2, "RM": 0, "RL": 0, "LU": 0, "LM": 0, "LL": 0}
        category = "tb_active" if i % 2 else "healthy"
        records.append(
            {
                "path": path,
                "category": category,
                "mask_ok": True,
                "crop": [5, 5, 90, 75],
                "zones": zones,
            }
        )
    records.append({"path": "tb/rejected.png", "mask_ok": False, "mask_reason": "lungs_too_small"})
    (tmp_path / "splits.tsv").write_text("\n".join(lines) + "\n")
    (tmp_path / "records.json").write_text(json.dumps({"records": records}))
    common = [
        "--split-file",
        str(tmp_path / "splits.tsv"),
        "--records",
        str(tmp_path / "records.json"),
    ]
    common += [
        "--root",
        str(root),
        "--backbone",
        "mobilenet_v3_large",
        "--mode",
        "crop",
        "--size",
        "64",
    ]

    with pytest.raises(SystemExit, match="not a protocol seed"):
        cli.main(["cls-train", *common, "--seed", "7", "--out", str(tmp_path / "x")])
    trained = cli.main(
        [
            "cls-train",
            *common,
            "--seed",
            "13",
            "--out",
            str(tmp_path / "run"),
            "--epochs",
            "1",
            "--workers",
            "0",
            "--no-pretrained",
        ]
    )
    assert trained == 0
    run = json.loads((tmp_path / "run" / "run.json").read_text())
    assert (run["protocol"], run["backbone"], run["mode"], run["seed"]) == (
        "paper1-protocol-v1.4",
        "mobilenet_v3_large",
        "crop",
        13,
    )
    assert {"torch", "cuda"} <= set(run["environment"])

    out = tmp_path / "selection.npz"
    predicted = cli.main(
        [
            "cls-predict",
            *common,
            "--model",
            str(tmp_path / "run" / "model.pt"),
            "--split",
            "selection",
            "--border",
            "0.05",
            "--out",
            str(out),
        ]
    )
    assert predicted == 0
    scores = load_scores(out)  # the analysis code reads what the pipeline writes
    assert scores.image_ids.tolist() == paths[4:]
    assert scores.categories.tolist() == ["healthy", "tb_active", "healthy", "tb_active"]
    assert (scores.seeds, scores.backbone, scores.mode, scores.border) == (
        (13,),
        "mobilenet_v3_large",
        "crop",
        0.05,
    )
    assert scores.zone_logits.shape == (4, 6) and scores.zone_labels.shape == (4, 6)
    wrong = [*common[:-3], "full", *common[-2:]]  # the same model named as a full-image run
    with pytest.raises(SystemExit, match="another backbone or input"):
        cli.main(
            [
                "cls-predict",
                *wrong,
                "--model",
                str(tmp_path / "run" / "model.pt"),
                "--split",
                "selection",
                "--out",
                str(out),
            ]
        )


def test_a_paper1b_arm_trains_on_sources_and_records_how_to_feed_the_model(
    tmp_path: Path,
) -> None:
    root = tmp_path / "imgs"
    paths = _images(root, 8)
    lines = [SPLIT_HEADER]
    records = []
    for i, path in enumerate(paths):
        split = "train" if i < 4 else "selection"
        lines.append(f"{split}\t{i % 2}\t{'0' * 64}\t{path}")
        records.append(
            {
                "path": path,
                "category": "tb_active" if i % 2 else "healthy",
                "mask_ok": True,
                "crop": [5, 5, 90, 75],
                "zones": {"RU": i % 2, "RM": 0, "RL": 0, "LU": 0, "LM": 0, "LL": 0},
                "source": "tbx11k" if i < 2 or i >= 4 else "montgomery",
            }
        )
    (tmp_path / "splits.tsv").write_text("\n".join(lines) + "\n")
    sources = ["tbx11k", "montgomery"]
    (tmp_path / "records.json").write_text(json.dumps({"sources": sources, "records": records}))
    common = ["--split-file", str(tmp_path / "splits.tsv")]
    common += ["--records", str(tmp_path / "records.json"), "--root", str(root)]
    common += ["--backbone", "densenet121", "--mode", "crop", "--size", "64"]
    run_dir = tmp_path / "run"
    train = ["cls-train", *common, "--seed", "13", "--out", str(run_dir), "--epochs", "1"]
    train += ["--workers", "0", "--no-pretrained", "--arm", "D"]

    with pytest.raises(SystemExit, match="not a Paper 1b seed"):
        cli.main(["cls-train", *common, "--seed", "7", "--out", str(run_dir), "--arm", "D"])
    assert cli.main(train) == 0
    run = json.loads((run_dir / "run.json").read_text())
    assert run["protocol"] == "paper1b-protocol-v1" and run["arm"] == "D"
    assert (run["sampling"], run["harmonise"], run["init"]) == ("balanced", True, "txv")
    assert run["sources"] == sources

    out = tmp_path / "selection.npz"
    predict = ["cls-predict", *common, "--model", str(run_dir / "model.pt")]
    assert cli.main([*predict, "--split", "selection", "--out", str(out)]) == 0
    assert load_scores(out).image_ids.tolist() == paths[4:]
    with pytest.raises(SystemExit, match="research-only"):
        cli.main(["onnx-export", *common, "--model", str(run_dir / "model.pt"), "--out", "x.onnx"])


def test_the_onnx_export_matches_pytorch_and_writes_a_manifest(tmp_path: Path) -> None:
    pytest.importorskip("onnxruntime")
    root = tmp_path / "imgs"
    paths = _images(root, 8)
    lines = [SPLIT_HEADER] + [
        "\t".join(("train" if i < 4 else "selection", str(i % 2), "0" * 64, p))
        for i, p in enumerate(paths)
    ]
    records = [
        {
            "path": p,
            "category": "tb_active" if i % 2 else "healthy",
            "mask_ok": True,
            "crop": [5, 5, 90, 75],
            "zones": {"RU": i % 2, "RM": 0, "RL": 0, "LU": 0, "LM": 0, "LL": 0},
        }
        for i, p in enumerate(paths)
    ]
    (tmp_path / "splits.tsv").write_text("\n".join(lines) + "\n")
    (tmp_path / "records.json").write_text(json.dumps({"records": records}))
    common = ["--split-file", str(tmp_path / "splits.tsv")]
    common += ["--records", str(tmp_path / "records.json"), "--root", str(root)]
    common += ["--backbone", "mobilenet_v3_large", "--mode", "crop", "--size", "64"]
    train = ["cls-train", *common, "--seed", "13", "--out", str(tmp_path / "run")]
    train += ["--epochs", "1"]
    assert cli.main([*train, "--workers", "0", "--no-pretrained"]) == 0
    onnx = tmp_path / "export" / "model.onnx"

    exported = cli.main(
        ["onnx-export", *common, "--model", str(tmp_path / "run" / "model.pt"), "--out", str(onnx)]
    )

    assert exported == 0 and onnx.is_file()
    manifest = json.loads((tmp_path / "export" / "model.manifest.json").read_text())
    assert manifest["parity"]["passed"] is True and manifest["parity"]["images"] == 4
    assert manifest["input"]["shape"] == ["batch", 3, 64, 64]
    assert manifest["model_version"].startswith("mobilenet_v3_large-crop-13-")
    assert len(manifest["onnx_sha256"]) == 64 and manifest["protocol"] == "paper1-protocol-v1.4"
    with pytest.raises(SystemExit, match="another backbone or input"):
        cli.main(
            [
                "onnx-export",
                *common[:-3],
                "full",
                *common[-2:],
                "--model",
                str(tmp_path / "run" / "model.pt"),
                "--out",
                str(onnx),
            ]
        )


def test_an_export_that_disagrees_with_pytorch_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("onnxruntime")
    import torch

    from xray import export_onnx
    from xray.tb.models import TbClassifier

    model = TbClassifier("mobilenet_v3_large", pretrained=False)
    images = torch.rand(2, 3, 64, 64)
    path = tmp_path / "m.onnx"
    export_onnx.export(model, images[:1], path)

    assert export_onnx.parity(model, path, images).passed
    with torch.no_grad():
        model.tb_head.bias.add_(1.0)  # the PyTorch model changes after export
    broken = export_onnx.parity(model, path, images)
    assert not broken.passed and broken.max_abs_tb_logit == pytest.approx(1.0, abs=1e-4)


def test_segmentation_training_and_mask_prediction_steps(tmp_path: Path) -> None:
    lines = ["split\timage\tmask"]
    for i in range(3):
        image = (np.random.default_rng(i).random((64, 64)) * 255).astype(np.uint8)
        mask = np.zeros((64, 64), dtype=np.uint8)
        mask[10:50, 8:28] = mask[12:52, 36:56] = 255
        Image.fromarray(image).save(tmp_path / f"i{i}.png")
        Image.fromarray(mask).save(tmp_path / f"m{i}.png")
        split = "validation" if i == 2 else "train"
        lines.append(f"{split}\t{tmp_path / f'i{i}.png'}\t{tmp_path / f'm{i}.png'}")
    (tmp_path / "pairs.tsv").write_text("\n".join(lines) + "\n")

    assert (
        cli.main(
            [
                "seg-train",
                "--pairs",
                str(tmp_path / "pairs.tsv"),
                "--out",
                str(tmp_path / "seg"),
                "--epochs",
                "1",
                "--size",
                "64",
                "--workers",
                "0",
                "--no-pretrained",
            ]
        )
        == 0
    )
    assert json.loads((tmp_path / "seg" / "run.json").read_text())["step"] == "seg-train"

    root = tmp_path / "imgs"
    paths = _images(root, 2)
    split_lines = [SPLIT_HEADER, *(f"shenzhen\t{i}\t{'0' * 64}\t{p}" for i, p in enumerate(paths))]
    (tmp_path / "splits.tsv").write_text("\n".join(split_lines) + "\n")
    assert (
        cli.main(
            [
                "seg-predict",
                "--model",
                str(tmp_path / "seg" / "unet.pt"),
                "--split-file",
                str(tmp_path / "splits.tsv"),
                "--root",
                str(root),
                "--out",
                str(tmp_path / "masks"),
            ]
        )
        == 0
    )
    written = json.loads((tmp_path / "masks" / "records.json").read_text())["records"]
    assert [r["path"] for r in written] == paths
    assert all("mask_ok" in r for r in written)
    # Without TBX11K boxes the category is the external label: TB of unstated type or healthy.
    assert [r["category"] for r in written] == ["healthy", "tb_unspecified"]


def test_held_out_dice_is_measured_against_joined_manual_masks(tmp_path: Path) -> None:
    for folder in ("cxr", "left", "right"):
        (tmp_path / folder).mkdir()
    image = (np.random.default_rng(5).random((64, 64)) * 255).astype(np.uint8)
    left = np.zeros((64, 64), dtype=np.uint8)
    right = np.zeros((64, 64), dtype=np.uint8)
    right[10:50, 8:28] = 255
    left[12:52, 36:56] = 255
    Image.fromarray(image).save(tmp_path / "cxr" / "MCUCXR_0001_0.png")
    Image.fromarray(left).save(tmp_path / "left" / "MCUCXR_0001_0.png")
    Image.fromarray(right).save(tmp_path / "right" / "MCUCXR_0001_0.png")
    import torch

    from xray.seg.unet import LungUNet

    torch.save(LungUNet(pretrained=False).state_dict(), tmp_path / "unet.pt")

    assert (
        cli.main(
            [
                "seg-eval",
                "--model",
                str(tmp_path / "unet.pt"),
                "--images",
                str(tmp_path / "cxr"),
                "--left",
                str(tmp_path / "left"),
                "--right",
                str(tmp_path / "right"),
                "--out",
                str(tmp_path / "eval"),
            ]
        )
        == 0
    )
    summary = json.loads((tmp_path / "eval" / "seg_eval.json").read_text())
    assert (summary["images"], summary["target"]) == (1, 0.95)
    assert 0.0 <= summary["mean_dice"] <= 1.0
    joined = np.asarray(Image.open(tmp_path / "eval" / "joined_masks" / "MCUCXR_0001_0.png")) > 0
    assert joined.sum() == 2 * 40 * 20


def test_the_lung_model_exports_to_onnx_for_the_research_service(tmp_path: Path) -> None:
    ort = pytest.importorskip("onnxruntime")
    import torch

    from xray.data.images import load_grayscale
    from xray.inference import SEG_OUTPUT, model_input
    from xray.seg.unet import LungUNet

    root = tmp_path / "imgs"
    paths = _images(root, 4)
    lines = [SPLIT_HEADER] + [
        "\t".join(("selection" if i % 2 else "train", "0", "0" * 64, p))
        for i, p in enumerate(paths)
    ]
    (tmp_path / "splits.tsv").write_text("\n".join(lines) + "\n")
    torch.manual_seed(0)
    torch.save(LungUNet(pretrained=False).state_dict(), tmp_path / "unet.pt")
    out = tmp_path / "export" / "segmenter.onnx"
    argv = ["seg-onnx-export", "--model", str(tmp_path / "unet.pt")]
    argv += ["--split-file", str(tmp_path / "splits.tsv"), "--root", str(root)]
    argv += ["--size", "64", "--out", str(out)]

    assert cli.main(argv) == 0

    manifest = json.loads((tmp_path / "export" / "segmenter.manifest.json").read_text())
    assert manifest["parity"]["passed"] is True and manifest["parity"]["images"] == 2
    assert manifest["outputs"] == [SEG_OUTPUT]
    assert manifest["model_version"].startswith("lungunet-resnet34-")
    # The service feeds xray.inference.model_input and reads the output by name.
    session = ort.InferenceSession(str(out), providers=["CPUExecutionProvider"])
    image = model_input(load_grayscale(root / paths[1]), 64)
    (logits,) = session.run([SEG_OUTPUT], {"image": image})
    assert np.asarray(logits).shape == (1, 64, 64)
