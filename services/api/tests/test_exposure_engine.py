"""Engine A, the relative exposure index: the test list of spec Section 10, plus input guards.

Concentrations here are labelled test fixtures (plan Section 2.4), not real data.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone

import pytest

from app.domains.air.schemas import Pollutant
from app.domains.exposure.engine import (
    ACTIVITY_WEIGHTS,
    METHOD_VERSION,
    exposure_index,
    relative_to_planned,
)
from app.domains.exposure.schemas import (
    Activity,
    Basis,
    ExposureIndex,
    HourlySeries,
    NoIndex,
    NoIndexReason,
    NoRelative,
    NoRelativeReason,
    OutdoorOption,
    Relative,
    SourceKind,
    StayIn,
)

PKT = timezone(timedelta(hours=5))  # Pakistan Standard Time


def _at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 11, 28, hour, minute, tzinfo=UTC)


def _series(
    values: dict[datetime, float],
    source: str = "open-meteo-cams",
    kind: SourceKind = SourceKind.FORECAST,
    pollutant: Pollutant = Pollutant.PM25,
) -> HourlySeries:
    return HourlySeries(pollutant, source, kind, values)


def _walk(start: datetime, minutes: int, activity: Activity = Activity.MODERATE) -> OutdoorOption:
    return OutdoorOption(start, timedelta(minutes=minutes), activity)


BASIS = Basis(Pollutant.PM25, "open-meteo-cams", SourceKind.FORECAST, METHOD_VERSION)


def _index(value: float, basis: Basis = BASIS) -> ExposureIndex:
    return ExposureIndex(value, basis)


def test_weights_are_the_epa_table_medians_from_the_spec() -> None:
    assert dict(ACTIVITY_WEIGHTS) == {
        Activity.REST: 1.0,
        Activity.LIGHT: 2.6,
        Activity.MODERATE: 5.8,
        Activity.VIGOROUS: 10.6,
    }


@pytest.mark.parametrize("activity", list(Activity))
def test_constant_concentration_equals_c_times_t_times_m(activity: Activity) -> None:
    series = _series({_at(h): 100.0 for h in range(6, 10)})

    result = exposure_index(_walk(_at(6), 180, activity), series)

    assert isinstance(result, ExposureIndex)
    assert result.value == pytest.approx(100.0 * 3 * ACTIVITY_WEIGHTS[activity])
    assert result.basis == BASIS


def test_worked_example_partial_hours_and_relative_value() -> None:
    series = _series({_at(6): 80.0, _at(17): 120.0, _at(18): 150.0, _at(19): 400.0})

    planned = exposure_index(_walk(_at(17, 30), 90), series)
    morning = exposure_index(_walk(_at(6), 60, Activity.LIGHT), series)

    assert isinstance(planned, ExposureIndex) and isinstance(morning, ExposureIndex)
    assert planned.value == pytest.approx(5.8 * (120 * 0.5 + 150 * 1.0))  # 19:00 not touched
    assert planned.value == pytest.approx(1218)
    assert morning.value == pytest.approx(208)
    relative = relative_to_planned(morning, planned)
    assert isinstance(relative, Relative)
    assert round(relative.value) == 17
    assert relative_to_planned(planned, planned) == Relative(100.0)


def test_local_times_are_matched_to_utc_hours() -> None:
    series = _series({_at(12): 100.0, _at(13): 200.0})

    result = exposure_index(_walk(datetime(2026, 11, 28, 17, 30, tzinfo=PKT), 60), series)

    assert isinstance(result, ExposureIndex)
    assert result.value == pytest.approx(5.8 * (100 * 0.5 + 200 * 0.5))


@pytest.mark.safety_case("S3")
def test_a_later_window_uses_its_own_forecast_hours_not_the_current_value() -> None:
    series = _series({_at(9): 60.0, _at(11): 240.0})

    now = exposure_index(_walk(_at(9), 60), series)
    in_two_hours = exposure_index(_walk(_at(11), 60), series)

    assert isinstance(now, ExposureIndex) and isinstance(in_two_hours, ExposureIndex)
    assert in_two_hours.value == pytest.approx(4 * now.value)


@pytest.mark.safety_case("S8")
def test_any_missing_hour_in_the_window_means_no_index() -> None:
    series = _series({_at(17): 120.0, _at(19): 150.0})  # 18:00 was rejected or never arrived

    result = exposure_index(_walk(_at(17, 30), 120), series)

    assert result == NoIndex(NoIndexReason.MISSING_INTERVAL, (_at(18),))
    assert relative_to_planned(result, _index(10.0)) == NoRelative(
        NoRelativeReason.OPTION_HAS_NO_INDEX
    )
    assert relative_to_planned(_index(10.0), result) == NoRelative(
        NoRelativeReason.PLANNED_HAS_NO_INDEX
    )


def test_staying_in_has_no_index_and_never_a_zero() -> None:
    result = exposure_index(StayIn(), _series({}))

    assert result == NoIndex(NoIndexReason.INDOOR_NOT_MEASURED)
    assert relative_to_planned(result, _index(10.0)) == NoRelative(
        NoRelativeReason.OPTION_HAS_NO_INDEX
    )


@pytest.mark.parametrize(
    "other",
    [
        replace(BASIS, pollutant=Pollutant.PM10),
        replace(BASIS, data_source_id="openaq-station-42"),
        replace(BASIS, kind=SourceKind.OBSERVATION),
        replace(BASIS, method_version="exposure-pm25-v2"),
    ],
)
def test_indices_on_a_different_basis_are_not_compared(other: Basis) -> None:
    assert relative_to_planned(_index(5.0, other), _index(10.0)) == NoRelative(
        NoRelativeReason.NOT_COMPARABLE
    )


def test_no_relative_value_when_the_planned_index_is_zero() -> None:
    series = _series({_at(6): 0.0, _at(7): 50.0})
    planned = exposure_index(_walk(_at(6), 60), series)
    option = exposure_index(_walk(_at(7), 60), series)

    assert planned == _index(0.0)
    assert relative_to_planned(option, planned) == NoRelative(NoRelativeReason.PLANNED_IS_ZERO)


def test_only_pm25_is_supported_in_v1() -> None:
    with pytest.raises(ValueError, match="pm25"):
        exposure_index(StayIn(), _series({}, pollutant=Pollutant.PM10))


@pytest.mark.parametrize(
    "values",
    [
        {datetime(2026, 11, 28, 6, 0): 10.0},  # naive
        {_at(6, 30): 10.0},  # not on the hour
        {datetime(2026, 11, 28, 6, 0, tzinfo=timezone(timedelta(minutes=330))): 10.0},
        {_at(6): -1.0},
        {_at(6): float("nan")},
    ],
)
def test_series_accepts_only_validated_hourly_values(values: dict[datetime, float]) -> None:
    with pytest.raises(ValueError):
        _series(values)


def test_series_needs_a_source_and_cannot_be_changed_afterwards() -> None:
    with pytest.raises(ValueError, match="data_source_id"):
        _series({}, source="")
    values = {_at(6): 10.0}
    series = _series(values)
    values[_at(7)] = 20.0
    assert _at(7) not in series.values_ug_m3


@pytest.mark.parametrize(
    ("start", "minutes"),
    [(datetime(2026, 11, 28, 6, 0), 60), (_at(6), 0), (_at(6), -30)],
)
def test_options_need_an_aware_start_and_a_positive_duration(start: datetime, minutes: int) -> None:
    with pytest.raises(ValueError):
        OutdoorOption(start, timedelta(minutes=minutes), Activity.LIGHT)
