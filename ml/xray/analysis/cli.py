"""Paper 1 analysis from the notebook's score files: ``python -m xray.analysis.cli <step>``.

1. ``freeze``    average all the backbone's protocol seeds on the calibration split and freeze
                 the operating point (JSON; its SHA-256 is printed and recorded in git before
                 any test set is scored).
2. ``evaluate``  apply a frozen point to one scored set (averaging its seeds the same way);
                 ``--recalibrate`` adds the secondary site-recalibrated analysis.
3. ``rq1``       the primary estimand, from a JSON file naming each site's per-seed crop and
                 full-image score files (and optionally the internal test's, for the
                 difference-in-differences).
4. ``power``     the RQ1 power simulation (Amendment 3 item 7).
5. ``shortcut``  the Pakistani-set image-property checks and shortcut probe (DEC-22).
0. ``check-incoming`` verify the notebook's ``lungguard_runs.zip`` (SHA-256 manifest) and
                 unpack it; lists the protocol runs still missing.
6. ``report``    the paper's results tables and SVG figures from one configuration
                 (``xray.analysis.report``).
7. ``freeze-gate`` the quality and out-of-distribution gate thresholds (ML-4), frozen before
                 any external image is scored (``xray.analysis.gate_fit``).
8. ``zone-agreement`` the radiologist's zone reading against the weak labels (pilot) or the
                 model (main reading; RQ3, ``xray.analysis.zone_agreement``).
9. ``run-all``   every pre-specified Paper 1 analysis from the checked results and frozen
                 points, with one summary (``xray.analysis.run_all``).

Plain NumPy: no PyTorch and no GPU needed (ADR-004).
"""

import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from xray.analysis import gate_fit, incoming, power, run_all, shortcut, zone_agreement
from xray.analysis import report as paper_report
from xray.analysis.evaluate import evaluate, site_recalibrated, zone_predictions
from xray.analysis.freeze import FrozenPoint, freeze, sha256_text
from xray.analysis.rq1 import PairedArms, paired_arms, rq1
from xray.analysis.scores import Scores, average_seeds, load_scores
from xray.data.images import load_grayscale


def _averaged(paths: Sequence[str]) -> Scores:
    return average_seeds([load_scores(Path(p)) for p in paths])


def _zone_agreement(args: argparse.Namespace) -> dict[str, object]:
    from xray.data import zone_reading
    from xray.zones.geometry import ZONES

    part: zone_reading.Part = "pilot" if args.part == "pilot" else "main"
    key_rows = zone_reading.read_key(Path(args.key).read_text(encoding="utf-8"))
    readings = zone_reading.read_sheet(Path(args.sheet).read_text(encoding="utf-8"), part, key_rows)
    records = json.loads(Path(args.records).read_text(encoding="utf-8"))["records"]
    keyed = {k.path for k in key_rows}
    weak = {r["path"]: [int(r["zones"][z]) for z in ZONES] for r in records if r["path"] in keyed}
    model = None
    if part == "pilot":
        if args.frozen or args.scores:
            raise SystemExit("the pilot checks the weak-label rule only: no model scores")
    else:
        if not (args.frozen and args.scores):
            raise SystemExit("the main reading needs --frozen and --scores")
        frozen = FrozenPoint.from_json(Path(args.frozen).read_text(encoding="utf-8"))
        scores = _averaged(args.scores)
        predicted = zone_predictions(frozen, scores)
        model = {str(i): predicted[n].tolist() for n, i in enumerate(scores.image_ids)}
    report = zone_agreement.agreement_report(readings, weak, model)
    return {"part": part, **report}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _json(value: object) -> str:
    return json.dumps(value, indent=2, sort_keys=True) + "\n"


def _arms(entry: dict[str, list[str]]) -> PairedArms:
    return paired_arms(
        [load_scores(Path(p)) for p in entry["crop"]], [load_scores(Path(p)) for p in entry["full"]]
    )


def _split_rows(path: Path) -> list[tuple[int, str]]:
    rows = [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()[1:]]
    return [(int(label), image) for _, label, _, image in rows]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="xray.analysis.cli", description=__doc__)
    steps = parser.add_subparsers(dest="step", required=True)

    p = steps.add_parser("freeze")
    p.add_argument("--calibration", nargs="+", required=True, help="one .npz per seed")
    p.add_argument("--out", required=True)

    p = steps.add_parser("evaluate")
    p.add_argument("--frozen", required=True)
    p.add_argument("--scores", nargs="+", required=True, help="one .npz per seed")
    p.add_argument("--set-name", required=True)
    p.add_argument("--recalibrate", action="store_true", help="external sets: secondary analysis")
    p.add_argument("--out", required=True)

    p = steps.add_parser("rq1")
    p.add_argument("--config", required=True, help='{"sites": {...}, "internal": {...}}')
    p.add_argument("--out", required=True)

    p = steps.add_parser("power")
    p.add_argument("--studies", type=int, default=power.STUDIES)
    p.add_argument("--resamples", type=int, default=power.RESAMPLES)
    p.add_argument("--out", required=True)

    p = steps.add_parser("shortcut")
    p.add_argument("--split-file", required=True, help="pakistan.tsv from external-split")
    p.add_argument("--root", required=True)
    p.add_argument("--out", required=True)

    p = steps.add_parser("check-incoming")
    p.add_argument("--zip", required=True, help="lungguard_runs.zip from the notebook's section 6")
    p.add_argument("--out", required=True, help="for example ml/results_incoming")

    p = steps.add_parser("run-all")
    p.add_argument("--incoming", required=True, help="checked results, e.g. ml/results_incoming")
    p.add_argument("--frozen", required=True, help="ml/results/frozen")
    p.add_argument("--out", required=True, help="e.g. ml/results/paper1")

    p = steps.add_parser("zone-agreement")
    p.add_argument("--key", required=True, help="key.csv from zone-reading-kit")
    p.add_argument("--sheet", required=True, help="the radiologist's filled sheet")
    p.add_argument("--part", choices=("pilot", "main"), required=True)
    p.add_argument("--records", required=True, help="records.json (the weak zone labels)")
    p.add_argument("--frozen", help="main reading: the frozen DenseNet-121 crop point")
    p.add_argument("--scores", nargs="+", help="main reading: the 5 internal-test score files")
    p.add_argument("--out", required=True)

    p = steps.add_parser("freeze-gate")
    p.add_argument("--measures", required=True, help="quality/selection.tsv")
    p.add_argument("--selection", nargs="+", required=True, help="5 DenseNet crop selection.npz")
    p.add_argument(
        "--fit-on", nargs="+", required=True, help="5 files whose embeddings fit the model"
    )
    p.add_argument(
        "--fit-on-name", required=True, help="which split --fit-on is (see the decision log)"
    )
    p.add_argument("--out", required=True)
    p.add_argument("--models-out", required=True, help="per-seed embedding models (.npz)")

    p = steps.add_parser("report")
    p.add_argument("--config", required=True, help="frozen points, per-set seed files, rq1")
    p.add_argument("--out", required=True, help="folder for results_tables.md and figures/")

    args = parser.parse_args(argv)
    out = Path(args.out)
    if args.step == "freeze":
        text = freeze(_averaged(args.calibration)).to_json()
        _write(out, text)
        print(f"frozen point written; SHA-256 {sha256_text(text)}")
    elif args.step == "evaluate":
        frozen = FrozenPoint.from_json(Path(args.frozen).read_text(encoding="utf-8"))
        scores = _averaged(args.scores)
        result = evaluate(frozen, scores, str(args.set_name))
        if args.recalibrate:
            result["site_recalibrated"] = site_recalibrated(scores, str(args.set_name))
        _write(out, _json(result))
    elif args.step == "rq1":
        config = json.loads(Path(args.config).read_text(encoding="utf-8"))
        sites = {name: _arms(entry) for name, entry in config["sites"].items()}
        internal = _arms(config["internal"]) if config.get("internal") else None
        _write(out, _json(rq1(sites, internal)))
    elif args.step == "check-incoming":
        found = incoming.check_and_extract(Path(args.zip), out)
        print(
            f"{len(found.runs)} runs, {found.files} files verified (code {found.code_tag}, "
            f"packed {found.packed_at})"
        )
        print("runs:", ", ".join(found.runs) or "none")
        print("still missing:", ", ".join(found.missing) or "none")
        print("quality measures:", ", ".join(found.quality) or "none (code before v0.8)")
    elif args.step == "run-all":
        run_all.run_all(Path(args.incoming), Path(args.frozen), out, main)
        print(f"wrote {out / 'summary.md'}")
    elif args.step == "zone-agreement":
        _write(out, _json(_zone_agreement(args)))
    elif args.step == "freeze-gate":
        gate = gate_fit.freeze_gate(
            Path(args.measures).read_text(encoding="utf-8"),
            [gate_fit.load_embeddings(Path(f)) for f in args.selection],
            [gate_fit.load_embeddings(Path(f)) for f in args.fit_on],
            str(args.fit_on_name),
            Path(args.models_out),
        )
        text = gate.to_json()
        _write(out, text)
        print(f"gate frozen; SHA-256 {sha256_text(text)}")
    elif args.step == "report":
        built = paper_report.build_report(Path(args.config))
        paper_report.write_report(built, out)
        print(f"wrote {out / 'results_tables.md'} and {len(built.figures)} figures")
    elif args.step == "power":
        _write(out, _json(power.power_table(studies=args.studies, resamples=args.resamples)))
    else:
        root = Path(args.root)
        rows = _split_rows(Path(args.split_file))
        features = [shortcut.image_features(load_grayscale(root / image)) for _, image in rows]
        report = shortcut.shortcut_report(features, [label for label, _ in rows])
        _write(out, _json(asdict(report)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
