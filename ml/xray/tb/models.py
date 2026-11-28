"""TB screening classifiers with a shared six-zone head (protocol v1 Section 4 items 3 and 5).

Each backbone (ImageNet initialisation) feeds global average pooling, then two linear heads: one
TB logit and six zone logits (RU, RM, RL, LU, LM, LL). The pooled features are also returned as
the embedding used by the out-of-distribution gate and the shortcut probe.
"""

from typing import NamedTuple

import torch
from torch import Tensor, nn
from torchvision import models

from xray.train.protocol import Backbone
from xray.zones.geometry import ZONES


class Outputs(NamedTuple):
    tb_logit: Tensor  # (batch,)
    zone_logits: Tensor  # (batch, 6)
    embedding: Tensor  # (batch, features)


def _features(name: Backbone, pretrained: bool) -> tuple[nn.Module, int, bool]:
    """(feature extractor, feature width, needs ReLU after features)."""
    if name == "densenet121":
        weights = models.DenseNet121_Weights.IMAGENET1K_V1 if pretrained else None
        # memory_efficient recomputes each dense layer's concatenation in the backward pass
        # instead of storing it: the same outputs and gradients, far less GPU memory, so the
        # protocol's batch 32 at 512 px fits a 16 GB T4 (2026-11-28 decision log).
        model = models.densenet121(weights=weights, memory_efficient=True)
        return model.features, 1024, True
    if name == "efficientnet_b0":
        weights_e = models.EfficientNet_B0_Weights.IMAGENET1K_V1 if pretrained else None
        return models.efficientnet_b0(weights=weights_e).features, 1280, False
    weights_m = models.MobileNet_V3_Large_Weights.IMAGENET1K_V1 if pretrained else None
    return models.mobilenet_v3_large(weights=weights_m).features, 960, False


class TbClassifier(nn.Module):
    def __init__(self, backbone: Backbone, pretrained: bool = True) -> None:
        super().__init__()
        self.backbone_name = backbone
        self.features, width, self._relu = _features(backbone, pretrained)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.tb_head = nn.Linear(width, 1)
        self.zone_head = nn.Linear(width, len(ZONES))

    def forward(self, images: Tensor) -> Outputs:
        features = self.features(images)
        if self._relu:
            features = torch.relu(features)
        embedding = torch.flatten(self.pool(features), 1)
        return Outputs(self.tb_head(embedding).squeeze(1), self.zone_head(embedding), embedding)
