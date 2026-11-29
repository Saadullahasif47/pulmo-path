"""The deployable model bundle: one approved Engine X version in one folder (plan Section 5.6).

``bundle.json`` names every file with its SHA-256: the lung model, the five classifiers (by seed),
the frozen operating point, the frozen quality gate and its per-seed embedding models. Loading
checks every digest, that the gate's embedding-model digest matches, that the seeds agree, and
that the caller asked for this bundle's **approved alias** (for example ``research-current``);
"latest" is never an alias (ADR-002 item 6). ``model_version`` is derived from the digests, so it
changes whenever any file does and never names two different models.

``python -m xray.inference.bundle --segmenter seg.onnx --classifier 13=cls-13.onnx ...``
``--frozen frozen.json --gate quality_gate.json --ood-models ood_models.npz``
``--alias research-current --out bundle/``
"""

import argparse
import hashlib
import json
import re
import shutil
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Final

from xray.analysis.freeze import FrozenPoint
from xray.analysis.gate_fit import load_ood_models
from xray.inference import Bundle, Runner
from xray.quality.gate import GateThresholds
from xray.train.protocol import PROTOCOL_TAG

MANIFEST: Final = "bundle.json"
_ALIAS: Final = re.compile(r"^research-[a-z0-9-]{1,40}$")
FORBIDDEN_ALIASES: Final = frozenset({"research-latest"})


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _check_alias(alias: str) -> None:
    if not _ALIAS.match(alias) or alias in FORBIDDEN_ALIASES:
        raise ValueError(f"{alias!r} is not an approved alias (research-..., never latest)")


def model_version(frozen: FrozenPoint, digests: Mapping[str, str]) -> str:
    combined = hashlib.sha256("".join(digests[k] for k in sorted(digests)).encode()).hexdigest()
    return f"{frozen.backbone}-{frozen.mode}-{len(frozen.seeds)}seeds-{combined[:12]}"


def pack(
    out: Path,
    alias: str,
    segmenter: Path,
    classifiers: Mapping[int, Path],
    frozen: Path,
    gate: Path,
    ood_models: Path,
) -> dict[str, object]:
    """Copy the files into ``out`` under fixed names and write ``bundle.json``."""
    _check_alias(alias)
    point = FrozenPoint.from_json(frozen.read_text(encoding="utf-8"))
    if set(classifiers) != set(point.seeds):
        raise ValueError(f"classifiers for seeds {sorted(classifiers)}, frozen seeds {point.seeds}")
    names = {
        "segmenter": ("segmenter.onnx", segmenter),
        "frozen": ("frozen_point.json", frozen),
        "gate": ("quality_gate.json", gate),
        "ood_models": ("ood_models.npz", ood_models),
    } | {f"classifier_{s}": (f"classifier-{s}.onnx", p) for s, p in sorted(classifiers.items())}
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, source in names.values():
        shutil.copyfile(source, out / name)
        files[name] = _sha256(out / name)
    manifest: dict[str, object] = {
        "protocol": PROTOCOL_TAG,
        "alias": alias,
        "model_version": model_version(point, files),
        "seeds": list(point.seeds),
        "files": files,
    }
    (out / MANIFEST).write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return manifest


def load(folder: Path, alias: str, make_runner: Callable[[Path], Runner]) -> Bundle:
    """Verify and load the bundle in ``folder``; ``make_runner`` opens one ONNX file."""
    _check_alias(alias)
    manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    if manifest["alias"] != alias:
        raise ValueError(f"the bundle is {manifest['alias']!r}, not the approved {alias!r}")
    files: dict[str, str] = manifest["files"]
    for name, digest in files.items():
        if Path(name).name != name:
            raise ValueError(f"unexpected file name {name!r} in the bundle")
        if _sha256(folder / name) != digest:
            raise ValueError(f"{name} does not match its SHA-256: the bundle is damaged")
    frozen = FrozenPoint.from_json((folder / "frozen_point.json").read_text(encoding="utf-8"))
    if model_version(frozen, files) != manifest["model_version"]:
        raise ValueError("model_version does not match the files")
    gate_text = (folder / "quality_gate.json").read_text(encoding="utf-8")
    if json.loads(gate_text)["ood_models_sha256"] != files["ood_models.npz"]:
        raise ValueError("the gate was frozen with other embedding models")
    seeds = tuple(int(s) for s in manifest["seeds"])
    if seeds != frozen.seeds:
        raise ValueError("the bundle's seeds differ from the frozen point's")
    return Bundle(
        model_version=str(manifest["model_version"]),
        segmenter=make_runner(folder / "segmenter.onnx"),
        classifiers={s: make_runner(folder / f"classifier-{s}.onnx") for s in seeds},
        ood_models=load_ood_models(folder / "ood_models.npz"),
        frozen=frozen,
        gate=GateThresholds.from_json(gate_text),
    )


def _seed_path(value: str) -> tuple[int, Path]:
    seed, _, path = value.partition("=")
    if not seed.isdigit() or not path:
        raise argparse.ArgumentTypeError("use SEED=PATH, for example 13=cls-13.onnx")
    return int(seed), Path(path)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="xray.inference.bundle", description=__doc__)
    parser.add_argument("--segmenter", required=True)
    parser.add_argument("--classifier", type=_seed_path, nargs="+", required=True)
    parser.add_argument("--frozen", required=True)
    parser.add_argument("--gate", required=True)
    parser.add_argument("--ood-models", required=True)
    parser.add_argument("--alias", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    found = pack(
        Path(args.out),
        str(args.alias),
        Path(args.segmenter),
        dict(args.classifier),
        Path(args.frozen),
        Path(args.gate),
        Path(args.ood_models),
    )
    print(json.dumps({"alias": found["alias"], "model_version": found["model_version"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
