"""Training settings frozen by Paper 1 protocol v1 Section 4 (no PyTorch import here).

Every training entry point reads these; nothing in a notebook may override them.
"""

from typing import Final, Literal

Backbone = Literal["densenet121", "efficientnet_b0", "mobilenet_v3_large"]
InputMode = Literal["full", "crop"]

PROTOCOL_TAG: Final = "paper1-protocol-v1.1"
BACKBONES: Final[tuple[Backbone, ...]] = ("densenet121", "efficientnet_b0", "mobilenet_v3_large")
INPUT_MODES: Final[tuple[InputMode, ...]] = ("full", "crop")
SEEDS: Final = (13, 42, 2027)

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
