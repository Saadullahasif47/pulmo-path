"""Paper 1 results tables and figures, regenerated from score files (Section 10.4 VERIFY).

One configuration names the frozen operating points and each set's per-seed score files; every
number comes from the same tested code as ``evaluate`` and ``rq1``, so the paper's tables are the
analysed results, poor ones included. Figures are written as plain SVG (no plotting library):
ROC curves (lung crop and full image), risk-coverage curves and reliability diagrams.

Configuration (paths relative to the configuration file)::

    {
      "frozen": {"crop": "frozen/densenet121-crop.json", "full": "frozen/densenet121-full.json"},
      "sets": {
        "internal_test": {"crop": ["...-13/internal_test.npz", "..."], "full": ["..."]},
        "shenzhen": {"crop": ["..."], "full": ["..."]}
      },
      "rq1": "reports/rq1.json"
    }
"""

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Final

import numpy as np
from numpy.typing import NDArray

from xray.analysis.evaluate import evaluate
from xray.analysis.freeze import FrozenPoint
from xray.analysis.scores import Scores, average_seeds, load_scores
from xray.metrics.classification import ECE_BINS, labels_scores
from xray.uncertainty import calibration, selective

INPUTS: Final = ("crop", "full")
INPUT_NAMES: Final = {"crop": "Lung crop", "full": "Full image"}
# Colour-blind-safe pair, told apart by dash pattern as well.
STYLE: Final = {"crop": ("#0F6F74", ""), "full": ("#B35C00", "6 4")}


# --- curves ---


def roc_points(
    labels: NDArray[np.int8], scores: NDArray[np.float64]
) -> tuple[list[float], list[float]]:
    """(false-positive rates, true-positive rates) from (0, 0) to (1, 1), one step per threshold."""
    y, s = labels_scores(labels, scores)
    order = np.argsort(-s, kind="stable")
    s, y = s[order], y[order]
    last_of_tie = np.r_[np.flatnonzero(np.diff(s)), y.size - 1]
    tp = np.cumsum(y)[last_of_tie]
    fp = (last_of_tie + 1) - tp
    positives, negatives = int(y.sum()), int(y.size - y.sum())
    if positives == 0 or negatives == 0:
        raise ValueError("a ROC curve needs both classes")
    fpr = [0.0, *(fp / negatives).tolist()]
    tpr = [0.0, *(tp / positives).tolist()]
    return fpr, tpr


@dataclass(frozen=True, slots=True)
class ReliabilityBin:
    mean_probability: float
    observed_rate: float
    images: int


def reliability(
    labels: NDArray[np.int8], probabilities: NDArray[np.float64], bins: int = ECE_BINS
) -> list[ReliabilityBin]:
    """The equal-width bins of the ECE (protocol Section 5), empty bins left out."""
    y, p = labels_scores(labels, probabilities)
    index = np.minimum((p * bins).astype(np.int64), bins - 1)
    return [
        ReliabilityBin(
            float(p[index == b].mean()), float(y[index == b].mean()), int((index == b).sum())
        )
        for b in range(bins)
        if (index == b).any()
    ]


# --- SVG ---


@dataclass(frozen=True, slots=True)
class Series:
    name: str
    x: Sequence[float]
    y: Sequence[float]
    colour: str
    dash: str = ""
    markers: bool = False


def _fmt(value: float) -> str:
    return f"{value:.1f}"


def line_chart(
    title: str,
    x_label: str,
    y_label: str,
    series: Sequence[Series],
    *,
    diagonal: bool = False,
    y_max: float = 1.0,
) -> str:
    """A 0-1 by 0-``y_max`` line chart as standalone SVG, with title, description and legend."""
    width, height = 520, 420
    left, right, top, bottom = 64, 16, 40, 56
    plot_w, plot_h = width - left - right, height - top - bottom

    def px(x: float) -> float:
        return left + x * plot_w

    def py(y: float) -> float:
        return top + (1 - y / y_max) * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" font-family="Helvetica, Arial, sans-serif">',
        f"<title>{escape(title)}</title>",
        f"<desc>{escape(title)}: {escape(', '.join(s.name for s in series))}</desc>",
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#FFFFFF"/>',
        f'<text x="{width / 2}" y="24" text-anchor="middle" font-size="15" font-weight="bold">'
        f"{escape(title)}</text>",
    ]
    for i in range(6):
        tick = i / 5
        parts.append(
            f'<line x1="{_fmt(px(tick))}" y1="{top}" x2="{_fmt(px(tick))}" y2="{top + plot_h}" '
            'stroke="#E3E7E8"/>'
        )
        parts.append(
            f'<text x="{_fmt(px(tick))}" y="{top + plot_h + 18}" text-anchor="middle" '
            f'font-size="11">{tick:.1f}</text>'
        )
        y_tick = tick * y_max
        parts.append(
            f'<line x1="{left}" y1="{_fmt(py(y_tick))}" x2="{left + plot_w}" '
            f'y2="{_fmt(py(y_tick))}" stroke="#E3E7E8"/>'
        )
        parts.append(
            f'<text x="{left - 8}" y="{_fmt(py(y_tick) + 4)}" text-anchor="end" '
            f'font-size="11">{y_tick:.2f}</text>'
        )
    parts.append(
        f'<rect x="{left}" y="{top}" width="{plot_w}" height="{plot_h}" '
        'fill="none" stroke="#5B686B"/>'
    )
    if diagonal:
        parts.append(
            f'<line x1="{left}" y1="{_fmt(py(0))}" x2="{_fmt(px(1))}" '
            f'y2="{_fmt(py(min(1.0, y_max)))}" stroke="#9AA8AB" stroke-dasharray="2 4"/>'
        )
    for s in series:
        points = " ".join(
            f"{_fmt(px(x))},{_fmt(py(min(y, y_max)))}" for x, y in zip(s.x, s.y, strict=True)
        )
        dash = f' stroke-dasharray="{s.dash}"' if s.dash else ""
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{s.colour}" stroke-width="2"{dash}/>'
        )
        if s.markers:
            parts.extend(
                f'<circle cx="{_fmt(px(x))}" cy="{_fmt(py(min(y, y_max)))}" r="3" '
                f'fill="{s.colour}"/>'
                for x, y in zip(s.x, s.y, strict=True)
            )
    for i, s in enumerate(series):
        y = top + 16 + i * 18
        dash = f' stroke-dasharray="{s.dash}"' if s.dash else ""
        parts.append(
            f'<line x1="{left + plot_w - 150}" y1="{y}" x2="{left + plot_w - 122}" y2="{y}" '
            f'stroke="{s.colour}" stroke-width="2"{dash}/>'
        )
        parts.append(
            f'<text x="{left + plot_w - 116}" y="{y + 4}" font-size="12">{escape(s.name)}</text>'
        )
    parts.append(
        f'<text x="{left + plot_w / 2}" y="{height - 14}" text-anchor="middle" font-size="12">'
        f"{escape(x_label)}</text>"
    )
    parts.append(
        f'<text x="16" y="{top + plot_h / 2}" text-anchor="middle" font-size="12" '
        f'transform="rotate(-90 16 {top + plot_h / 2})">{escape(y_label)}</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


# --- tables ---


def _get(value: object, *keys: str) -> object:
    for key in keys:
        if not isinstance(value, Mapping):
            return None
        value = value.get(key)
    return value


def _num(value: object, digits: int = 3) -> str:
    return (
        f"{value:.{digits}f}" if isinstance(value, int | float) and math.isfinite(value) else "n/a"
    )


def _pct(value: object) -> str:
    return (
        f"{100 * value:.1f}%" if isinstance(value, int | float) and math.isfinite(value) else "n/a"
    )


def _ci(interval: object) -> str:
    estimate, lower, upper = (_get(interval, k) for k in ("estimate", "lower", "upper"))
    return f"{_num(estimate)} ({_num(lower)}-{_num(upper)})"


def performance_rows(set_name: str, mode: str, result: Mapping[str, object]) -> list[str]:
    views = result.get("views")
    rows: list[str] = []
    if not isinstance(views, Mapping):
        return rows
    for view, metrics in views.items():
        abstention = _get(metrics, "abstention")
        rows.append(
            "| "
            + " | ".join(
                [
                    set_name,
                    INPUT_NAMES.get(mode, mode),
                    str(view),
                    f"{_get(metrics, 'images')} ({_get(metrics, 'positives')} TB)",
                    _ci(_get(metrics, "auroc")),
                    _pct(_get(metrics, "at_frozen_threshold", "sensitivity")),
                    _pct(_get(metrics, "at_frozen_threshold", "specificity")),
                    _pct(_get(metrics, "sensitivity_at_70_specificity")),
                    _pct(_get(metrics, "specificity_at_90_sensitivity")),
                    _num(_get(metrics, "ece")),
                    _num(_get(metrics, "brier")),
                    _pct(_get(abstention, "coverage")),
                    f"{_pct(_get(abstention, 'selective_fnr'))} "
                    f"(UB {_pct(_get(abstention, 'selective_fnr_upper_bound'))})",
                    _num(_get(metrics, "aurc")),
                ]
            )
            + " |"
        )
    return rows


PERFORMANCE_HEADER: Final = (
    "| Set | Input | Labels | Images | AUROC (95% CI) | Sensitivity at frozen threshold | "
    "Specificity at frozen threshold | Sensitivity at 70% specificity | "
    "Specificity at 90% sensitivity | ECE | Brier | Coverage (answered) | "
    "Missed TB among answered (95% upper bound) | AURC |\n"
    "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"
)


def rq1_table(result: Mapping[str, object]) -> str:
    lines = [
        "| Site | Images (TB) | Crop minus full AUROC (95% CI) | Weight |",
        "| --- | --- | --- | --- |",
    ]
    sites = result.get("sites")
    if isinstance(sites, Mapping):
        for name, site in sites.items():
            lines.append(
                f"| {name} | {_get(site, 'images')} ({_get(site, 'positives')}) | "
                f"{_ci(_get(site, 'difference'))} | {_num(_get(site, 'weight'))} |"
            )
    combined = result.get("combined")
    lines.append(
        f"| **Combined (fixed effect)** | | **{_ci(combined)}**, p = "
        f"{_num(_get(combined, 'p_value'), 4)} | 1.000 |"
    )
    did = _get(result, "difference_in_differences", "combined")
    if did is not None:
        lines.append(
            f"| Difference-in-differences (combined) | | {_ci(did)}, p = "
            f"{_num(_get(did, 'p_value'), 4)} | |"
        )
    return "\n".join(lines)


# --- the report ---


@dataclass
class Report:
    markdown: str
    figures: dict[str, str] = field(default_factory=dict)
    results: dict[str, object] = field(default_factory=dict)


def _calibrated(frozen: FrozenPoint, scores: Scores) -> NDArray[np.float64]:
    return calibration.apply_temperature(scores.tb_logits, frozen.temperature)


def _resolve(base: Path, paths: Sequence[str]) -> list[Path]:
    return [p if p.is_absolute() else base / p for p in (Path(x) for x in paths)]


def build_report(config_path: Path) -> Report:
    base = config_path.parent
    config = json.loads(config_path.read_text(encoding="utf-8"))
    frozen = {
        mode: FrozenPoint.from_json((base / path).read_text(encoding="utf-8"))
        for mode, path in config["frozen"].items()
        if mode in INPUTS
    }
    rows: list[str] = []
    figures: dict[str, str] = {}
    results: dict[str, object] = {}
    for set_name, inputs in config["sets"].items():
        roc: list[Series] = []
        coverage: list[Series] = []
        bins: list[Series] = []
        for mode in INPUTS:
            if mode not in inputs or mode not in frozen:
                continue
            scores = average_seeds([load_scores(p) for p in _resolve(base, inputs[mode])])
            result = evaluate(frozen[mode], scores, set_name)
            results[f"{set_name}/{mode}"] = result
            rows.extend(performance_rows(set_name, mode, result))
            p = _calibrated(frozen[mode], scores)
            colour, dash = STYLE[mode]
            fpr, tpr = roc_points(scores.labels, p)
            roc.append(Series(INPUT_NAMES[mode], fpr, tpr, colour, dash))
            curve = selective.risk_coverage(scores.labels, p, frozen[mode].threshold)
            coverage.append(
                Series(
                    INPUT_NAMES[mode], curve.coverage.tolist(), curve.risk.tolist(), colour, dash
                )
            )
            found = reliability(scores.labels, p)
            bins.append(
                Series(
                    INPUT_NAMES[mode],
                    [b.mean_probability for b in found],
                    [b.observed_rate for b in found],
                    colour,
                    dash,
                    markers=True,
                )
            )
        if roc:
            figures[f"roc_{set_name}.svg"] = line_chart(
                f"ROC, {set_name} (any TB)",
                "False-positive rate",
                "Sensitivity",
                roc,
                diagonal=True,
            )
            figures[f"risk_coverage_{set_name}.svg"] = line_chart(
                f"Risk-coverage, {set_name}",
                "Coverage (share answered)",
                "Error among answered",
                coverage,
                y_max=0.5,
            )
            figures[f"reliability_{set_name}.svg"] = line_chart(
                f"Reliability, {set_name}",
                "Mean predicted probability",
                "Observed TB rate",
                bins,
                diagonal=True,
            )
    sections = [
        "# Paper 1 results (generated)",
        "",
        "Generated by `python -m xray.analysis.cli report` from the frozen operating points and "
        "the score files named in the configuration. Do not edit by hand: rerun the command.",
        "",
        "## Performance at the frozen operating point",
        "",
        PERFORMANCE_HEADER,
        *rows,
        "",
        "Missed TB among answered: the false-negative rate among TB images the model answered, "
        "with its one-sided 95% Clopper-Pearson upper bound (Amendment 3 item 4). WHO 2014 triage "
        "profile (sensitivity above 90%, specificity above 70%): a descriptive comparison only.",
    ]
    if config.get("rq1"):
        rq1_result = json.loads((base / config["rq1"]).read_text(encoding="utf-8"))
        results["rq1"] = rq1_result
        sections += [
            "",
            "## RQ1: lung crop minus full image (DenseNet-121, 5 seeds)",
            "",
            rq1_table(rq1_result),
        ]
    if figures:
        sections += [
            "",
            "## Figures",
            "",
            *(f"- [{name}](figures/{name})" for name in sorted(figures)),
        ]
    return Report("\n".join(sections) + "\n", figures, results)


def write_report(report: Report, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    # LF on every platform, so regenerated files are byte-identical wherever they are made.
    (out / "results_tables.md").write_text(report.markdown, encoding="utf-8", newline="\n")
    (out / "results.json").write_text(
        json.dumps(report.results, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    figures = out / "figures"
    figures.mkdir(exist_ok=True)
    for name, svg in report.figures.items():
        (figures / name).write_text(svg, encoding="utf-8", newline="\n")
