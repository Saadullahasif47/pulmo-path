from datetime import UTC, datetime, timedelta

import pytest

from app.domains.air.engine import (
    MAX_CLOCK_SKEW,
    MAX_PLAUSIBLE_UG_M3,
    VALIDATOR_VERSION,
    is_stale,
    normalise_unit,
    validate_observation,
)
from app.domains.air.schemas import (
    Pollutant,
    RawObservation,
    Rejection,
    RejectionReason,
    ValidatedObservation,
)

MICRO_SIGN = chr(0x00B5)
GREEK_MU = chr(0x03BC)
SUPERSCRIPT_THREE = chr(0x00B3)
CANONICAL = f"{MICRO_SIGN}g/m{SUPERSCRIPT_THREE}"

NOW = datetime(2026, 11, 23, 12, 0, tzinfo=UTC)


def _raw(
    value: float | None = 100.0,
    unit: str = CANONICAL,
    observed_at: datetime = NOW - timedelta(hours=1),
    pollutant: Pollutant = Pollutant.PM25,
) -> RawObservation:
    return RawObservation("S1", observed_at, pollutant, value, unit)


def _reason(raw: RawObservation) -> RejectionReason:
    result = validate_observation(raw, NOW)
    assert isinstance(result, Rejection)
    return result.reason


def test_a_valid_value_is_accepted_with_provenance() -> None:
    result = validate_observation(_raw(value=142.5), NOW)

    assert isinstance(result, ValidatedObservation)
    assert result.value_ug_m3 == 142.5
    assert result.source_unit_raw == CANONICAL
    assert result.validator_version == VALIDATOR_VERSION


@pytest.mark.parametrize(
    "unit",
    [
        CANONICAL,
        f"{GREEK_MU}g/m{SUPERSCRIPT_THREE}",
        "ug/m3",
        " UG/M3 ",
        f"{MICRO_SIGN}g / m{SUPERSCRIPT_THREE}",
    ],
)
def test_spellings_of_micrograms_per_cubic_metre_are_accepted(unit: str) -> None:
    assert isinstance(validate_observation(_raw(unit=unit), NOW), ValidatedObservation)
    assert normalise_unit(unit) == "ug/m3"


@pytest.mark.parametrize("unit", ["ppb", "ppm", "mg/m3", "", "ug/l"])
@pytest.mark.safety_case("S27")
def test_other_units_are_rejected_not_converted(unit: str) -> None:
    assert _reason(_raw(unit=unit)) is RejectionReason.UNIT_NOT_CANONICAL


@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), float("-inf")])
@pytest.mark.safety_case("S28")
def test_missing_or_non_finite_values_are_rejected(value: float | None) -> None:
    assert _reason(_raw(value=value)) is RejectionReason.MISSING_VALUE


@pytest.mark.safety_case("S28")
def test_negative_values_are_rejected_and_zero_is_accepted() -> None:
    assert _reason(_raw(value=-0.1)) is RejectionReason.NEGATIVE_VALUE
    assert isinstance(validate_observation(_raw(value=0.0), NOW), ValidatedObservation)


@pytest.mark.parametrize("pollutant", list(Pollutant))
@pytest.mark.safety_case("S28")
def test_plausibility_limit_is_inclusive(pollutant: Pollutant) -> None:
    limit = MAX_PLAUSIBLE_UG_M3[pollutant]

    at_limit = validate_observation(_raw(value=limit, pollutant=pollutant), NOW)
    assert isinstance(at_limit, ValidatedObservation)
    above = _raw(value=limit + 0.1, pollutant=pollutant)
    assert _reason(above) is RejectionReason.IMPLAUSIBLE_VALUE


def test_timezone_naive_timestamps_are_rejected() -> None:
    naive = datetime(2026, 11, 23, 11, 0)  # deliberately naive

    assert _reason(_raw(observed_at=naive)) is RejectionReason.NAIVE_TIMESTAMP


@pytest.mark.safety_case("S26")
def test_future_timestamps_beyond_the_clock_skew_are_rejected() -> None:
    at_skew = validate_observation(_raw(observed_at=NOW + MAX_CLOCK_SKEW), NOW)
    assert isinstance(at_skew, ValidatedObservation)
    beyond = _raw(observed_at=NOW + MAX_CLOCK_SKEW + timedelta(seconds=1))
    assert _reason(beyond) is RejectionReason.FUTURE_TIMESTAMP


@pytest.mark.safety_case("S27")
def test_unit_is_checked_before_sign_so_a_unit_change_is_reported_as_such() -> None:
    assert _reason(_raw(value=-3.0, unit="ppb")) is RejectionReason.UNIT_NOT_CANONICAL


@pytest.mark.safety_case("S35")
def test_staleness_boundary() -> None:
    limit = timedelta(minutes=120)

    assert not is_stale(NOW - limit, NOW, limit)
    assert is_stale(NOW - limit - timedelta(seconds=1), NOW, limit)
