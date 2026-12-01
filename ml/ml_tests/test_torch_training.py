"""CPU smoke tests of the PyTorch code (ADR-004 item 3): shapes, losses, datasets and complete
tiny training runs. Skipped where PyTorch is not installed; the ml-torch CI job installs it.
The tiny generated images only exercise code paths; they are not data for any result."""

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

torch = pytest.importorskip("torch")

from xray.data.labels import Category  # noqa: E402 - after importorskip
from xray.seg.unet import LungUNet, dice_bce_loss, dice_score  # noqa: E402 - after importorskip
from xray.tb.models import TbClassifier  # noqa: E402 - after importorskip
from xray.train import loops  # noqa: E402 - after importorskip
from xray.train.datasets import (  # noqa: E402 - after importorskip
    ClassificationDataset,
    SegmentationDataset,
    normalise,
    to_model_input,
)
from xray.train.protocol import BACKBONES, Backbone  # noqa: E402 - after importorskip
from xray.train.records import Record  # noqa: E402 - after importorskip
from xray.zones.geometry import Box  # noqa: E402 - after importorskip

SIZE = 64
CPU = torch.device("cpu")


@pytest.mark.parametrize("backbone", BACKBONES)
def test_each_backbone_gives_a_tb_logit_six_zone_logits_and_an_embedding(
    backbone: Backbone,
) -> None:
    model = TbClassifier(backbone, pretrained=False).eval()
    with torch.no_grad():
        out = model(torch.zeros(2, 3, SIZE, SIZE))

    assert out.tb_logit.shape == (2,)
    assert out.zone_logits.shape == (2, 6)
    assert out.embedding.ndim == 2 and out.embedding.shape[0] == 2


def test_the_unet_returns_one_logit_per_pixel_and_dice_scores_correctly() -> None:
    model = LungUNet(pretrained=False).eval()
    with torch.no_grad():
        logits = model(torch.zeros(2, 3, SIZE, SIZE))

    assert logits.shape == (2, SIZE, SIZE)
    target = torch.zeros(1, 8, 8)
    target[0, 2:6, 2:6] = 1
    perfect = target * 20 - 10  # strongly confident and correct
    assert dice_score(perfect, target).item() == pytest.approx(1.0)
    assert dice_score(-perfect, target).item() == pytest.approx(0.0)
    assert dice_bce_loss(perfect, target) < dice_bce_loss(-perfect, target)


def test_early_stopping_keeps_the_best_and_stops_after_patience() -> None:
    stopper = loops.EarlyStopping(patience=2)

    assert stopper.update(0, 0.6) == (True, False)
    assert stopper.update(1, 0.7) == (True, False)
    assert stopper.update(2, 0.65) == (False, False)
    assert stopper.update(3, 0.7) == (False, True)  # equal is not an improvement
    assert (stopper.best, stopper.best_epoch) == (0.7, 1)


def _write_images(tmp_path: Path, count: int) -> list[Record]:
    rng = np.random.default_rng(0)
    records = []
    for i in range(count):
        pixels = (rng.random((80, 60)) * 255).astype(np.uint8)
        path = tmp_path / f"img{i}.png"
        Image.fromarray(pixels).save(path)
        zones = (i % 2, 0, 0, 0, 0, 0)
        category = Category.TB_ACTIVE if i % 2 else Category.HEALTHY
        records.append(Record(f"img{i}", path, i % 2, zones, category, Box(10, 5, 70, 55)))
    return records


def test_datasets_produce_normalised_three_channel_inputs(tmp_path: Path) -> None:
    records = _write_images(tmp_path, 2)
    full = ClassificationDataset(records, "full", augment=False, size=SIZE)
    crop = ClassificationDataset(records, "crop", augment=True, photo_augment=True, size=SIZE)

    sample = full[1]
    assert sample.image.shape == (3, SIZE, SIZE)
    assert (sample.label.item(), sample.zones.tolist(), sample.position) == (
        1.0,
        [1, 0, 0, 0, 0, 0],
        1,
    )
    assert crop[0].image.shape == (3, SIZE, SIZE)
    no_box = [Record("x", records[0].path, 0, (0,) * 6, Category.HEALTHY)]
    blanked = ClassificationDataset(records, "full", augment=False, size=SIZE, border=0.25)
    assert blanked[0].image.shape == (3, SIZE, SIZE)
    assert not torch.equal(blanked[0].image, full[0].image)
    with pytest.raises(ValueError, match="crop box"):
        ClassificationDataset(no_box, "crop", augment=False)


def test_a_tiny_classifier_run_completes_and_keeps_its_best_epoch(tmp_path: Path) -> None:
    records = _write_images(tmp_path, 6)
    data = ClassificationDataset(records, "full", augment=False, size=SIZE)
    model = TbClassifier("mobilenet_v3_large", pretrained=False)

    result = loops.train_classifier(model, data, data, CPU, seed=13, max_epochs=2, workers=0)

    assert 0 <= result.best_epoch < 2
    assert len(result.history) == 2
    assert 0.0 <= result.best_score <= 1.0
    predictions = loops.predict(model, data, CPU, workers=0)
    assert predictions.tb_logits.shape == (6,)
    assert predictions.zone_logits.shape == (6, 6)
    assert sorted(predictions.indices.tolist()) == list(range(6))


def test_a_tiny_segmentation_run_completes(tmp_path: Path) -> None:
    pairs = []
    for i in range(3):
        image = (np.random.default_rng(i).random((64, 64)) * 255).astype(np.uint8)
        mask = np.zeros((64, 64), dtype=np.uint8)
        mask[10:50, 8:28] = mask[12:52, 36:56] = 255
        Image.fromarray(image).save(tmp_path / f"i{i}.png")
        Image.fromarray(mask).save(tmp_path / f"m{i}.png")
        pairs.append((tmp_path / f"i{i}.png", tmp_path / f"m{i}.png"))
    data = SegmentationDataset(pairs, size=SIZE)

    result = loops.train_segmentation(
        LungUNet(pretrained=False), data, data, CPU, seed=13, max_epochs=1, workers=0
    )

    assert result.best_epoch == 0
    assert 0.0 <= result.best_score <= 1.0


def test_seeding_makes_runs_repeatable_and_the_environment_is_recorded() -> None:
    loops.set_seed(42)
    first = torch.rand(3)
    loops.set_seed(42)

    assert torch.equal(first, torch.rand(3))
    assert {"python", "torch", "torchvision", "numpy", "cuda", "device"} <= set(loops.environment())


def test_memory_efficient_densenet_computes_exactly_what_the_plain_one_does() -> None:
    from torchvision import models

    torch.manual_seed(0)
    efficient = TbClassifier("densenet121", pretrained=False).train()
    plain_features = models.densenet121(weights=None, memory_efficient=False).features
    plain_features.load_state_dict(efficient.features.state_dict())
    plain = TbClassifier("densenet121", pretrained=False).train()
    plain.features = plain_features
    plain.load_state_dict(efficient.state_dict())
    images = torch.rand(2, 3, SIZE, SIZE)

    outputs = [model(images) for model in (efficient, plain)]
    for out in outputs:
        (out.tb_logit.sum() + out.zone_logits.sum()).backward()

    assert torch.allclose(outputs[0].tb_logit, outputs[1].tb_logit, atol=1e-6)
    assert torch.allclose(outputs[0].zone_logits, outputs[1].zone_logits, atol=1e-6)
    for a, b in zip(efficient.parameters(), plain.parameters(), strict=True):
        assert a.grad is not None and b.grad is not None
        assert torch.allclose(a.grad, b.grad, atol=1e-5)
    assert any(getattr(m, "memory_efficient", False) for m in efficient.modules())


def test_the_cli_turns_on_the_expandable_cuda_allocator(monkeypatch: pytest.MonkeyPatch) -> None:
    from xray.train import cli

    monkeypatch.delenv("PYTORCH_CUDA_ALLOC_CONF", raising=False)
    with pytest.raises(SystemExit):
        cli.main(["--help"])

    import os

    assert os.environ["PYTORCH_CUDA_ALLOC_CONF"] == "expandable_segments:True"


def test_the_service_prepares_images_exactly_like_training() -> None:
    """xray.inference.model_input (NumPy, research service) equals the training tensor."""
    from xray.inference import model_input

    rng = np.random.default_rng(3)
    pixels = rng.random((70, 45)).astype(np.float32)
    trained = normalise(to_model_input(pixels, 32)).numpy()[None]
    np.testing.assert_allclose(model_input(pixels, 32), trained, rtol=0, atol=1e-6)


def test_the_txv_start_takes_one_channel_and_keeps_the_heads() -> None:
    model = TbClassifier("densenet121", pretrained=False, init="txv").eval()
    with torch.no_grad():
        out = model(torch.zeros(2, 1, SIZE, SIZE))

    assert out.tb_logit.shape == (2,) and out.zone_logits.shape == (2, 6)
    assert out.embedding.shape == (2, 1024)
    with pytest.raises(ValueError, match="DenseNet-121 only"):
        TbClassifier("mobilenet_v3_large", pretrained=False, init="txv")


def test_paper1b_dataset_options(tmp_path: Path) -> None:
    records = _write_images(tmp_path, 2)
    plain = ClassificationDataset(records, "crop", augment=False, size=SIZE)
    harmonised = ClassificationDataset(records, "crop", augment=False, size=SIZE, harmonise=True)
    txv = ClassificationDataset(
        records, "crop", augment=True, size=SIZE, harmonise=True, scanner_augment=True, init="txv"
    )

    assert not torch.equal(plain[0].image, harmonised[0].image)
    image = txv[0].image
    assert image.shape == (1, SIZE, SIZE)
    assert image.min() >= -1024.0 and image.max() <= 1024.0
    assert normalise(torch.ones(1, 4, 4), "txv").max().item() == 1024.0


def test_balanced_sampling_draws_with_replacement_and_trains(tmp_path: Path) -> None:
    records = _write_images(tmp_path, 6)
    data = ClassificationDataset(records, "full", augment=False, size=SIZE)
    model = TbClassifier("mobilenet_v3_large", pretrained=False)
    weights = [0.5, 0.5, 0.0, 0.0, 0.0, 0.0]  # only the first two images can be drawn

    drawn = [int(i) for batch in loops._loader(data, True, 13, 0, weights) for i in batch[3]]
    result = loops.train_classifier(
        model, data, data, CPU, seed=13, max_epochs=1, workers=0, sample_weights=weights
    )

    assert len(drawn) == 6 and set(drawn) <= {0, 1}
    assert len(result.history) == 1


def test_unknown_zone_labels_are_left_out_of_the_zone_loss() -> None:
    tb, label = torch.zeros(2), torch.zeros(2)
    zone_logits = torch.zeros(2, 6)
    known = torch.zeros(2, 6)
    mixed = torch.stack([torch.zeros(6), torch.full((6,), -1.0)])

    full = loops.classifier_loss(tb, zone_logits, label, known)
    part = loops.classifier_loss(tb, zone_logits, label, mixed)

    assert part.item() == pytest.approx(full.item())  # the mean over known entries only
    wrong = loops.classifier_loss(tb, zone_logits + 5, label, mixed)
    assert wrong.item() > part.item()
