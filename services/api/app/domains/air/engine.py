"""Ingestion validator for air-quality values: pure functions, no I/O (ADR-001).

Every value is either converted to canonical units and accepted, or rejected with a reason
(Master Plan Section 12, S26, S27, S28). Nothing is silently changed or guessed.
"""

import math
from collections.abc import Mapping
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Final

from app.domains.air.schemas import (
    ForecastRejection,
    Pollutant,
    RawForecast,
    RawObservation,
    Rejection,
    RejectionReason,
    ValidatedForecast,
    ValidatedObservation,
)

# Stored with every accepted value (aq_observations.validator_version). Bump on any rule change.
VALIDATOR_VERSION: Final = "aq-validator-0.1.0"

# Canonical unit for particulate matter: micrograms per cubic metre.
CANONICAL_UNIT: Final = "\u00b5g/m\u00b3"

# PROVISIONAL physical-plausibility guards in ug/m3, not clinical thresholds. Values above them
# are treated as instrument or transmission errors. To be reviewed in the Stage 2 forecast-error
# analysis; any change bumps VALIDATOR_VERSION.
MAX_PLAUSIBLE_UG_M3: Final[Mapping[Pollutant, float]] = MappingProxyType(
    {Pollutant.PM25: 2000.0, Pollutant.PM10: 5000.0}
)

# Allowed difference between a source clock and ours before a timestamp counts as "in the
# future" (S26: clock skew is flagged, never trusted).
MAX_CLOCK_SKEW: Final = timedelta(minutes=5)

_MICRO_SIGN: Final = "\u00b5"
_GREEK_MU: Final = "\u03bc"
_SUPERSCRIPT_THREE: Final = "\u00b3"


def normalise_unit(unit: str) -> str:
    """Normalise spellings of micrograms per cubic metre (micro sign or Greek mu) to ug/m3."""
    return (
        unit.strip()
        .casefold()
        .replace(_MICRO_SIGN, "u")
        .replace(_GREEK_MU, "u")
        .replace(_SUPERSCRIPT_THREE, "3")
        .replace(" ", "")
    )


_CANONICAL_NORMALISED: Final = normalise_unit(CANONICAL_UNIT)


def validate_observation(raw: RawObservation, now: datetime) -> ValidatedObservation | Rejection:
    """Accept ``raw`` in canonical units, or reject it with the first rule it breaks."""
    reason = _rejection_reason(raw, now)
    if reason is not None:
        return Rejection(raw.source_station_id, raw.observed_at, raw.pollutant, reason)
    assert raw.value is not None  # guaranteed by _rejection_reason
    return ValidatedObservation(
        source_station_id=raw.source_station_id,
        observed_at=raw.observed_at,
        pollutant=raw.pollutant,
        value_ug_m3=raw.value,
        source_unit_raw=raw.unit,
        validator_version=VALIDATOR_VERSION,
    )


def _is_naive(moment: datetime) -> bool:
    return moment.tzinfo is None or moment.utcoffset() is None


def _value_rejection(
    value: float | None, unit: str, pollutant: Pollutant
) -> RejectionReason | None:
    if value is None or not math.isfinite(value):
        return RejectionReason.MISSING_VALUE
    if normalise_unit(unit) != _CANONICAL_NORMALISED:
        return RejectionReason.UNIT_NOT_CANONICAL
    if value < 0:
        return RejectionReason.NEGATIVE_VALUE
    if value > MAX_PLAUSIBLE_UG_M3[pollutant]:
        return RejectionReason.IMPLAUSIBLE_VALUE
    return None


def _rejection_reason(raw: RawObservation, now: datetime) -> RejectionReason | None:
    if _is_naive(raw.observed_at):
        return RejectionReason.NAIVE_TIMESTAMP
    if raw.observed_at > now + MAX_CLOCK_SKEW:
        return RejectionReason.FUTURE_TIMESTAMP
    return _value_rejection(raw.value, raw.unit, raw.pollutant)


def validate_forecast(raw: RawForecast, now: datetime) -> ValidatedForecast | ForecastRejection:
    """The same value rules as observations; ``valid_at`` may be in the future, the run may not."""
    reason: RejectionReason | None
    if _is_naive(raw.issued_at) or _is_naive(raw.valid_at):
        reason = RejectionReason.NAIVE_TIMESTAMP
    elif raw.issued_at > now + MAX_CLOCK_SKEW:
        reason = RejectionReason.FUTURE_TIMESTAMP
    else:
        reason = _value_rejection(raw.value, raw.unit, raw.pollutant)
    if reason is not None:
        return ForecastRejection(raw.source_station_id, raw.valid_at, raw.pollutant, reason)
    assert raw.value is not None  # guaranteed by _value_rejection
    return ValidatedForecast(
        source_station_id=raw.source_station_id,
        issued_at=raw.issued_at,
        valid_at=raw.valid_at,
        pollutant=raw.pollutant,
        value_ug_m3=raw.value,
        source_unit_raw=raw.unit,
        validator_version=VALIDATOR_VERSION,
    )


def is_stale(observed_at: datetime, now: datetime, stale_after: timedelta) -> bool:
    """True when a value is older than the staleness limit (S8, S35)."""
    return now - observed_at > stale_after
