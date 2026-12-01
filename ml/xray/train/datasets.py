"""PyTorch datasets for classification and segmentation (protocol v1 Section 4 items 1-4).

Images are letterboxed to 512 x 512, replicated to three channels and normalised with ImageNet
statistics. Lung-crop inputs are cut from the source image at full resolution using the crop box
mapped back from the letterboxed mask. For the Pakistani-set check (DEC-22) the outer border can
be blanked first. Augmentation (training only): rotation up to 10 degrees,
scale up to 10%, translation up to 5%, brightness and contrast up to 10%; never a flip. The
photo-augmentation ablation adds perspective, blur, JPEG compression and a glare spot.

Paper 1b (protocol paper1b v1 Section 5) adds three options: histogram equalisation of the lung
crop before letterboxing (``harmonise``, train and test alike), scanner augmentation in training
(gamma, blur, noise) and the TorchXRayVision input format (one channel in [-1024, 1024]).
"""

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NamedTuple

import numpy as np
import torch
from torch import Tensor
from torch.utils.data import Dataset
from torchvision.transforms import v2

from xray.data.images import (
    IMAGE_SIZE,
    Letterbox,
    blank_border,
    crop,
    equalise_histogram,
    load_grayscale,
)
from xray.train import protocol, protocol1b
from xray.train.protocol import InputMode
from xray.train.protocol1b import Init
from xray.train.records import Record


class Sample(NamedTuple):
    image: Tensor  # (3, size, size); (1, size, size) for the TorchXRayVision input
    label: Tensor  # () float
    zones: Tensor  # (6,) float
    position: int  # index of the record in the dataset


class _Gamma:
    def __call__(self, image: Tensor) -> Tensor:
        low, high = protocol1b.GAMMA_RANGE
        gamma = low + (high - low) * float(torch.rand(()))
        return torch.clamp(image, 0.0, 1.0) ** gamma


class _Noise:
    def __call__(self, image: Tensor) -> Tensor:
        if torch.rand(()) >= protocol1b.NOISE_P:
            return image
        return torch.clamp(image + protocol1b.NOISE_STD * torch.randn_like(image), 0.0, 1.0)


def _augmentation(photo: bool, scanner: bool = False) -> Callable[[Tensor], Tensor]:
    steps: list[Callable[[Tensor], Tensor]] = [
        v2.RandomAffine(
            degrees=protocol.ROTATION_DEGREES,
            translate=(protocol.TRANSLATE_FRACTION, protocol.TRANSLATE_FRACTION),
            scale=(1 - protocol.SCALE_RANGE, 1 + protocol.SCALE_RANGE),
        ),
        v2.ColorJitter(brightness=protocol.BRIGHTNESS, contrast=protocol.CONTRAST),
    ]
    if photo:
        steps += [
            v2.RandomPerspective(distortion_scale=0.2, p=0.5),
            v2.RandomApply([v2.GaussianBlur(kernel_size=5, sigma=(0.1, 2.0))], p=0.5),
            _Glare(p=0.3),
        ]
    if scanner:
        blur = v2.GaussianBlur(kernel_size=5, sigma=protocol1b.BLUR_SIGMA)
        steps += [_Gamma(), v2.RandomApply([blur], p=protocol1b.BLUR_P), _Noise()]

    def apply(image: Tensor) -> Tensor:
        for step in steps:
            image = step(image)
        return image

    return apply


class _Glare:
    """Adds one bright Gaussian spot, as from a light reflected on a screen or film."""

    def __init__(self, p: float) -> None:
        self.p = p

    def __call__(self, image: Tensor) -> Tensor:
        if torch.rand(()) >= self.p:
            return image
        _, rows, cols = image.shape
        cy, cx = (torch.rand(2) * torch.tensor([rows, cols])).tolist()
        yy = torch.arange(rows).view(-1, 1)
        xx = torch.arange(cols).view(1, -1)
        radius = max(rows, cols) * 0.1
        spot = torch.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * radius**2))
        return torch.clamp(image + 0.6 * spot, 0.0, 1.0)


def to_model_input(pixels: np.ndarray, size: int = IMAGE_SIZE) -> Tensor:
    """Letterbox a grayscale [0, 1] image to a (1, size, size) tensor."""
    box = Letterbox.for_shape((int(pixels.shape[0]), int(pixels.shape[1])), size)
    return torch.from_numpy(box.apply(pixels.astype(np.float32)))[None]


def normalise(gray: Tensor, init: Init = "imagenet") -> Tensor:
    """ImageNet statistics on three channels, or TorchXRayVision's one channel in [-1024, 1024]."""
    if init == "txv":
        return (gray.clamp(0.0, 1.0) * 2.0 - 1.0) * 1024.0
    mean = torch.tensor(protocol.IMAGENET_MEAN).view(3, 1, 1)
    std = torch.tensor(protocol.IMAGENET_STD).view(3, 1, 1)
    return (gray.expand(3, -1, -1) - mean) / std


class ClassificationDataset(Dataset[Sample]):
    def __init__(
        self,
        records: Sequence[Record],
        mode: InputMode,
        augment: bool,
        photo_augment: bool = False,
        size: int = IMAGE_SIZE,
        border: float = 0.0,
        harmonise: bool = False,
        scanner_augment: bool = False,
        init: Init = "imagenet",
    ) -> None:
        if mode == "crop" and any(r.crop_box is None for r in records):
            raise ValueError("lung-crop inputs need a crop box for every record")
        self.records = list(records)
        self.mode = mode
        self.size = size
        self.border = border  # share of each side blanked before cropping (DEC-22 check)
        self.harmonise = harmonise
        self.init: Init = init
        self.transform = _augmentation(photo_augment, scanner_augment) if augment else None

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, index: int) -> Sample:
        record = self.records[index]
        pixels = load_grayscale(record.path)
        if self.border:
            pixels = blank_border(pixels, self.border)
        if self.mode == "crop" and record.crop_box is not None:
            pixels = crop(pixels, record.crop_box)
        if self.harmonise:
            pixels = equalise_histogram(pixels)
        image = to_model_input(pixels, self.size)
        if self.transform is not None:
            image = self.transform(image)
        return Sample(
            normalise(image, self.init),
            torch.tensor(float(record.label)),
            torch.tensor(record.zones, dtype=torch.float32),
            index,
        )


class SegmentationSample(NamedTuple):
    image: Tensor  # (3, size, size)
    mask: Tensor  # (size, size) float
    position: int  # index of the pair in the dataset


class SegmentationDataset(Dataset[SegmentationSample]):
    """Image and lung-mask PNG pairs, letterboxed together (masks decoded beforehand)."""

    def __init__(self, pairs: Sequence[tuple[Path, Path]], size: int = IMAGE_SIZE) -> None:
        self.pairs = list(pairs)
        self.size = size

    def __len__(self) -> int:
        return len(self.pairs)

    def __getitem__(self, index: int) -> SegmentationSample:
        image_path, mask_path = self.pairs[index]
        pixels = load_grayscale(image_path)
        mask = load_grayscale(mask_path) > 0.5
        if mask.shape != pixels.shape:
            raise ValueError(f"{mask_path.name}: mask and image sizes differ")
        box = Letterbox.for_shape((int(pixels.shape[0]), int(pixels.shape[1])), self.size)
        image = torch.from_numpy(box.apply(pixels))[None]
        target = torch.from_numpy(box.apply_mask(mask).astype(np.float32))
        return SegmentationSample(normalise(image), target, index)
