"""Training arms frozen by Paper 1b protocol v1 Section 5 (no PyTorch import here).

Every arm is DenseNet-121 on the lung crop at 512 px, three seeds, with Paper 1's optimiser,
schedule, early stopping and geometric augmentation unchanged. The arms add, in order:

- B: balanced sampling - each source gets an equal share of every epoch and, within a source,
  the two classes get equal shares (sampling with replacement, epoch length = training images).
- C: B plus histogram equalisation of each lung crop (train and test alike) and scanner
  augmentation in training (gamma, blur, noise).
- D: C plus the TorchXRayVision ``densenet121-res224-all`` initialisation instead of ImageNet;
  its input is one channel scaled to [-1024, 1024].

Arm E (frozen RAD-DINO embeddings) is exploratory and has its own step.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final, Literal

Init = Literal["imagenet", "txv"]

PROTOCOL_TAG: Final = "paper1b-protocol-v1"
BACKBONE: Final = "densenet121"
MODE: Final = "crop"
SEEDS: Final = (13, 42, 2027)
TXV_WEIGHTS: Final = "densenet121-res224-all"
TXV_VERSION: Final = "1.5.7"

GAMMA_RANGE: Final = (0.7, 1.5)
BLUR_SIGMA: Final = (0.1, 1.5)
BLUR_P: Final = 0.3
NOISE_STD: Final = 0.02
NOISE_P: Final = 0.3


@dataclass(frozen=True, slots=True)
class Arm:
    name: str
    balanced: bool
    harmonise: bool
    scanner_augment: bool
    init: Init


ARMS: Final = {
    "B": Arm("B", balanced=True, harmonise=False, scanner_augment=False, init="imagenet"),
    "C": Arm("C", balanced=True, harmonise=True, scanner_augment=True, init="imagenet"),
    "D": Arm("D", balanced=True, harmonise=True, scanner_augment=True, init="txv"),
}


def balanced_weights(sources: Sequence[str], labels: Sequence[int]) -> list[float]:
    """Sampling weight per image: equal mass per source, then per class within the source."""
    if len(sources) != len(labels) or not sources:
        raise ValueError("need one source and one label per image")
    if any(not s for s in sources):
        raise ValueError("every training image needs its source (use combine-sources)")
    cells = Counter(zip(sources, labels, strict=True))
    classes = Counter(source for source, _ in cells)
    per_source = 1.0 / len(classes)
    pairs = zip(sources, labels, strict=True)
    return [per_source / classes[s] / cells[(s, label)] for s, label in pairs]
