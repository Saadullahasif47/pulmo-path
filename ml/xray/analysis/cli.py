"""Paper 1 analysis from the notebook's score files: ``python -m xray.analysis.cli <step>``.

1. ``freeze``   average the seeds' calibration scores and freeze the operating point (JSON,
                committed to git before any test set is scored).
2. ``evaluate`` apply a frozen point to one scored set (averaging its seeds the same way).
3. ``compare``  RQ1 DeLong test, lung crop versus full image, on the same images.

Plain NumPy: no PyTorch and no GPU needed (ADR-004).
"""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from xray.analysis.evaluate import compare_inputs, evaluate
from xray.analysis.freeze import FrozenPoint, freeze
from xray.analysis.scores import Scores, average_seeds, load_scores
from xray.train.protocol import BACKBONES, INPUT_MODES


def _averaged(paths: Sequence[str]) -> Scores:
    return average_seeds([load_scores(Path(p)) for p in paths])


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="xray.analysis.cli", description=__doc__)
    steps = parser.add_subparsers(dest="step", required=True)

    p = steps.add_parser("freeze")
    p.add_argument("--calibration", nargs="+", required=True, help="one .npz per seed")
    p.add_argument("--backbone", choices=BACKBONES, required=True)
    p.add_argument("--mode", choices=INPUT_MODES, required=True)
    p.add_argument("--out", required=True)

    p = steps.add_parser("evaluate")
    p.add_argument("--frozen", required=True)
    p.add_argument("--scores", nargs="+", required=True, help="one .npz per seed")
    p.add_argument("--set-name", required=True)
    p.add_argument("--out", required=True)

    p = steps.add_parser("compare")
    p.add_argument("--crop", nargs="+", required=True, help="lung-crop .npz, one per seed")
    p.add_argument("--full", nargs="+", required=True, help="full-image .npz, one per seed")
    p.add_argument("--out", required=True)

    args = parser.parse_args(argv)
    if args.step == "freeze":
        frozen = freeze(_averaged(args.calibration), str(args.backbone), str(args.mode))
        _write(Path(args.out), frozen.to_json())
    elif args.step == "evaluate":
        frozen = FrozenPoint.from_json(Path(args.frozen).read_text(encoding="utf-8"))
        result = evaluate(frozen, _averaged(args.scores), str(args.set_name))
        _write(Path(args.out), json.dumps(result, indent=2, sort_keys=True) + "\n")
    else:
        result = compare_inputs(_averaged(args.crop), _averaged(args.full))
        _write(Path(args.out), json.dumps(result, indent=2, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
