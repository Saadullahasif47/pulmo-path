"""Engine A: relative ambient exposure index, ``exposure-pm25-v1`` (Master Plan Section 5.1).

Pure functions, no I/O (ADR-001). Specification: ``docs/clinical/engine_a_exposure_index_spec.md``.

    E = m_a * sum over hours h of C_h * dt_h

``C_h`` is the validated PM2.5 value for hour ``h`` (ug/m3), ``dt_h`` the hours the activity
overlaps it and ``m_a`` the activity weight. Indices are compared only on the same basis
(pollutant, source, observation or forecast, method version); otherwise the result is "not
comparable", never a silent mix.

``compare_options`` builds the planned option and its alternatives (later, shorter, lighter, stay
in) and scores each one. Which option to highlight for a person is a clinician-set guidance band
(rule AQ-001, pending G2), so nothing is highlighted, ranked as best or called safe here.
"""

from collections.abc import Iterator, Mapping
from datetime import UTC, datetime, timedelta
from types import MappingProxyType
from typing import Final

from app.domains.air.schemas import Pollutant
from app.domains.exposure.schemas import (
    Activity,
    Basis,
    Certainty,
    CertaintyReason,
    ComparedOption,
    Comparison,
    ExposureIndex,
    HourlySeries,
    IndexResult,
    NoIndex,
    NoIndexReason,
    NoRelative,
    NoRelativeReason,
    Option,
    OptionKind,
    OutdoorOption,
    Relative,
    RelativeResult,
    SourceKind,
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

# Stored with every comparison. Bump when the set of alternatives below changes.
PLANNER_VERSION: Final = "planner-options-v1"

# "Shorter" keeps the start and activity and halves the duration (whole minutes). A display choice
# for comparing options, not a clinical limit; the replay study reports how rankings depend on it.
SHORTER_FRACTION: Final = 0.5

_INTENSITY: Final = (Activity.REST, Activity.LIGHT, Activity.MODERATE, Activity.VIGOROUS)
_HOUR: Final = timedelta(hours=1)
_MINUTE: Final = timedelta(minutes=1)


def _hours_overlapped(start: datetime, end: datetime) -> Iterator[tuple[datetime, float]]:
    """(UTC hour start, hours of overlap) for every hour that ``[start, end)`` touches."""
    start_utc, end_utc = start.astimezone(UTC), end.astimezone(UTC)
    hour = start_utc.replace(minute=0, second=0, microsecond=0)
    while hour < end_utc:
        overlap = min(end_utc, hour + _HOUR) - max(start_utc, hour)
        yield hour, overlap / _HOUR
        hour += _HOUR


def exposure_index(
    option: Option,
    series: HourlySeries,
    weights: Mapping[Activity, float] = ACTIVITY_WEIGHTS,
) -> IndexResult:
    """The option's exposure index, or why it has none.

    ``weights`` other than ``ACTIVITY_WEIGHTS`` are for the sensitivity analysis only (spec
    Section 8); the app always uses the method's own weights.
    """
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
    return ExposureIndex(weights[option.activity] * total, basis)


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


def alternatives(planned: OutdoorOption, series: HourlySeries) -> list[tuple[OptionKind, Option]]:
    """The planned option and its alternatives, in display order (spec Section 11)."""
    options: list[tuple[OptionKind, Option]] = [(OptionKind.PLANNED, planned)]
    if series.values_ug_m3:
        data_end = max(series.values_ug_m3) + _HOUR
        start = planned.start + _HOUR
        while start + planned.duration <= data_end:
            options.append(
                (OptionKind.LATER, OutdoorOption(start, planned.duration, planned.activity))
            )
            start += _HOUR
    shorter = (planned.duration * SHORTER_FRACTION) // _MINUTE * _MINUTE
    if shorter >= _MINUTE:
        options.append(
            (OptionKind.SHORTER, OutdoorOption(planned.start, shorter, planned.activity))
        )
    for activity in reversed(_INTENSITY[: _INTENSITY.index(planned.activity)]):  # nearest first
        options.append(
            (OptionKind.LIGHTER, OutdoorOption(planned.start, planned.duration, activity))
        )
    options.append((OptionKind.STAY_IN, StayIn()))
    return options


def compare_options(
    planned: OutdoorOption,
    series: HourlySeries,
    *,
    now: datetime,
    data_as_of: datetime,
    stale_after: timedelta,
) -> Comparison:
    """Score the planned option and its alternatives on one series (one basis), with certainty.

    ``data_as_of`` is when the series was last updated (latest observation or forecast run).
    Data older than ``stale_after`` give no personal comparison at all (S8, S35).
    """
    if stale_after <= timedelta(0):
        raise ValueError("stale_after must be positive")
    stale = now - data_as_of > stale_after
    scored: list[tuple[OptionKind, Option, IndexResult]] = []
    for kind, option in alternatives(planned, series):
        index = exposure_index(option, series)
        if stale and isinstance(index, ExposureIndex):
            index = NoIndex(NoIndexReason.DATA_STALE)
        scored.append((kind, option, index))
    planned_index = scored[0][2]
    options = tuple(
        ComparedOption(kind, option, index, relative_to_planned(index, planned_index))
        for kind, option, index in scored
    )
    reasons: list[CertaintyReason] = []
    if stale:
        reasons.append(CertaintyReason.DATA_STALE)
    elif isinstance(planned_index, NoIndex):
        reasons.append(CertaintyReason.PLANNED_HAS_NO_INDEX)
    certainty = Certainty.ABSTAIN if reasons else Certainty.LIMITED
    if not reasons:
        reasons += [CertaintyReason.NO_SIGNED_PROFILE]
        if series.kind is SourceKind.FORECAST:
            reasons.append(CertaintyReason.FORECAST_ERROR_NOT_ASSESSED)
    return Comparison(
        options=options,
        certainty=certainty,
        reasons=tuple(reasons),
        data_as_of=data_as_of,
        method_version=METHOD_VERSION,
        planner_version=PLANNER_VERSION,
    )
