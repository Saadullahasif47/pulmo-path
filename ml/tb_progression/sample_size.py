"""Study 6 sample-size planning from the data dictionary (Engine T; protocol only, no model).

``python -m tb_progression.sample_size --dictionary``
``ml/tb_progression/data_dictionary/study6_data_dictionary_v0.csv``

The number of candidate model parameters is read from the dictionary (``role`` =
``candidate_predictor``; a categorical variable with *k* model levels counts *k* - 1). For each
cumulative incidence on the grid, the Riley et al. (BMJ 2020) minimum sample size for a
binary-outcome prediction model is computed with the same function as the AAMOS-00 audit
(``risk.aamos_audit.riley_sample_size``).

The grid is **hypothetical**: Study 6 is sized only after the expected incidence among household
contacts within the pre-set horizon is taken from a cited source (protocol Section 7). No figure
here is a claim about TB in Pakistan.
"""

import argparse
import csv
import io
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from risk.aamos_audit import R2_SHARE_OF_MAX, SampleSize, riley_sample_size

PLANNING_GRID: Final = (0.01, 0.02, 0.03, 0.05)  # hypothetical cumulative incidences
REQUIRED_COLUMNS: Final = frozenset({"variable", "role", "parameters", "status"})


def candidate_parameters(dictionary_text: str) -> tuple[int, list[str]]:
    """(total parameters, the candidate predictors whose definition is still pending)."""
    rows = list(csv.DictReader(io.StringIO(dictionary_text)))
    if not rows or not set(rows[0]) >= REQUIRED_COLUMNS:
        raise ValueError(f"the data dictionary needs the columns {sorted(REQUIRED_COLUMNS)}")
    total, pending = 0, []
    names = [r["variable"] for r in rows]
    if len(set(names)) != len(names):
        raise ValueError("variable names must be unique")
    for row in rows:
        parameters = int(row["parameters"])
        if row["role"] != "candidate_predictor":
            if parameters:
                raise ValueError(f"{row['variable']}: only candidate predictors have parameters")
            continue
        if parameters < 1:
            raise ValueError(f"{row['variable']}: a candidate predictor has at least 1 parameter")
        total += parameters
        if row["status"] != "defined":
            pending.append(row["variable"])
    return total, pending


def planning_table(parameters: int, grid: Sequence[float] = PLANNING_GRID) -> list[SampleSize]:
    return [riley_sample_size(incidence, parameters) for incidence in grid]


def render(parameters: int, pending: Sequence[str], sizes: Sequence[SampleSize]) -> str:
    lines = [
        "# Study 6 sample-size planning grid (hypothetical incidences)",
        "",
        f"Candidate parameters from the data dictionary: **{parameters}**"
        + (f" (definition pending for: {', '.join(pending)})." if pending else "."),
        f"Anticipated Cox-Snell R-squared: {R2_SHARE_OF_MAX:.0%} of its maximum (Riley et al. "
        "2020 conservative default). These incidences are a planning grid, not estimates: the "
        "study is sized from a cited incidence (protocol Section 7).",
        "",
        "| Cumulative incidence (hypothetical) | Contacts needed | Events needed "
        "| Governing criterion |",
        "| --- | --- | --- | --- |",
    ]
    for s in sizes:
        criteria = {
            "shrinkage": s.n_shrinkage,
            "optimism": s.n_optimism,
            "intercept": s.n_intercept,
        }
        governing = max(criteria, key=lambda k: criteria[k])
        lines.append(
            f"| {s.prevalence:.0%} | {s.required_n:,} | {s.required_events:,} | {governing} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tb_progression.sample_size", description=__doc__)
    parser.add_argument("--dictionary", required=True)
    parser.add_argument("--out", help="write the table here instead of printing it")
    args = parser.parse_args(argv)
    parameters, pending = candidate_parameters(Path(args.dictionary).read_text(encoding="utf-8"))
    text = render(parameters, pending, planning_table(parameters))
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
