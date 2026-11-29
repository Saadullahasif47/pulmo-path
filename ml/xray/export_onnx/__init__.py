"""ONNX export of a trained TB classifier or lung model with a parity check (ML-4; Section 5.4).

The research service runs the model with ONNX Runtime on CPU (ADR-002). An exported file is
accepted only when ONNX Runtime reproduces the PyTorch outputs on real images within
``PARITY_ATOL``, and its manifest records the file's SHA-256, the source weights' SHA-256, the
model version and the exact input contract, so a deployed model is always traceable (Section 5.6).
"""

import hashlib
import io
from contextlib import redirect_stdout
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

import numpy as np
import onnxruntime as ort
import torch
from torch import Tensor

from xray.seg.unet import LungUNet
from xray.tb.models import TbClassifier
from xray.train.protocol import PROTOCOL_TAG

OPSET: Final = 18
OUTPUTS: Final = ("tb_logit", "zone_logits", "embedding")
SEG_OUTPUTS: Final = ("mask_logits",)  # (batch, size, size); xray.inference.SEG_OUTPUT
# Largest allowed |ONNX - PyTorch| on any logit or embedding value. Float32 kernels that only
# reorder sums differ by about 1e-6; anything near 1e-4 means a wrong graph, not rounding.
PARITY_ATOL: Final = 1e-4


@dataclass(frozen=True, slots=True)
class Parity:
    images: int
    max_abs_tb_logit: float
    max_abs_zone_logit: float
    max_abs_embedding: float
    tolerance: float

    @property
    def passed(self) -> bool:
        worst = max(self.max_abs_tb_logit, self.max_abs_zone_logit, self.max_abs_embedding)
        return bool(np.isfinite(worst)) and worst <= self.tolerance


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(
    model: TbClassifier | LungUNet,
    example: Tensor,
    path: Path,
    outputs: tuple[str, ...] = OUTPUTS,
) -> None:
    """Write ``model`` (evaluation mode, batch dimension dynamic) to ``path``."""
    model.eval()
    path.parent.mkdir(parents=True, exist_ok=True)
    with torch.no_grad(), redirect_stdout(io.StringIO()):  # the exporter's progress lines
        torch.onnx.export(
            model,
            (example,),
            str(path),
            input_names=["image"],
            output_names=list(outputs),
            dynamic_shapes={"images": {0: torch.export.Dim("batch")}},
            opset_version=OPSET,
            verbose=False,
        )


def parity(
    model: TbClassifier, path: Path, images: Tensor, tolerance: float = PARITY_ATOL
) -> Parity:
    """Compare ONNX Runtime with PyTorch on the same ``images`` (N, 3, H, W)."""
    model.eval()
    with torch.no_grad():
        reference = model(images)
    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    onnx_out = session.run(list(OUTPUTS), {"image": images.numpy().astype(np.float32)})
    diffs = [
        float(np.abs(np.asarray(got) - want.numpy()).max())
        for got, want in zip(onnx_out, reference, strict=True)
    ]
    return Parity(int(images.shape[0]), diffs[0], diffs[1], diffs[2], tolerance)


@dataclass(frozen=True, slots=True)
class SegParity:
    images: int
    max_abs_mask_logit: float
    mask_disagreement: float  # share of pixels whose 0.5 mask differs between the two
    tolerance: float

    @property
    def passed(self) -> bool:
        return bool(np.isfinite(self.max_abs_mask_logit)) and (
            self.max_abs_mask_logit <= self.tolerance
        )


def seg_parity(
    model: LungUNet, path: Path, images: Tensor, tolerance: float = PARITY_ATOL
) -> SegParity:
    """The lung model through ONNX Runtime against PyTorch on the same ``images``."""
    model.eval()
    with torch.no_grad():
        reference = model(images).numpy()
    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    got = np.asarray(
        session.run(list(SEG_OUTPUTS), {"image": images.numpy().astype(np.float32)})[0]
    )
    disagree = float(((got >= 0) != (reference >= 0)).mean())
    return SegParity(
        int(images.shape[0]), float(np.abs(got - reference).max()), disagree, tolerance
    )


def seg_manifest(
    onnx_path: Path, weights_path: Path, size: int, found: SegParity
) -> dict[str, object]:
    weights_sha256 = sha256_file(weights_path)
    return {
        "protocol": PROTOCOL_TAG,
        "model_version": f"lungunet-resnet34-{weights_sha256[:12]}",
        "onnx_sha256": sha256_file(onnx_path),
        "weights_sha256": weights_sha256,
        "opset": OPSET,
        "input": {
            "name": "image",
            "shape": ["batch", 3, size, size],
            "dtype": "float32",
            "preprocessing": (
                "grayscale, letterbox to size x size, scale to 0-1, ImageNet mean and standard "
                "deviation, replicated to 3 channels (xray.inference.model_input)"
            ),
        },
        "outputs": list(SEG_OUTPUTS),
        "mask_rule": "sigmoid(mask_logits) >= 0.5 (xray.train.loops.predict_masks)",
        "parity": {**asdict(found), "passed": found.passed},
    }


def manifest(
    onnx_path: Path,
    weights_path: Path,
    run: dict[str, object],
    size: int,
    found: Parity,
) -> dict[str, object]:
    """The deployment manifest stored next to the ONNX file (Section 5.6)."""
    weights_sha256 = sha256_file(weights_path)
    return {
        "protocol": PROTOCOL_TAG,
        # Immutable: names the exact weights, never "latest" (Section 5.6).
        "model_version": f"{run['backbone']}-{run['mode']}-{run['seed']}-{weights_sha256[:12]}",
        "backbone": run["backbone"],
        "mode": run["mode"],
        "seed": run["seed"],
        "onnx_sha256": sha256_file(onnx_path),
        "weights_sha256": weights_sha256,
        "opset": OPSET,
        "input": {
            "name": "image",
            "shape": ["batch", 3, size, size],
            "dtype": "float32",
            "preprocessing": (
                "grayscale, letterbox to size x size, scale to 0-1, ImageNet mean and standard "
                "deviation, replicated to 3 channels (xray.train.datasets.to_model_input)"
            ),
        },
        "outputs": list(OUTPUTS),
        "parity": {**asdict(found), "passed": found.passed},
    }
