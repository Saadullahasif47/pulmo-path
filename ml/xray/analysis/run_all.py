"""Paper 1: every pre-specified analysis in one run, from the checked results and frozen points.

``python -m xray.analysis.cli run-all --incoming ml/results_incoming --frozen ml/results/frozen
--out ml/results/paper1``

It calls the same tested steps one by one (``evaluate``, ``rq1``, ``report``), so nothing here
computes a number of its own; it only names the files:

1. every frozen point (3 backbones x lung crop / full image) on the TBX11K internal test, Shenzhen
   and Montgomery (external sets with the secondary site-recalibrated analysis);
2. RQ1, the confirmatory question: DenseNet-121 lung crop against full image on both external
   sites, with the internal test for the difference-in-differences;
3. the paper's tables and figures (DenseNet-121, the deployed backbone);
4. ``summary.md``, one table of the headline numbers read back from those outputs.

Score files must cover every protocol run, and frozen points every backbone and input; anything
missing stops the run before any output is written, so a partial result is never mistaken for
the full one.
"""

import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Final, Protocol

from xray.analysis.incoming import protocol_runs
from xray.train.protocol import BACKBONES, PRIMARY_BACKBONE

SETS: Final = ("internal_test", "shenzhen", "montgomery")
EXTERNAL: Final = ("shenzhen", "montgomery")
MODES: Final = ("crop", "full")
SET_NAMES: Final = {
    "internal_test": "TBX11K internal test",
    "shenzhen": "Shenzhen",
    "montgomery": "Montgomery",
}


def score_files(incoming: Path, backbone: str, mode: str, dataset: str) -> list[Path]:
    prefix = f"{backbone}-{mode}-"
    runs = [r for r in protocol_runs() if r.startswith(prefix)]
    return [incoming / run / f"{dataset}.npz" for run in runs]


def check_inputs(incoming: Path, frozen: Path) -> None:
    missing = [
        str(path.relative_to(incoming))
        for backbone in BACKBONES
        for mode in MODES
        for dataset in SETS
        for path in score_files(incoming, backbone, mode, dataset)
        if not path.is_file()
    ]
    missing += [
        f"frozen/{backbone}-{mode}.json"
        for backbone in BACKBONES
        for mode in MODES
        if not (frozen / f"{backbone}-{mode}.json").is_file()
    ]
    if missing:
        shown = ", ".join(missing[:5]) + (" ..." if len(missing) > 5 else "")
        raise SystemExit(f"{len(missing)} inputs missing (nothing written): {shown}")


def _relative(path: Path, start: Path) -> str:
    return Path(os.path.relpath(path.resolve(), start.resolve())).as_posix()


def _arms(incoming: Path, backbone: str, dataset: str, base: Path | None) -> dict[str, list[str]]:
    """Per-input score files: relative to ``base`` (the report config reads them so) or, for the
    rq1 config, relative to the working directory (``rq1`` reads them as given); never absolute,
    so no local folder names end up in a committed file."""
    return {
        mode: [
            _relative(p, base if base is not None else Path.cwd())
            for p in score_files(incoming, backbone, mode, dataset)
        ]
        for mode in MODES
    }


class Runner(Protocol):  # the shape of ``xray.analysis.cli.main``
    def __call__(self, argv: Sequence[str] | None = None, /) -> int: ...


def run_all(incoming: Path, frozen: Path, out: Path, run: Runner) -> dict[str, object]:
    """Runs every step through ``run`` (the analysis CLI's ``main``); returns the summary."""
    check_inputs(incoming, frozen)
    evaluations = out / "eval"
    reports = out / "reports"
    for backbone in BACKBONES:
        for mode in MODES:
            point = frozen / f"{backbone}-{mode}.json"
            for dataset in SETS:
                argv = ["evaluate", "--frozen", str(point), "--scores"]
                argv += [str(p) for p in score_files(incoming, backbone, mode, dataset)]
                argv += ["--set-name", dataset]
                argv += ["--recalibrate"] if dataset in EXTERNAL else []
                argv += ["--out", str(evaluations / f"{backbone}-{mode}-{dataset}.json")]
                _check(run(argv), argv)

    out.mkdir(parents=True, exist_ok=True)
    rq1_config = out / "rq1_config.json"
    rq1_config.write_text(
        json.dumps(
            {
                "sites": {d: _arms(incoming, PRIMARY_BACKBONE, d, None) for d in EXTERNAL},
                "internal": _arms(incoming, PRIMARY_BACKBONE, "internal_test", None),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    rq1_out = reports / "rq1.json"
    _check(run(["rq1", "--config", str(rq1_config), "--out", str(rq1_out)]), ["rq1"])

    report_config = out / "report_config.json"
    report_config.write_text(
        json.dumps(
            {
                "frozen": {
                    m: _relative(frozen / f"{PRIMARY_BACKBONE}-{m}.json", out) for m in MODES
                },
                "sets": {d: _arms(incoming, PRIMARY_BACKBONE, d, out) for d in SETS},
                "rq1": _relative(rq1_out, out),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    _check(run(["report", "--config", str(report_config), "--out", str(reports)]), ["report"])

    summary = summarise(evaluations, rq1_out)
    (out / "summary.md").write_text(render_summary(summary), encoding="utf-8", newline="\n")
    return summary


def _check(code: int, argv: Sequence[str]) -> None:
    if code != 0:
        raise SystemExit(f"step failed ({code}): {' '.join(argv[:1])}")


def _get(data: object, *keys: str) -> object:
    for key in keys:
        if not isinstance(data, dict) or key not in data:
            return None
        data = data[key]
    return data


def summarise(evaluations: Path, rq1_file: Path) -> dict[str, object]:
    rows = []
    for backbone in BACKBONES:
        for mode in MODES:
            for dataset in SETS:
                found = json.loads(
                    (evaluations / f"{backbone}-{mode}-{dataset}.json").read_text("utf-8")
                )
                view = _get(found, "views", "any_tb")
                rows.append(
                    {
                        "backbone": backbone,
                        "mode": mode,
                        "set": dataset,
                        "images": _get(view, "images"),
                        "auroc": _get(view, "auroc"),
                        "sensitivity": _get(view, "at_frozen_threshold", "sensitivity"),
                        "specificity": _get(view, "at_frozen_threshold", "specificity"),
                        "ece": _get(view, "ece"),
                        "referral_rate": _get(view, "abstention", "referral_rate"),
                    }
                )
    rq1 = json.loads(rq1_file.read_text("utf-8"))
    return {"rows": rows, "rq1": rq1.get("combined"), "rq1_sites": rq1.get("sites")}


def _num(value: object, digits: int = 3) -> str:
    return f"{value:.{digits}f}" if isinstance(value, int | float) else "n/a"


def _ci(value: object) -> str:
    if not isinstance(value, dict):
        return "n/a"
    return f"{_num(value.get('estimate'))} ({_num(value.get('lower'))}-{_num(value.get('upper'))})"


def render_summary(summary: dict[str, object]) -> str:
    lines = [
        "# Paper 1 results summary (generated by `run-all`)",
        "",
        "Every number is read from the `evaluate` and `rq1` outputs in this folder, at the frozen",
        "operating points (calibration only). Any-TB view; AUROC with its 95% bootstrap CI.",
        "",
        "## RQ1 (confirmatory): lung crop minus full image, DenseNet-121, external sites",
        "",
    ]
    rq1 = summary.get("rq1")
    if isinstance(rq1, dict):
        lines.append(
            f"Combined paired AUROC difference: {_ci(rq1)}; two-sided p = "
            f"{_num(rq1.get('p_value'), 4)}."
        )
    sites = summary.get("rq1_sites")
    if isinstance(sites, dict):
        lines.append("")
        for name, site in sites.items():
            lines.append(f"- {SET_NAMES.get(name, name)}: {_ci(_get(site, 'difference'))}")
    lines += [
        "",
        "## Every model on every test set",
        "",
        "| Backbone | Input | Set | Images | AUROC (95% CI) | Sensitivity | Specificity | ECE "
        "| Referred |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    rows = summary.get("rows")
    for row in rows if isinstance(rows, list) else []:
        lines.append(
            f"| {row['backbone']} | {row['mode']} | {SET_NAMES[row['set']]} | {row['images']} "
            f"| {_ci(row['auroc'])} | {_num(row['sensitivity'])} | {_num(row['specificity'])} "
            f"| {_num(row['ece'])} | {_num(row['referral_rate'])} |"
        )
    return "\n".join(lines) + "\n"
