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


class NoRelativeReason(StrEnum):
    OPTION_HAS_NO_INDEX = "option_has_no_index"
    PLANNED_HAS_NO_INDEX = "planned_has_no_index"
    PLANNED_IS_ZERO = "planned_is_zero"
    NOT_COMPARABLE = "not_comparable"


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
