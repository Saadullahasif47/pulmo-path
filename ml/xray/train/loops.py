"""Training and prediction loops (protocol v1 Section 4 items 2-4; Section 8).

- Classifier: AdamW (1e-4, weight decay 1e-4), cosine schedule over at most 30 epochs, batch 32,
  early stopping on selection AUROC with patience 5. Loss: TB binary cross-entropy plus zone
  binary cross-entropy. The selection AUROC uses ``xray.metrics.auroc``, the same tested code as
  the paper's results.
- Segmentation: Dice plus binary cross-entropy; selection on mean validation Dice.
- Every run records its environment (Python, PyTorch, torchvision, NumPy and CUDA versions).
"""

import copy
import os
import platform
import random
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np
import torch
import torchvision
from numpy.typing import NDArray
from torch import Tensor, nn
from torch.nn import functional
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler

from xray.metrics.classification import auroc
from xray.seg.unet import LungUNet, dice_bce_loss, dice_score
from xray.tb.models import TbClassifier
from xray.train import protocol
from xray.train.datasets import Sample, SegmentationSample


def set_seed(seed: int) -> None:
    """Seed every generator; prefer deterministic kernels (warn where none exists)."""
    random.seed(seed)
    np.random.seed(seed)  # legacy global seed, for libraries that still read it
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True, warn_only=True)


def environment() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "torch": torch.__version__,
        "torchvision": torchvision.__version__,
        "numpy": np.__version__,
        "cuda": str(torch.version.cuda),
        "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
    }


@dataclass
class TrainResult:
    best_state: dict[str, Tensor]
    best_epoch: int
    best_score: float
    history: list[dict[str, float]] = field(default_factory=list)


class EarlyStopping:
    """Keeps the best score; says stop after ``patience`` epochs without improvement."""

    def __init__(self, patience: int = protocol.EARLY_STOP_PATIENCE) -> None:
        self.patience = patience
        self.best = -np.inf
        self.best_epoch = -1
        self._waited = 0

    def update(self, epoch: int, score: float) -> tuple[bool, bool]:
        """(improved, stop)."""
        if score > self.best:
            self.best, self.best_epoch, self._waited = score, epoch, 0
            return True, False
        self._waited += 1
        return False, self._waited >= self.patience


def classifier_loss(tb_logit: Tensor, zone_logits: Tensor, label: Tensor, zones: Tensor) -> Tensor:
    """TB loss plus zone loss; zone targets below 0 are unknown (no boxes) and left out."""
    tb_loss = functional.binary_cross_entropy_with_logits(tb_logit, label)
    known = zones >= 0
    if bool(known.all()):
        return tb_loss + functional.binary_cross_entropy_with_logits(zone_logits, zones)
    zone_loss = functional.binary_cross_entropy_with_logits(
        zone_logits, zones.clamp(min=0), weight=known.float(), reduction="sum"
    )
    return tb_loss + zone_loss / known.sum().clamp(min=1)


def _loader[S](
    dataset: Dataset[S],
    shuffle: bool,
    seed: int,
    workers: int,
    weights: Sequence[float] | None = None,
) -> DataLoader[S]:
    """Batches in a seeded order; with ``weights``, drawn with replacement (Paper 1b sampling)."""
    generator = torch.Generator()
    generator.manual_seed(seed)
    sampler = None
    if weights is not None:
        sampler = WeightedRandomSampler(
            list(weights), num_samples=len(weights), replacement=True, generator=generator
        )
    return DataLoader(
        dataset,
        batch_size=protocol.BATCH_SIZE,
        shuffle=shuffle and sampler is None,
        sampler=sampler,
        num_workers=workers,
        generator=generator,
        pin_memory=torch.cuda.is_available(),
    )


def _optimiser(
    model: nn.Module, epochs: int
) -> tuple[torch.optim.Optimizer, torch.optim.lr_scheduler.LRScheduler]:
    optimiser = torch.optim.AdamW(
        model.parameters(), lr=protocol.LEARNING_RATE, weight_decay=protocol.WEIGHT_DECAY
    )
    return optimiser, torch.optim.lr_scheduler.CosineAnnealingLR(optimiser, T_max=epochs)


@dataclass(frozen=True, slots=True)
class Predictions:
    indices: NDArray[np.int64]
    tb_logits: NDArray[np.float64]
    zone_logits: NDArray[np.float64]
    embeddings: NDArray[np.float64]
    labels: NDArray[np.int8]
    zone_labels: NDArray[np.int8]  # the weak labels, for per-zone temperature scaling


@torch.no_grad()
def predict(
    model: TbClassifier, dataset: Dataset[Sample], device: torch.device, workers: int = 2
) -> Predictions:
    model.eval()
    parts: dict[str, list[Tensor]] = {k: [] for k in ("i", "tb", "zones", "emb", "y", "zy")}
    for batch in _loader(dataset, shuffle=False, seed=0, workers=workers):
        images, labels, zone_labels, indices = batch
        outputs = model(images.to(device))
        parts["i"].append(indices)
        parts["tb"].append(outputs.tb_logit.cpu())
        parts["zones"].append(outputs.zone_logits.cpu())
        parts["emb"].append(outputs.embedding.cpu())
        parts["y"].append(labels)
        parts["zy"].append(zone_labels)

    def stack(key: str) -> NDArray[np.float64]:
        return torch.cat(parts[key]).double().numpy()

    return Predictions(
        torch.cat(parts["i"]).numpy().astype(np.int64),
        stack("tb"),
        stack("zones"),
        stack("emb"),
        torch.cat(parts["y"]).numpy().astype(np.int8),
        torch.cat(parts["zy"]).numpy().astype(np.int8),
    )


def train_classifier(
    model: TbClassifier,
    train: Dataset[Sample],
    selection: Dataset[Sample],
    device: torch.device,
    seed: int,
    max_epochs: int = protocol.MAX_EPOCHS,
    workers: int = 2,
    log: Callable[[Mapping[str, float]], None] | None = None,
    sample_weights: Sequence[float] | None = None,
) -> TrainResult:
    set_seed(seed)
    model.to(device)
    optimiser, schedule = _optimiser(model, max_epochs)
    stopper = EarlyStopping()
    result = TrainResult(copy.deepcopy(model.state_dict()), -1, -np.inf)
    for epoch in range(max_epochs):
        model.train()
        total, batches = 0.0, 0
        epoch_batches = _loader(
            train, shuffle=True, seed=seed + epoch, workers=workers, weights=sample_weights
        )
        for batch in epoch_batches:
            images, labels, zones, _ = batch
            outputs = model(images.to(device))
            loss = classifier_loss(
                outputs.tb_logit, outputs.zone_logits, labels.to(device), zones.to(device)
            )
            optimiser.zero_grad(set_to_none=True)
            torch.autograd.backward(loss)
            optimiser.step()
            total, batches = total + loss.item(), batches + 1
        schedule.step()
        scored = predict(model, selection, device, workers)
        score = auroc(scored.labels, scored.tb_logits)
        entry = {
            "epoch": float(epoch),
            "train_loss": total / max(batches, 1),
            "selection_auroc": score,
        }
        result.history.append(entry)
        if log is not None:
            log(entry)
        improved, stop = stopper.update(epoch, score)
        if improved:
            result.best_state = copy.deepcopy(model.state_dict())
            result.best_epoch, result.best_score = epoch, score
        if stop:
            break
    return result


@torch.no_grad()
def predict_masks(
    model: LungUNet, dataset: Dataset[SegmentationSample], device: torch.device, workers: int = 2
) -> tuple[NDArray[np.int64], NDArray[np.bool_], NDArray[np.float64]]:
    """(indices, predicted masks at the letterboxed size, Dice against the given masks)."""
    model.eval()
    indices, masks, dice = [], [], []
    for batch in _loader(dataset, shuffle=False, seed=0, workers=workers):
        images, targets, batch_indices = batch
        logits = model(images.to(device)).cpu()
        indices.append(batch_indices)
        masks.append(torch.sigmoid(logits) >= 0.5)
        dice.append(dice_score(logits, targets))
    return (
        torch.cat(indices).numpy().astype(np.int64),
        torch.cat(masks).numpy(),
        torch.cat(dice).double().numpy(),
    )


def train_segmentation(
    model: LungUNet,
    train: Dataset[SegmentationSample],
    validation: Dataset[SegmentationSample],
    device: torch.device,
    seed: int,
    max_epochs: int = protocol.MAX_EPOCHS,
    workers: int = 2,
    log: Callable[[Mapping[str, float]], None] | None = None,
) -> TrainResult:
    set_seed(seed)
    model.to(device)
    optimiser, schedule = _optimiser(model, max_epochs)
    stopper = EarlyStopping()
    result = TrainResult(copy.deepcopy(model.state_dict()), -1, -np.inf)
    for epoch in range(max_epochs):
        model.train()
        total, batches = 0.0, 0
        for batch in _loader(train, shuffle=True, seed=seed + epoch, workers=workers):
            images, masks, _ = batch
            loss = dice_bce_loss(model(images.to(device)), masks.to(device))
            optimiser.zero_grad(set_to_none=True)
            torch.autograd.backward(loss)
            optimiser.step()
            total, batches = total + loss.item(), batches + 1
        schedule.step()
        score = float(predict_masks(model, validation, device, workers)[2].mean())
        entry = {
            "epoch": float(epoch),
            "train_loss": total / max(batches, 1),
            "validation_dice": score,
        }
        result.history.append(entry)
        if log is not None:
            log(entry)
        improved, stop = stopper.update(epoch, score)
        if improved:
            result.best_state = copy.deepcopy(model.state_dict())
            result.best_epoch, result.best_score = epoch, score
        if stop:
            break
    return result
