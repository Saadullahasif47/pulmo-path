"""Engine E models, their applicability layer and their verification status (Section 5.8).

A model gives a probability only when (1) the person is in its population with every input it
needs, and (2) its implementation is verified against a reference example to 4 decimal places.
Otherwise the result says why there is no number. Display bands are not produced here: their
cut-points must come from published programme thresholds for each model (pending), and the
wording around them (S52-S54) belongs to the app's templates.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from lungcancer_risk import bach, plcom2012
from lungcancer_risk.inputs import Exposure, RiskInputs


class ModelId(StrEnum):
    PLCOM2012_NORACE = "plcom2012_norace"
    BACH_2003 = "bach_2003"


class Applicability(StrEnum):
    """The values of ``research.risk_estimates.applicability``."""

    APPLICABLE = "applicable"
    NOT_APPLICABLE_NEVER_SMOKER = "not_applicable_never_smoker"
    NOT_APPLICABLE_AGE = "not_applicable_age"
    MISSING_INPUTS = "missing_inputs"


@dataclass(frozen=True, slots=True)
class ModelCard:
    model_id: ModelId
    horizon_years: int
    # The development population's age range, or None until it is taken from the source.
    age_range: tuple[float, float] | None
    required: tuple[str, ...]
    verified: bool
    lock_reason: str | None
    source: str


CARDS: Final[dict[ModelId, ModelCard]] = {
    ModelId.PLCOM2012_NORACE: ModelCard(
        model_id=ModelId.PLCOM2012_NORACE,
        horizon_years=6,
        age_range=(55, 74),  # PLCO trial enrolment ages (Tammemagi et al., NEJM 2013)
        required=(
            "education",
            "bmi",
            "copd",
            "personal_cancer_history",
            "family_history_lung_cancer",
            "cigarettes_per_day",
            "years_smoked",
            "years_quit",
        ),
        verified=False,
        lock_reason="coefficients_pending",  # Pasquinelli et al., J Thorac Oncol 2020
        source="resplab/PLCOm2012 R/plcom2012.R (formula); no-race coefficients pending",
    ),
    ModelId.BACH_2003: ModelCard(
        model_id=ModelId.BACH_2003,
        horizon_years=10,
        age_range=None,  # CARET population range: to be taken from Bach et al. 2003
        required=("cigarettes_per_day", "years_smoked", "years_quit", "asbestos"),
        verified=False,
        lock_reason="reference_outputs_pending",
        source="NCI lcmodels risk.bach.10 (marskar/lcmodels R/lcmodels.R, GPL-2)",
    ),
}


@dataclass(frozen=True, slots=True)
class Estimate:
    model_id: ModelId
    applicability: Applicability
    probability: float | None
    horizon_years: int
    # Shown with any result: exposures this model does not represent (S54).
    not_captured: tuple[Exposure, ...]
    # Why an applicable person still gets no number: the model is not verified yet.
    locked_reason: str | None
    missing: tuple[str, ...] = ()


def applicability(card: ModelCard, inputs: RiskInputs) -> tuple[Applicability, tuple[str, ...]]:
    """The layer that runs before any model (Section 5.8 item 3)."""
    if inputs.smoking_status == "never":
        return Applicability.NOT_APPLICABLE_NEVER_SMOKER, ()  # S52
    missing = tuple(name for name in card.required if getattr(inputs, name) is None)
    if card.age_range is None:
        missing += ("model_age_range",)
    if missing:
        return Applicability.MISSING_INPUTS, missing
    assert card.age_range is not None
    low, high = card.age_range
    if not low <= inputs.age <= high:
        return Applicability.NOT_APPLICABLE_AGE, ()
    return Applicability.APPLICABLE, ()


def _plcom_norace(inputs: RiskInputs) -> float:
    coefficients = plcom2012.PLCOM2012_NORACE
    if coefficients is None:
        raise RuntimeError("PLCOm2012noRace coefficients are not available")
    assert inputs.education is not None and inputs.bmi is not None
    assert inputs.cigarettes_per_day is not None and inputs.years_smoked is not None
    assert inputs.years_quit is not None
    return plcom2012.six_year_probability(
        plcom2012.PlcoInputs(
            age=inputs.age,
            education=inputs.education,
            bmi=inputs.bmi,
            copd=bool(inputs.copd),
            personal_cancer_history=bool(inputs.personal_cancer_history),
            family_history_lung_cancer=bool(inputs.family_history_lung_cancer),
            current_smoker=inputs.smoking_status == "current",
            cigarettes_per_day=inputs.cigarettes_per_day,
            years_smoked=inputs.years_smoked,
            years_quit=inputs.years_quit,
        ),
        coefficients,
    )


def _bach(inputs: RiskInputs) -> float:
    assert inputs.cigarettes_per_day is not None and inputs.years_smoked is not None
    assert inputs.years_quit is not None and inputs.asbestos is not None
    return bach.ten_year_risk(
        bach.BachInputs(
            female=inputs.sex == "female",
            age=inputs.age,
            cigarettes_per_day=inputs.cigarettes_per_day,
            years_smoked=inputs.years_smoked,
            years_quit=inputs.years_quit,
            asbestos=inputs.asbestos,
        )
    )


_COMPUTE: Final[dict[ModelId, Callable[[RiskInputs], float]]] = {
    ModelId.PLCOM2012_NORACE: _plcom_norace,
    ModelId.BACH_2003: _bach,
}


def estimate(
    model_id: ModelId, inputs: RiskInputs, cards: dict[ModelId, ModelCard] = CARDS
) -> Estimate:
    card = cards[model_id]
    state, missing = applicability(card, inputs)
    not_captured = tuple(sorted(inputs.other_exposures))
    locked = None if card.verified else card.lock_reason
    probability = None
    if state is Applicability.APPLICABLE and card.verified:
        probability = _COMPUTE[model_id](inputs)
    return Estimate(
        model_id=model_id,
        applicability=state,
        probability=probability,
        horizon_years=card.horizon_years,
        not_captured=not_captured,
        locked_reason=locked if state is Applicability.APPLICABLE else None,
        missing=missing,
    )
