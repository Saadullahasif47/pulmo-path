"""Engine T (Study 6): the data dictionary and the sample-size planning grid. No model."""

import csv
from pathlib import Path

import pytest

from risk.aamos_audit import riley_sample_size
from tb_progression import sample_size

ML = Path(__file__).resolve().parents[1]
DICTIONARY = ML / "tb_progression" / "data_dictionary" / "study6_data_dictionary_v0.csv"
GRID = ML / "tb_progression" / "protocol" / "sample_size_grid.md"
PLAN_PREDICTORS = {
    "age_years",
    "sex",
    "relationship_to_index",
    "shares_sleeping_room",
    "daily_hours_with_index",
    "index_bacteriological_status",
    "prior_tb",
    "smoking",
    "bmi",
    "diabetes",
    "hiv_status",
    "infection_test",
    "engine_x_score",
}


def test_the_dictionary_holds_the_plans_predictors_and_a_defined_outcome() -> None:
    rows = list(csv.DictReader(DICTIONARY.read_text(encoding="utf-8").splitlines()))
    by_name = {r["variable"]: r for r in rows}
    assert {r["variable"] for r in rows if r["role"] == "candidate_predictor"} == PLAN_PREDICTORS
    assert by_name["incident_tb"]["role"] == "outcome"
    assert by_name["incident_tb"]["status"] == "defined"
    assert by_name["outcome_horizon_months"]["status"] == "pending"  # never invented
    for row in rows:
        if row["type"] == "categorical":
            levels = [v.strip() for v in row["allowed_values"].split(";")]
            assert len(levels) >= 2, row["variable"]


def test_the_committed_grid_is_regenerated_from_the_dictionary() -> None:
    parameters, pending = sample_size.candidate_parameters(DICTIONARY.read_text("utf-8"))
    assert parameters == 20 and "smoking" in pending
    expected = sample_size.render(parameters, pending, sample_size.planning_table(parameters))
    assert GRID.read_text(encoding="utf-8") == expected


def test_the_grid_uses_the_riley_criteria() -> None:
    sizes = sample_size.planning_table(20, (0.02,))
    assert sizes == [riley_sample_size(0.02, 20)]
    assert sizes[0].required_events == pytest.approx(sizes[0].required_n * 0.02, abs=1)


def test_a_malformed_dictionary_is_refused(tmp_path: Path) -> None:
    head = "variable,role,parameters,status\n"
    cases = {
        "needs the columns": "variable,role\nx,candidate_predictor\n",
        "unique": head + "x,candidate_predictor,1,defined\nx,candidate_predictor,1,defined\n",
        "only candidate predictors": head + "x,outcome,1,defined\n",
        "at least 1 parameter": head + "x,candidate_predictor,0,defined\n",
    }
    for message, text in cases.items():
        with pytest.raises(ValueError, match=message):
            sample_size.candidate_parameters(text)


def test_the_command_prints_or_writes_the_grid(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sample_size.main(["--dictionary", str(DICTIONARY)]) == 0
    printed = capsys.readouterr().out
    assert "hypothetical" in printed and "| 2% |" in printed
    out = tmp_path / "grid.md"
    assert sample_size.main(["--dictionary", str(DICTIONARY), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == printed
