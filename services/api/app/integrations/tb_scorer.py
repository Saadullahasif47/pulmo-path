"""Lung Check scoring with the released research model (sandbox only; ADR-002; ML-4).

Loads a verified Engine X bundle (``xray.inference.bundle``: every file checked against its
SHA-256, only the approved alias) once at start-up and scores one cleaned PNG at a time with ONNX
Runtime on the CPU. The ``xray`` package and ONNX Runtime are imported only when a bundle is
configured, so a server without one never needs them. Research output only, never a diagnosis.
"""

import importlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any


class BundleScorer:
    def __init__(self, folder: Path, alias: str, glare_max: float | None = None) -> None:
        self._serve: Any = importlib.import_module("xray.inference.serve")
        bundle = self._serve.load_bundle(folder, alias)
        if glare_max is not None:  # sandbox demo setting (TB_DEMO_GLARE_MAX)
            bundle = self._serve.with_glare_max(bundle, glare_max)
        self._bundle = bundle

    @property
    def model_version(self) -> str:
        return str(self._bundle.model_version)

    def score(self, png: bytes) -> Mapping[str, object]:
        result: Mapping[str, object] = self._serve.score_png(self._bundle, png)
        return result
