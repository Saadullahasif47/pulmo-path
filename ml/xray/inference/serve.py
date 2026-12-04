"""Score one uploaded image with a loaded bundle: the server's entry point (sandbox, ML-4).

``load_bundle`` opens a verified bundle folder with ONNX Runtime on the CPU (one session per
file); ``score_png`` decodes a cleaned PNG to the same grayscale the pipeline was evaluated on and
returns the output contract as plain JSON values. Research output only, never a diagnosis.
"""

import dataclasses
import io
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from PIL import Image

from xray.contract import Prediction
from xray.data.images import Gray
from xray.inference import Bundle, Runner, predict
from xray.inference import bundle as bundle_files


def onnx_runner(path: Path) -> Runner:
    """One ONNX Runtime CPU session; the runner returns every output by name."""
    import onnxruntime as ort  # imported here: only a server that scores needs it

    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    names = [output.name for output in session.get_outputs()]
    input_name = session.get_inputs()[0].name

    def run(image: NDArray[np.float32]) -> Mapping[str, NDArray[np.float32]]:
        values = session.run(names, {input_name: image})
        pairs = zip(names, values, strict=True)
        return {name: np.asarray(value, dtype=np.float32) for name, value in pairs}

    return run


def load_bundle(
    folder: Path, alias: str, make_runner: Callable[[Path], Runner] = onnx_runner
) -> Bundle:
    return bundle_files.load(folder, alias, make_runner)


def with_glare_max(bundle: Bundle, glare_max: float) -> Bundle:
    """The same bundle with a different glare limit (a sandbox demo setting, never the frozen one).

    The frozen limit came from TBX11K, whose images have almost no saturated pixels, so real
    X-rays from other hospitals (white labels, borders, diaphragm) fail it. Only glare changes:
    blur and the out-of-distribution check keep their frozen values.
    """
    if not 0 < glare_max < 1:
        raise ValueError("glare_max is a share of pixels, between 0 and 1")
    return dataclasses.replace(bundle, gate=dataclasses.replace(bundle.gate, glare_max=glare_max))


def decode(png: bytes) -> Gray:
    """The cleaned upload as grayscale in [0, 1], like ``xray.data.images.load_grayscale``."""
    with Image.open(io.BytesIO(png)) as image:
        image.load()
        if image.mode in ("I;16", "I;16B", "I"):
            pixels = np.asarray(image, dtype=np.float32)
            top = float(pixels.max()) or 1.0
            scaled: Gray = np.clip(pixels / np.float32(top), 0.0, 1.0).astype(np.float32)
            return scaled
        grey: Gray = np.asarray(image.convert("L"), dtype=np.float32) / np.float32(255.0)
        return grey


def as_json(prediction: Prediction) -> dict[str, Any]:
    """The output contract fields the app shows (``XrayResult`` in the API)."""
    zones = prediction.zone_probabilities
    return {
        "decision_state": prediction.decision_state.value,
        "quality_reasons": list(prediction.quality_reasons),
        "calibrated_score": prediction.calibrated_score,
        "zone_probabilities": None if zones is None else {k: float(v) for k, v in zones.items()},
        "involved_zone_count": prediction.involved_zone_count,
        "model_version": prediction.model_version,
    }


def score_png(bundle: Bundle, png: bytes) -> dict[str, Any]:
    return as_json(predict(bundle, decode(png)))
