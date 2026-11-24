"""Lung segmentation U-Net with a ResNet-34 encoder (protocol v1 Section 4 item 2).

Encoder stages at 1/2, 1/4, 1/8, 1/16 and 1/32 of the input; each decoder block upsamples by 2,
joins the matching encoder stage and applies two 3 x 3 convolutions. Output: one logit per pixel
(lung versus not lung) at the input size.
"""

import torch
from torch import Tensor, nn
from torch.nn import functional
from torchvision import models


def _conv(in_channels: int, out_channels: int) -> nn.Sequential:
    return nn.Sequential(
        nn.Conv2d(in_channels, out_channels, 3, padding=1, bias=False),
        nn.BatchNorm2d(out_channels),
        nn.ReLU(inplace=True),
        nn.Conv2d(out_channels, out_channels, 3, padding=1, bias=False),
        nn.BatchNorm2d(out_channels),
        nn.ReLU(inplace=True),
    )


class _Up(nn.Module):
    def __init__(self, in_channels: int, skip_channels: int, out_channels: int) -> None:
        super().__init__()
        self.block = _conv(in_channels + skip_channels, out_channels)

    def forward(self, x: Tensor, skip: Tensor) -> Tensor:
        x = functional.interpolate(x, size=skip.shape[-2:], mode="bilinear", align_corners=False)
        result: Tensor = self.block(torch.cat([x, skip], dim=1))
        return result


class LungUNet(nn.Module):
    def __init__(self, pretrained: bool = True) -> None:
        super().__init__()
        weights = models.ResNet34_Weights.IMAGENET1K_V1 if pretrained else None
        encoder = models.resnet34(weights=weights)
        self.stem = nn.Sequential(encoder.conv1, encoder.bn1, encoder.relu)  # 64 @ 1/2
        self.pool = encoder.maxpool
        self.layer1, self.layer2 = encoder.layer1, encoder.layer2  # 64 @ 1/4, 128 @ 1/8
        self.layer3, self.layer4 = encoder.layer3, encoder.layer4  # 256 @ 1/16, 512 @ 1/32
        self.up4 = _Up(512, 256, 256)
        self.up3 = _Up(256, 128, 128)
        self.up2 = _Up(128, 64, 64)
        self.up1 = _Up(64, 64, 32)
        self.head = nn.Conv2d(32, 1, 1)

    def forward(self, images: Tensor) -> Tensor:
        s1 = self.stem(images)
        s2 = self.layer1(self.pool(s1))
        s3 = self.layer2(s2)
        s4 = self.layer3(s3)
        s5 = self.layer4(s4)
        x = self.up4(s5, s4)
        x = self.up3(x, s3)
        x = self.up2(x, s2)
        x = self.up1(x, s1)
        logits = functional.interpolate(
            self.head(x), size=images.shape[-2:], mode="bilinear", align_corners=False
        )
        return logits.squeeze(1)


def dice_bce_loss(logits: Tensor, masks: Tensor, smooth: float = 1.0) -> Tensor:
    """Soft Dice loss plus binary cross-entropy, averaged over the batch."""
    probabilities = torch.sigmoid(logits)
    dims = (1, 2)
    overlap = (probabilities * masks).sum(dims)
    dice = (2 * overlap + smooth) / (probabilities.sum(dims) + masks.sum(dims) + smooth)
    bce = functional.binary_cross_entropy_with_logits(logits, masks)
    return (1 - dice).mean() + bce


def dice_score(logits: Tensor, masks: Tensor) -> Tensor:
    """Hard Dice per image (prediction thresholded at 0.5)."""
    predicted = (torch.sigmoid(logits) >= 0.5).float()
    dims = (1, 2)
    overlap = (predicted * masks).sum(dims)
    total = predicted.sum(dims) + masks.sum(dims)
    return torch.where(total > 0, 2 * overlap / total.clamp(min=1e-8), torch.ones_like(total))
