"""Engine E: reference verification, the applicability layer and the locks (Section 5.8)."""

import csv
import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

from lungcancer_risk import bach, plcom2012
from lungcancer_risk.inputs import Exposure, RiskInputs
from lungcancer_risk.registry import CARDS, Applicability, ModelId, estimate

CASES = Path(__file__).resolve().parents[1] / "lungcancer_risk" / "test_cases"

FORMER = RiskInputs(
    age=62,
    sex="male",
    smoking_status="former",
    cigarettes_per_day=20,
    years_smoked=30,
    years_quit=5,
    education=4,
    bmi=27,
    copd=False,
    personal_cancer_history=False,
    family_history_lung_cancer=False,
    asbestos=False,
)


# --- PLCOm2012 against the reference implementation ---


def test_plcom2012_reproduces_the_reference_example_to_4_decimals() -> None:
    reference = json.loads((CASES / "plcom2012_reference.json").read_text(encoding="utf-8"))
    for case in reference["cases"]:
        given = case["inputs"]
        inputs = plcom2012.PlcoInputs(
            age=given["age"],
            education=given["education"],
            bmi=given["bmi"],
            copd=bool(given["copd"]),
            personal_cancer_history=bool(given["cancer_hist"]),
            family_history_lung_cancer=bool(given["family_hist_lung_cancer"]),
            current_smoker=bool(given["smoking_status"]),
            cigarettes_per_day=given["smoking_intensity"],
            years_smoked=given["duration_smoking"],
            years_quit=given["smoking_quit_time"],
        )
        offset = plcom2012.RACE_OFFSETS[given["race"]]

        probability = plcom2012.six_year_probability(inputs, plcom2012.PLCOM2012_RACE, offset)

        assert round(probability, 4) == round(case["expected_prob"], 4)
        assert probability == pytest.approx(case["expected_prob"], abs=5e-9)


def test_plcom2012_needs_a_positive_intensity() -> None:
    inputs = plcom2012.PlcoInputs(62, 4, 27, False, False, False, False, 0, 27, 10)
    with pytest.raises(ValueError, match="intensity"):
        plcom2012.linear_predictor(inputs, plcom2012.PLCOM2012_RACE)


def test_the_no_race_coefficients_are_not_invented() -> None:
    assert plcom2012.PLCOM2012_NORACE is None
    assert CARDS[ModelId.PLCOM2012_NORACE].verified is False


# --- Bach 2003 port ---


def _bach_case(row: dict[str, str]) -> bach.BachInputs:
    return bach.BachInputs(
        female=row["female"] == "1",
        age=float(row["age"]),
        cigarettes_per_day=float(row["cpd"]),
        years_smoked=float(row["smkyears"]),
        years_quit=float(row["qtyears"]),
        asbestos=row["asb"] == "1",
    )


def _bach_cases() -> list[dict[str, str]]:
    with (CASES / "bach_reference_cases.csv").open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_bach_matches_the_reference_outputs_or_stays_locked() -> None:
    outputs = CASES / "bach_reference_outputs.csv"
    if not outputs.exists():
        # Section 5.8 item 2: no number before the port reproduces the reference to 4 decimals.
        assert CARDS[ModelId.BACH_2003].verified is False
        assert CARDS[ModelId.BACH_2003].lock_reason == "reference_outputs_pending"
        return
    with outputs.open(encoding="utf-8") as handle:
        expected = {row["id"]: float(row["risk_10y"]) for row in csv.DictReader(handle)}
    for row in _bach_cases():
        assert round(bach.ten_year_risk(_bach_case(row)), 4) == round(expected[row["id"]], 4)


def test_bach_port_gives_probabilities_that_rise_with_smoking() -> None:
    risks = [bach.ten_year_risk(_bach_case(row)) for row in _bach_cases()]
    assert all(0 < risk < 1 for risk in risks)
    light = bach.BachInputs(False, 60, 10, 30, 0, False)
    heavy = replace(light, cigarettes_per_day=40)
    quit_long_ago = replace(light, years_quit=15)
    assert bach.ten_year_risk(heavy) > bach.ten_year_risk(light)
    assert bach.ten_year_risk(quit_long_ago) < bach.ten_year_risk(light)


def test_bach_follows_the_reference_spline_switches() -> None:
    # Reference quirk kept: the age term (age - 53.459001)^3 is switched on by age > 53,
    # so at 53.2 it contributes a small negative cube.
    row = bach._row(False, False, 53.2, 0, 30, 20)
    assert row[4] == pytest.approx((53.2 - 53.459001) ** 3)
    assert row[8] == 0.0 and bach._row(False, False, 60, 2.0, 30, 20)[8] == 8.0
    assert math.isclose(bach._row(False, False, 60, 0, 30, 15)[16], 0.0)


# --- applicability layer and locks ---


@pytest.mark.parametrize("model_id", list(ModelId))
def test_never_smokers_get_no_score(model_id: ModelId) -> None:
    never = RiskInputs(age=60, sex="female", smoking_status="never")

    result = estimate(model_id, never)

    assert result.applicability is Applicability.NOT_APPLICABLE_NEVER_SMOKER  # S52
    assert result.probability is None and result.locked_reason is None


def test_outside_the_population_age_range_gets_no_score() -> None:
    result = estimate(ModelId.PLCOM2012_NORACE, replace(FORMER, age=45))

    assert result.applicability is Applicability.NOT_APPLICABLE_AGE
    assert result.probability is None


def test_missing_inputs_are_named_and_get_no_score() -> None:
    result = estimate(ModelId.PLCOM2012_NORACE, replace(FORMER, bmi=None, education=None))

    assert result.applicability is Applicability.MISSING_INPUTS
    assert result.missing == ("education", "bmi")
    assert result.probability is None


def test_a_model_without_its_source_age_range_cannot_be_applied() -> None:
    result = estimate(ModelId.BACH_2003, FORMER)

    assert result.applicability is Applicability.MISSING_INPUTS
    assert result.missing == ("model_age_range",)


def test_an_applicable_person_gets_no_number_from_an_unverified_model() -> None:
    result = estimate(ModelId.PLCOM2012_NORACE, FORMER)

    assert result.applicability is Applicability.APPLICABLE
    assert result.probability is None
    assert result.locked_reason == "coefficients_pending"
    assert result.horizon_years == 6


@pytest.mark.safety_case("S54")
def test_exposures_the_models_do_not_capture_are_always_flagged() -> None:
    hookah = replace(FORMER, other_exposures=frozenset({Exposure.HOOKAH, Exposure.BIOMASS_SMOKE}))

    result = estimate(ModelId.BACH_2003, hookah)

    assert result.not_captured == (Exposure.BIOMASS_SMOKE, Exposure.HOOKAH)


def test_a_verified_model_gives_its_probability() -> None:
    cards = {
        **CARDS,
        ModelId.BACH_2003: replace(CARDS[ModelId.BACH_2003], verified=True, age_range=(50, 75)),
    }

    result = estimate(ModelId.BACH_2003, FORMER, cards)

    expected = bach.ten_year_risk(bach.BachInputs(False, 62, 20, 30, 5, False))
    assert result.probability == pytest.approx(expected)
    assert result.locked_reason is None and result.horizon_years == 10


def test_the_no_race_model_refuses_to_compute_without_coefficients() -> None:
    cards = {
        **CARDS,
        ModelId.PLCOM2012_NORACE: replace(CARDS[ModelId.PLCOM2012_NORACE], verified=True),
    }
    with pytest.raises(RuntimeError, match="coefficients"):
        estimate(ModelId.PLCOM2012_NORACE, FORMER, cards)


@pytest.mark.parametrize(
    "changes",
    [
        {"age": 0},
        {"cigarettes_per_day": -1},
        {"education": 7},
        {"smoking_status": "current", "years_quit": 3},
        {"smoking_status": "former", "years_quit": 0},
    ],
)
def test_inputs_are_validated(changes: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        replace(FORMER, **changes)  # type: ignore[arg-type]  # deliberately invalid values
