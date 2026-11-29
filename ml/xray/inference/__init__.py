"""Engine X inference for one image: the research service's pipeline (ADR-002; plan Section 5.4).

Plain NumPy around model *runners*: each runner takes the model input ``(1, 3, size, size)``
float32 and returns its named outputs. The research service builds runners with ONNX Runtime;
tests use small NumPy functions. Every step reuses the code the paper's numbers come from, so the
service cannot drift from what was evaluated:

1. the lung model's mask on the letterboxed image (``xray.zones.geometry.check_mask``, the lung
   crop box mapped back to source pixels), exactly as ``seg-predict`` did;
2. blur and glare on the gate view (``xray.quality.measures``);
3. each seed's classifier on the lung crop (``to_model_input`` + ImageNet normalisation);
4. the out-of-distribution distance per seed under that seed's frozen embedding model, averaged;
5. the gate (``apply_gate``); seeds averaged in probability space (``average_seeds``), the frozen
   temperatures, and the frozen band (``decide``);
6. the output contract (``xray.contract.Prediction``).

``uncertainty`` stays ``None``: the protocol does not define a number for it yet, and none is
invented here. Research output only, never a diagnosis.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

from xray.analysis.freeze import FrozenPoint
from xray.contract import ZONE_INVOLVED_AT, Prediction
from xray.data.images import IMAGE_SIZE, Gray, Letterbox, crop
from xray.quality.gate import (
    EmbeddingModel,
    GateThresholds,
    apply_gate,
    glare_fraction,
    laplacian_variance,
)
from xray.quality.measures import gate_view
from xray.train.protocol import IMAGENET_MEAN, IMAGENET_STD
from xray.uncertainty.calibration import apply_temperature, logit, sigmoid
from xray.uncertainty.selective import DecisionState, decide
from xray.zones.geometry import ZONES, check_mask, lung_crop_box

Runner = Callable[[NDArray[np.float32]], Mapping[str, NDArray[np.float32]]]
SEG_OUTPUT: Final = "mask_logits"  # (1, size, size); xray.export_onnx.SEG_OUTPUTS
CLS_OUTPUTS: Final = ("tb_logit", "zone_logits", "embedding")  # xray.export_onnx.OUTPUTS
MASK_AT: Final = 0.5  # the lung model's own cut-off (xray.train.loops.predict_masks)

_MEAN: Final = np.array(IMAGENET_MEAN, dtype=np.float32).reshape(3, 1, 1)
_STD: Final = np.array(IMAGENET_STD, dtype=np.float32).reshape(3, 1, 1)


def model_input(pixels: Gray, size: int = IMAGE_SIZE) -> NDArray[np.float32]:
    """Letterbox, replicate to 3 channels, ImageNet-normalise: ``(1, 3, size, size)`` float32.

    The NumPy twin of ``xray.train.datasets.to_model_input`` followed by ``normalise``.
    """
    box = Letterbox.for_shape((int(pixels.shape[0]), int(pixels.shape[1])), size)
    gray = box.apply(pixels.astype(np.float32))[None]
    result: NDArray[np.float32] = ((np.repeat(gray, 3, axis=0) - _MEAN) / _STD)[None].astype(
        np.float32
    )
    return result


@dataclass(frozen=True, slots=True)
class Bundle:
    """Everything one approved model version needs; built by ``xray.inference.bundle``."""

    model_version: str
    segmenter: Runner
    classifiers: Mapping[int, Runner]  # by seed
    ood_models: Mapping[int, EmbeddingModel]  # by seed
    frozen: FrozenPoint
    gate: GateThresholds
    size: int = IMAGE_SIZE

    def __post_init__(self) -> None:
        seeds = set(self.frozen.seeds)
        if set(self.classifiers) != seeds or set(self.ood_models) != seeds:
            raise ValueError("one classifier and one embedding model for each frozen seed")
        if self.frozen.mode != "crop":
            raise ValueError("the deployed model is the lung-crop model (Amendment 3 item 2)")


def _output(outputs: Mapping[str, NDArray[np.float32]], name: str) -> NDArray[np.float64]:
    if name not in outputs:
        raise ValueError(f"the model returned no {name!r}")
    return np.asarray(outputs[name], dtype=np.float64)


def predict(bundle: Bundle, pixels: Gray) -> Prediction:
    """One grayscale image in [0, 1] (source resolution) to the output contract."""
    shape = (int(pixels.shape[0]), int(pixels.shape[1]))
    letterbox = Letterbox.for_shape(shape, bundle.size)
    mask_logits = _output(bundle.segmenter(model_input(pixels, bundle.size)), SEG_OUTPUT)
    mask = sigmoid(mask_logits.reshape(bundle.size, bundle.size)) >= MASK_AT
    mask_check = check_mask(mask)
    view = gate_view(pixels, bundle.size)
    blur, glare = laplacian_variance(view), glare_fraction(view)

    if not mask_check.ok:  # no lungs to crop: rejected before any classifier runs
        found = apply_gate(bundle.gate, blur, glare, 0.0, False, mask_check.reason)
        return _rejected(bundle, found.reasons)

    lungs = crop(pixels, letterbox.to_source_box(lung_crop_box(mask)))
    image = model_input(lungs, bundle.size)
    tb, zones, distances = [], [], []
    for seed in bundle.frozen.seeds:
        outputs = bundle.classifiers[seed](image)
        tb.append(sigmoid(_output(outputs, CLS_OUTPUTS[0]).reshape(())))
        zones.append(sigmoid(_output(outputs, CLS_OUTPUTS[1]).reshape(len(ZONES))))
        embedding = _output(outputs, CLS_OUTPUTS[2]).reshape(1, -1)
        distances.append(float(bundle.ood_models[seed].distance(embedding)[0]))
    ood = float(np.mean(distances))
    found = apply_gate(bundle.gate, blur, glare, ood, True)
    if not found.passed:
        return _rejected(bundle, found.reasons)

    raw = float(np.mean(tb))
    calibrated = float(apply_temperature(logit(np.array([raw])), bundle.frozen.temperature)[0])
    mean_zones = np.mean(zones, axis=0)
    zone_probabilities = {
        zone: float(apply_temperature(logit(mean_zones[i : i + 1]), t)[0])
        for i, (zone, t) in enumerate(zip(ZONES, bundle.frozen.zone_temperatures, strict=True))
    }
    return Prediction(
        quality_status="pass",
        quality_reasons=(),
        model_score=raw,
        calibrated_score=calibrated,
        decision_state=decide(
            calibrated, bundle.frozen.band_lower, bundle.frozen.band_upper, quality_ok=True
        ),
        zone_probabilities=zone_probabilities,
        involved_zone_count=sum(p >= ZONE_INVOLVED_AT for p in zone_probabilities.values()),
        uncertainty=None,
        model_version=bundle.model_version,
    )


def _rejected(bundle: Bundle, reasons: tuple[str, ...]) -> Prediction:
    return Prediction(
        quality_status="fail",
        quality_reasons=reasons,
        model_score=None,
        calibrated_score=None,
        decision_state=DecisionState.REJECTED_QUALITY,
        zone_probabilities=None,
        involved_zone_count=None,
        uncertainty=None,
        model_version=bundle.model_version,
    )
