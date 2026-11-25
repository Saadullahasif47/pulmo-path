"""Training settings frozen by Paper 1 protocol v1 Section 4 and Amendments 3-4 (no PyTorch
import here).

Every training entry point reads these; nothing in a notebook may override them. DenseNet-121 is
the primary backbone, trained with 5 seeds; the other two are exploratory, with 3 seeds
(Amendment 3 item 2).
"""

from typing import Final, Literal

Backbone = Literal["densenet121", "efficientnet_b0", "mobilenet_v3_large"]
InputMode = Literal["full", "crop"]

PROTOCOL_TAG: Final = "paper1-protocol-v1.4"
BACKBONES: Final[tuple[Backbone, ...]] = ("densenet121", "efficientnet_b0", "mobilenet_v3_large")
PRIMARY_BACKBONE: Final[Backbone] = "densenet121"
INPUT_MODES: Final[tuple[InputMode, ...]] = ("full", "crop")
PRIMARY_SEEDS: Final = (13, 42, 2027, 7, 99)
EXPLORATORY_SEEDS: Final = (13, 42, 2027)


def seeds_for(backbone: str) -> tuple[int, ...]:
    if backbone not in BACKBONES:
        raise ValueError(f"unknown backbone: {backbone!r}")
    return PRIMARY_SEEDS if backbone == PRIMARY_BACKBONE else EXPLORATORY_SEEDS


IMAGE_SIZE: Final = 512
LEARNING_RATE: Final = 1e-4
WEIGHT_DECAY: Final = 1e-4
MAX_EPOCHS: Final = 30
BATCH_SIZE: Final = 32
EARLY_STOP_PATIENCE: Final = 5

ROTATION_DEGREES: Final = 10.0
SCALE_RANGE: Final = 0.10
TRANSLATE_FRACTION: Final = 0.05
BRIGHTNESS: Final = 0.10
CONTRAST: Final = 0.10

IMAGENET_MEAN: Final = (0.485, 0.456, 0.406)
IMAGENET_STD: Final = (0.229, 0.224, 0.225)

SEGMENTATION_DICE_TARGET: Final = 0.95
