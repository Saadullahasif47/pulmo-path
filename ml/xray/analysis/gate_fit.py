"""Fit and freeze the quality and out-of-distribution gate (protocol Section 4 item 8; ML-4).

Blur and glare thresholds come from the selection (model-selection validation) split's measures
(``xray.quality.measures``): the 1st percentile of sharpness and the 99th of glare, over images
that passed the lung-mask check. The out-of-distribution score is the Mahalanobis distance of a
model's embedding, computed **per seed** for the five DenseNet-121 lung-crop runs and averaged
per image (Amendment 3 item 2: the gate uses the deployed model, the mean of the five seeds;
embeddings of different seeds live in different spaces, so distances are averaged, not
embeddings). Its threshold is the 99th percentile of that averaged distance on the selection
split.

Which embeddings the mean and covariance are fitted on is an open decision (decision log,
2026-11-29): Amendment 1 says the selection split's, but it has fewer images (about 560) than
the embedding has dimensions (1,024), so its covariance is singular. ``fit_on`` names the
embedding files explicitly; a set with fewer images than dimensions is refused by
``EmbeddingModel.fit`` rather than turned into a distorted threshold.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from xray.quality import measures
from xray.quality.gate import EmbeddingModel, fit_thresholds
from xray.train.protocol import PRIMARY_SEEDS, PROTOCOL_TAG


@dataclass(frozen=True, slots=True)
class Embeddings:
    seed: int
    image_ids: NDArray[np.str_]
    values: NDArray[np.float64]
    sha256: str


def load_embeddings(path: Path) -> Embeddings:
    with np.load(path, allow_pickle=False) as data:
        order = np.argsort(data["image_ids"], kind="stable")
        return Embeddings(
            seed=int(data["seed"]),
            image_ids=data["image_ids"][order].astype(np.str_),
            values=data["embeddings"][order].astype(np.float64),
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        )


def _by_seed(files: Sequence[Embeddings], what: str) -> dict[int, Embeddings]:
    seeds = [f.seed for f in files]
    if sorted(seeds) != sorted(PRIMARY_SEEDS) or len(set(seeds)) != len(seeds):
        raise ValueError(f"{what}: need one file for each DenseNet-121 seed {PRIMARY_SEEDS}")
    return {f.seed: f for f in files}


def fit_ood_models(fit_on: Sequence[Embeddings]) -> dict[int, EmbeddingModel]:
    """Each seed's own mean and precision (the deployed gate needs exactly these)."""
    fitted = _by_seed(fit_on, "fit")
    return {seed: EmbeddingModel.fit(fitted[seed].values) for seed in PRIMARY_SEEDS}


def ood_scores(fit_on: Sequence[Embeddings], score: Sequence[Embeddings]) -> NDArray[np.float64]:
    """Per image, the mean over seeds of the Mahalanobis distance under that seed's model."""
    return ood_distances(fit_ood_models(fit_on), score)


def ood_distances(
    models: Mapping[int, EmbeddingModel], score: Sequence[Embeddings]
) -> NDArray[np.float64]:
    scored = _by_seed(score, "score")
    first = scored[PRIMARY_SEEDS[0]].image_ids
    distances = []
    for seed in PRIMARY_SEEDS:
        if not np.array_equal(scored[seed].image_ids, first):
            raise ValueError("the seeds' score files cover different images")
        distances.append(models[seed].distance(scored[seed].values))
    result: NDArray[np.float64] = np.mean(distances, axis=0)
    return result


def save_ood_models(models: Mapping[int, EmbeddingModel], path: Path) -> str:
    """Write every seed's mean and precision to one ``.npz``; returns its SHA-256."""
    seeds = sorted(models)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        np.savez_compressed(
            handle,
            seeds=np.array(seeds, dtype=np.int64),
            means=np.stack([models[s].mean for s in seeds]),
            precisions=np.stack([models[s].precision for s in seeds]),
        )
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_ood_models(path: Path) -> dict[int, EmbeddingModel]:
    with np.load(path, allow_pickle=False) as data:
        means = data["means"].astype(np.float64)
        precisions = data["precisions"].astype(np.float64)
        return {
            int(seed): EmbeddingModel(means[i], precisions[i])
            for i, seed in enumerate(data["seeds"].tolist())
        }


@dataclass(frozen=True, slots=True)
class FrozenGate:
    protocol: str
    blur_min: float
    glare_max: float
    ood_max: float
    ood_fit_on: str  # which split's embeddings the mean and covariance came from
    selection_images: int
    measures_sha256: str
    selection_sha256: dict[str, str]
    fit_sha256: dict[str, str]
    ood_models_sha256: str  # the per-seed means and precisions the deployed gate loads

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True) + "\n"


def freeze_gate(
    measures_text: str,
    selection: Sequence[Embeddings],
    fit_on: Sequence[Embeddings],
    fit_on_name: str,
    models_path: Path,
) -> FrozenGate:
    """Thresholds, and the per-seed embedding models written to ``models_path``."""
    rows = [r for r in measures.read(measures_text) if r.mask_ok]
    ids = sorted(r.image for r in rows)
    scored = _by_seed(selection, "selection")[PRIMARY_SEEDS[0]].image_ids.tolist()
    if ids != scored:
        raise ValueError("the measures and the selection scores cover different images")
    models = fit_ood_models(fit_on)
    ood = ood_distances(models, selection)
    models_sha256 = save_ood_models(models, models_path)
    thresholds = fit_thresholds([r.blur for r in rows], [r.glare for r in rows], ood.tolist())
    return FrozenGate(
        protocol=PROTOCOL_TAG,
        blur_min=thresholds.blur_min,
        glare_max=thresholds.glare_max,
        ood_max=thresholds.ood_max,
        ood_fit_on=fit_on_name,
        selection_images=len(rows),
        measures_sha256=hashlib.sha256(measures_text.encode("utf-8")).hexdigest(),
        selection_sha256={str(e.seed): e.sha256 for e in selection},
        fit_sha256={str(e.seed): e.sha256 for e in fit_on},
        ood_models_sha256=models_sha256,
    )
