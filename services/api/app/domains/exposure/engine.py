"""Engine A: relative ambient exposure index, ``exposure-pm25-v1`` (Master Plan Section 5.1).

Pure functions, no I/O (ADR-001). Specification: ``docs/clinical/engine_a_exposure_index_spec.md``.

    E = m_a * sum over hours h of C_h * dt_h

``C_h`` is the validated PM2.5 value for hour ``h`` (ug/m3), ``dt_h`` the hours the activity
overlaps it and ``m_a`` the activity weight. Indices are compared only on the same basis
(pollutant, source, observation or forecast, method version); otherwise the result is "not
comparable", never a silent mix.
"""

from collections.abc import Iterator, Mapping
from datetime import UTC, datetime, timedelta
from types import MappingProxyType
from typing import Final

from app.domains.air.schemas import Pollutant
from app.domains.exposure.schemas import (
    Activity,
    Basis,
    ExposureIndex,
    HourlySeries,
    IndexResult,
    NoIndex,
    NoIndexReason,
    NoRelative,
    NoRelativeReason,
    Option,
    Relative,
    RelativeResult,
    StayIn,
)

# Stored with every index (outdoor_sessions.exposure_method_version). Bump on any change below.
METHOD_VERSION: Final = "exposure-pm25-v1"

# v1 covers PM2.5 only (spec Section 3).
SUPPORTED_POLLUTANT: Final = Pollutant.PM25

# Inhalation-rate ratios to rest: medians across the seven adult age groups of U.S. EPA Exposure
# Factors Handbook Chapter 6, Table 6-2 (spec Section 4). Not clinical thresholds; never tuned.
ACTIVITY_WEIGHTS: Final[Mapping[Activity, float]] = MappingProxyType(
    {
        Activity.REST: 1.0,
        Activity.LIGHT: 2.6,
        Activity.MODERATE: 5.8,
        Activity.VIGOROUS: 10.6,
    }
)

_HOUR: Final = timedelta(hours=1)


def _hours_overlapped(start: datetime, end: datetime) -> Iterator[tuple[datetime, float]]:
    """(UTC hour start, hours of overlap) for every hour that ``[start, end)`` touches."""
    start_utc, end_utc = start.astimezone(UTC), end.astimezone(UTC)
    hour = start_utc.replace(minute=0, second=0, microsecond=0)
    while hour < end_utc:
        overlap = min(end_utc, hour + _HOUR) - max(start_utc, hour)
        yield hour, overlap / _HOUR
        hour += _HOUR


def exposure_index(option: Option, series: HourlySeries) -> IndexResult:
    """The option's exposure index, or why it has none."""
    if series.pollutant is not SUPPORTED_POLLUTANT:
        raise ValueError(f"{METHOD_VERSION} covers {SUPPORTED_POLLUTANT}, not {series.pollutant}")
    if isinstance(option, StayIn):
        return NoIndex(NoIndexReason.INDOOR_NOT_MEASURED)
    total = 0.0
    missing: list[datetime] = []
    for hour, hours in _hours_overlapped(option.start, option.end):
        value = series.values_ug_m3.get(hour)
        if value is None:
            missing.append(hour)
        else:
            total += value * hours
    if missing:
        return NoIndex(NoIndexReason.MISSING_INTERVAL, tuple(missing))
    basis = Basis(series.pollutant, series.data_source_id, series.kind, METHOD_VERSION)
    return ExposureIndex(ACTIVITY_WEIGHTS[option.activity] * total, basis)


def relative_to_planned(option: IndexResult, planned: IndexResult) -> RelativeResult:
    """``100 * E_option / E_planned`` (spec Section 5), or why no number may be shown."""
    if isinstance(planned, NoIndex):
        return NoRelative(NoRelativeReason.PLANNED_HAS_NO_INDEX)
    if isinstance(option, NoIndex):
        return NoRelative(NoRelativeReason.OPTION_HAS_NO_INDEX)
    if option.basis != planned.basis:
        return NoRelative(NoRelativeReason.NOT_COMPARABLE)
    if planned.value == 0:
        return NoRelative(NoRelativeReason.PLANNED_IS_ZERO)
    return Relative(100 * option.value / planned.value)
