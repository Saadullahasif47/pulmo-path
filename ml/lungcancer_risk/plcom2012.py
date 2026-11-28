"""PLCOm2012 (Tammemagi et al., N Engl J Med 2013;368:728-736): 6-year lung-cancer probability.

Coefficients and input coding are copied from the open R reference implementation the plan names
(resplab/PLCOm2012, ``R/plcom2012.R``, GPL-3; read 2026-11-28), whose documented example this
module reproduces (``test_cases/plcom2012_reference.json``).

The plan's model is PLCOm2012noRace, a re-parameterisation without race (Pasquinelli,
Tammemagi et al., J Thorac Oncol 2020). Its coefficients are not in the reference code and could
not be read from the publisher or Brock University, so ``PLCOM2012_NORACE`` is ``None`` and the
registry keeps that model locked. The race-specific version here verifies the shared formula; it
is not offered to anyone (the plan chose the no-race model).
"""

import math
from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class Plcom2012Coefficients:
    intercept: float
    age: float  # per year, centred at 62
    education: float  # per level, centred at 4
    bmi: float  # per kg/m2, centred at 27
    copd: float
    personal_cancer_history: float
    family_history_lung_cancer: float
    current_smoker: float
    intensity: float  # on 1 / (cigarettes per day / 10), centred at 0.4021541613
    duration: float  # per year smoked, centred at 27
    years_quit: float  # per year since quitting, centred at 10


@dataclass(frozen=True, slots=True)
class PlcoInputs:
    age: float
    education: int
    bmi: float
    copd: bool
    personal_cancer_history: bool
    family_history_lung_cancer: bool
    current_smoker: bool
    cigarettes_per_day: float
    years_smoked: float
    years_quit: float  # 0 for a current smoker


# resplab/PLCOm2012 R/plcom2012.R, the shared linear predictor (White reference group).
PLCOM2012_RACE: Final = Plcom2012Coefficients(
    intercept=-4.532506,
    age=0.0778868,
    education=-0.0812744,
    bmi=-0.0274194,
    copd=0.3553063,
    personal_cancer_history=0.4589971,
    family_history_lung_cancer=0.587185,
    current_smoker=0.2597431,
    intensity=-1.822606,
    duration=0.0317321,
    years_quit=-0.0308572,
)

# Offsets added to the linear predictor in the same reference code (White = 0).
RACE_OFFSETS: Final = {
    "white": 0.0,
    "black": 0.3944778,
    "hispanic": -0.7434744,
    "asian": -0.466585,
    "pacific_islander": 1.027152,
}

# PLCOm2012noRace (Pasquinelli et al. 2020): pending its published coefficients.
PLCOM2012_NORACE: Final[Plcom2012Coefficients | None] = None


def linear_predictor(
    inputs: PlcoInputs, coefficients: Plcom2012Coefficients, offset: float = 0.0
) -> float:
    if inputs.cigarettes_per_day <= 0:
        raise ValueError("PLCOm2012 needs a positive smoking intensity")
    c = coefficients
    return (
        c.age * (inputs.age - 62)
        + c.education * (inputs.education - 4)
        + c.bmi * (inputs.bmi - 27)
        + c.copd * inputs.copd
        + c.personal_cancer_history * inputs.personal_cancer_history
        + c.family_history_lung_cancer * inputs.family_history_lung_cancer
        + c.current_smoker * inputs.current_smoker
        + c.intensity * ((inputs.cigarettes_per_day / 10) ** -1 - 0.4021541613)
        + c.duration * (inputs.years_smoked - 27)
        + c.years_quit * (inputs.years_quit - 10)
        + c.intercept
        + offset
    )


def six_year_probability(
    inputs: PlcoInputs, coefficients: Plcom2012Coefficients, offset: float = 0.0
) -> float:
    """``exp(lp) / (1 + exp(lp))``, as in the reference code."""
    lp = linear_predictor(inputs, coefficients, offset)
    return 1 / (1 + math.exp(-lp))
