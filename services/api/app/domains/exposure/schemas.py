"""Inputs and results of Engine A, the relative ambient exposure index (Master Plan Section 5.1).

Specification: ``docs/clinical/engine_a_exposure_index_spec.md`` (method ``exposure-pm25-v1``).
The index compares outdoor options for one person and one plan. It is not an inhaled dose, not a
personal measurement and not a health-risk score (spec Section 1).
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from types import MappingProxyType

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.domains.air.schemas import Pollutant


class Activity(StrEnum):
    """Activity categories mapped to the EPA Exposure Factors Handbook levels (spec Section 4)."""

    REST = "rest"
    LIGHT = "light"
    MODERATE = "moderate"
    VIGOROUS = "vigorous"


class SourceKind(StrEnum):
    OBSERVATION = "observation"
    FORECAST = "forecast"


class NoIndexReason(StrEnum):
    # Some hour of the activity window has no valid value: certainty "abstain" (S8, spec 6).
    MISSING_INTERVAL = "missing_interval"
    # "Stay in": indoor concentrations are not measured, so no zero is claimed (spec 5).
    INDOOR_NOT_MEASURED = "indoor_not_measured"
    # The air data are older than the staleness limit: no personal comparison (S8, S35).
    DATA_STALE = "data_stale"


class NoRelativeReason(StrEnum):
    OPTION_HAS_NO_INDEX = "option_has_no_index"
    PLANNED_HAS_NO_INDEX = "planned_has_no_index"
    PLANNED_IS_ZERO = "planned_is_zero"
    NOT_COMPARABLE = "not_comparable"


class OptionKind(StrEnum):
    PLANNED = "planned"
    LATER = "later"
    SHORTER = "shorter"
    LIGHTER = "lighter"
    STAY_IN = "stay_in"


class Certainty(StrEnum):
    """Certainty states of Section 5.3; "high" and "moderate" need validated limits first."""

    HIGH = "high"
    MODERATE = "moderate"
    LIMITED = "limited"
    ABSTAIN = "abstain"


class CertaintyReason(StrEnum):
    DATA_STALE = "data_stale"
    PLANNED_HAS_NO_INDEX = "planned_has_no_index"
    # No clinician-signed profile or guidance band yet (Engine V, G2): advice is general-population
    # guidance, which the plan marks "limited" (Section 5.1, AQ-002).
    NO_SIGNED_PROFILE = "no_signed_profile"
    # Forecast-error limits are set from the Stage 2 analysis and the Stage 4 replay study (spec 7).
    FORECAST_ERROR_NOT_ASSESSED = "forecast_error_not_assessed"
    # Set by the planner service: no forecast point within AQ_MAX_STATION_KM (spec 7) ...
    NO_DATA_NEARBY = "no_data_nearby"
    # ... or the nearest source sent values in an unexpected unit and is marked suspect (S27).
    SOURCE_SUSPECT = "source_suspect"


class Limitation(StrEnum):
    """What every comparison is not (Section 5.1 item 4); the app words them per language."""

    RELATIVE_NOT_A_DOSE = "relative_comparison_not_a_dose"
    NOT_A_PERSONAL_MEASUREMENT = "not_a_personal_measurement"


def _is_hour_start(moment: datetime) -> bool:
    return moment.minute == 0 and moment.second == 0 and moment.microsecond == 0


def _is_aware(moment: datetime) -> bool:
    return moment.tzinfo is not None and moment.utcoffset() is not None


@dataclass(frozen=True, slots=True)
class HourlySeries:
    """Validated hourly concentrations from one source, keyed by the start of each UTC hour.

    Values come from the ingestion validator (``app.domains.air.engine``), so they are already in
    micrograms per cubic metre; an hour that was rejected is simply absent.
    """

    pollutant: Pollutant
    data_source_id: str
    kind: SourceKind
    values_ug_m3: Mapping[datetime, float]

    def __post_init__(self) -> None:
        if not self.data_source_id:
            raise ValueError("data_source_id is required")
        for hour, value in self.values_ug_m3.items():
            if not _is_aware(hour) or not _is_hour_start(hour.astimezone(UTC)):
                raise ValueError(f"{hour!r} is not the timezone-aware start of a UTC hour")
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{hour.isoformat()}: {value!r} is not a validated concentration")
        object.__setattr__(self, "values_ug_m3", MappingProxyType(dict(self.values_ug_m3)))


@dataclass(frozen=True, slots=True)
class OutdoorOption:
    start: datetime
    duration: timedelta
    activity: Activity

    def __post_init__(self) -> None:
        if not _is_aware(self.start):
            raise ValueError("start must be timezone-aware")
        if self.duration <= timedelta(0):
            raise ValueError("duration must be positive")

    @property
    def end(self) -> datetime:
        return self.start + self.duration


@dataclass(frozen=True, slots=True)
class StayIn:
    """Staying indoors: shown as an option, never with a number."""


type Option = OutdoorOption | StayIn


@dataclass(frozen=True, slots=True)
class Basis:
    """What must match for two indices to be compared (spec Section 3)."""

    pollutant: Pollutant
    data_source_id: str
    kind: SourceKind
    method_version: str


@dataclass(frozen=True, slots=True)
class ExposureIndex:
    value: float
    basis: Basis


@dataclass(frozen=True, slots=True)
class NoIndex:
    reason: NoIndexReason
    missing_hours: tuple[datetime, ...] = field(default=())


type IndexResult = ExposureIndex | NoIndex


@dataclass(frozen=True, slots=True)
class Relative:
    """The option's index as a percentage of the planned option's (planned = 100, spec 5)."""

    value: float


@dataclass(frozen=True, slots=True)
class NoRelative:
    reason: NoRelativeReason


type RelativeResult = Relative | NoRelative


@dataclass(frozen=True, slots=True)
class ComparedOption:
    kind: OptionKind
    option: Option
    index: IndexResult
    relative: RelativeResult


@dataclass(frozen=True, slots=True)
class Comparison:
    """The planned option and its alternatives, in display order; nothing here is "safe"."""

    options: tuple[ComparedOption, ...]
    certainty: Certainty
    reasons: tuple[CertaintyReason, ...]
    data_as_of: datetime
    method_version: str
    planner_version: str


# --- API models (Smog Planner endpoint) ---


class PlanRequest(BaseModel):
    """A planned outdoor activity. The location is rounded to about 100 m and never stored."""

    model_config = ConfigDict(extra="forbid")

    start: AwareDatetime
    duration_min: int = Field(ge=1, le=720)
    activity: Activity
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class OptionOut(BaseModel):
    kind: OptionKind
    start: datetime | None
    duration_min: int | None
    activity: Activity | None
    exposure_index: float | None
    no_index_reason: NoIndexReason | None
    relative_to_planned: float | None
    no_relative_reason: NoRelativeReason | None


class AirSourceOut(BaseModel):
    name: str
    attribution: str | None
    point_name: str | None
    distance_km: float
    model: str
    kind: SourceKind


class GuidanceOut(BaseModel):
    """Published guidance for the planned activity's air (``app.domains.exposure.guidance``).

    ``aqi_category`` comes from the highest hourly forecast during the activity (``basis``), not
    from a 24-hour average; ``sources`` name the publications every code is taken from.
    """

    aqi_category: str
    pm25_ug_m3: float
    basis: str
    sensitive_groups: list[str]
    everyone_else: list[str]
    tips: list[str]
    guidance_version: str
    sources: list[str]


class PlanComparison(BaseModel):
    """Options in display order; none is highlighted or called safe (AQ-001 pending G2)."""

    certainty: Certainty
    certainty_reasons: list[CertaintyReason]
    data_as_of: datetime | None
    source: AirSourceOut | None
    options: list[OptionOut]
    limitations: list[Limitation]
    method_version: str
    planner_version: str
    guidance: GuidanceOut | None = None  # absent when the comparison abstains
