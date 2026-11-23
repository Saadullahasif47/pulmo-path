"""Mock air-quality provider: labelled test fixtures, never real measurements.

It implements the same ``AirQualityProvider`` interface as the real adapters (Master Plan Section
10.2, Day 8) and is used only in tests and local development. Its values are hand-written
fixtures (Section 2.4 item 3): never used to train a model or report a result.

Each scenario reproduces one data problem from the safety library, so the validator and the
certainty logic can be tested on demand.
"""

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Final

from app.domains.air.schemas import DataSourceInfo, Pollutant, RawObservation, Station

FIXTURE_SOURCE: Final = DataSourceInfo(
    name="LungGuard test fixture (not real data)",
    owner="LungGuard",
    source_url="internal://fixtures/mock-air",
    licence_id="fixture-not-real-data",
    commercial_use_allowed=False,
    attribution_text="Test fixture values, not measurements.",
)

FIXTURE_STATIONS: Final = (
    Station("FIXTURE-LHR-1", "Fixture station 1 (Lahore area)", 31.5204, 74.3587),
    Station("FIXTURE-LHR-2", "Fixture station 2 (Lahore area)", 31.4697, 74.2728),
)

FIXTURE_UNIT: Final = "\u00b5g/m\u00b3"

# Hand-written PM2.5 fixture values for the last three hours, oldest first.
_BASE_VALUES: Final = (85.0, 120.0, 150.0)


class MockScenario(StrEnum):
    NORMAL = "normal"
    NEGATIVE_VALUE = "negative_value"  # S28
    MISSING_VALUE = "missing_value"  # S28
    IMPLAUSIBLE_VALUE = "implausible_value"  # S28
    UNIT_CHANGE = "unit_change"  # S27
    STALE = "stale"  # S8, S35
    FUTURE_TIMESTAMP = "future_timestamp"  # S26


def _utc_now() -> datetime:
    return datetime.now(UTC)


class MockAirQualityProvider:
    def __init__(
        self,
        scenario: MockScenario = MockScenario.NORMAL,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._scenario = scenario
        self._clock = clock

    @property
    def source(self) -> DataSourceInfo:
        return FIXTURE_SOURCE

    async def list_stations(self) -> Sequence[Station]:
        return FIXTURE_STATIONS

    async def fetch_observations(self, since: datetime) -> Sequence[RawObservation]:
        return [obs for obs in self._observations() if obs.observed_at >= since]

    def _observations(self) -> list[RawObservation]:
        top_of_hour = self._clock().replace(minute=0, second=0, microsecond=0)
        if self._scenario is MockScenario.STALE:
            top_of_hour -= timedelta(hours=6)

        observations = [
            RawObservation(
                source_station_id=station.source_station_id,
                observed_at=top_of_hour - timedelta(hours=len(_BASE_VALUES) - 1 - index),
                pollutant=Pollutant.PM25,
                value=value,
                unit=FIXTURE_UNIT,
            )
            for station in FIXTURE_STATIONS
            for index, value in enumerate(_BASE_VALUES)
        ]
        return self._apply_scenario(observations, top_of_hour)

    def _apply_scenario(
        self, observations: list[RawObservation], top_of_hour: datetime
    ) -> list[RawObservation]:
        first = observations[0]
        match self._scenario:
            case MockScenario.NEGATIVE_VALUE:
                observations[0] = replace(first, value=-5.0)
            case MockScenario.MISSING_VALUE:
                observations[0] = replace(first, value=None)
            case MockScenario.IMPLAUSIBLE_VALUE:
                observations[0] = replace(first, value=9999.0)
            case MockScenario.UNIT_CHANGE:
                observations[0] = replace(first, unit="ppb")
            case MockScenario.FUTURE_TIMESTAMP:
                observations[0] = replace(first, observed_at=top_of_hour + timedelta(hours=2))
            case MockScenario.NORMAL | MockScenario.STALE:
                pass
        return observations

