"""What a person enters for Engine E, validated before any model sees it."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal

SmokingStatus = Literal["never", "current", "former"]
Sex = Literal["female", "male"]


class Exposure(StrEnum):
    """Exposures the published models do not represent (Section 5.8 item 3; S54)."""

    HOOKAH = "hookah"
    BIOMASS_SMOKE = "biomass_smoke"
    OCCUPATIONAL_DUST = "occupational_dust"


@dataclass(frozen=True, slots=True)
class RiskInputs:
    """All optional except age, sex and smoking status: a model needing a missing one abstains.

    ``education`` uses the six PLCO levels as coded by NCI lcmodels: 1 = less than 12th grade,
    2 = high-school graduate, 3 = post-high-school training without college, 4 = associate
    degree or some college, 5 = bachelor's degree, 6 = graduate school. ``years_quit`` is 0 for a
    current smoker.
    """

    age: float
    sex: Sex
    smoking_status: SmokingStatus
    cigarettes_per_day: float | None = None
    years_smoked: float | None = None
    years_quit: float | None = None
    education: int | None = None
    bmi: float | None = None
    copd: bool | None = None
    personal_cancer_history: bool | None = None
    family_history_lung_cancer: bool | None = None
    asbestos: bool | None = None
    other_exposures: frozenset[Exposure] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if not 0 < self.age < 120:
            raise ValueError("age must be between 0 and 120")
        for name in ("cigarettes_per_day", "years_smoked", "years_quit", "bmi"):
            value = getattr(self, name)
            if value is not None and value < 0:
                raise ValueError(f"{name} cannot be negative")
        if self.education is not None and self.education not in range(1, 7):
            raise ValueError("education must be one of the six PLCO levels (1-6)")
        if self.smoking_status == "current" and self.years_quit not in (None, 0):
            raise ValueError("a current smoker has years_quit 0")
        if self.smoking_status == "former" and self.years_quit == 0:
            raise ValueError("a former smoker has years_quit above 0")
