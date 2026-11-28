"""Storing forecasts and finding the nearest one, as the runtime role (``-m integration``).

Fixture points sit in the Gulf of Guinea (near 0 N, 0 E), far from any real station, so rows from
other tests can never be the nearest. Values are labelled fixtures, not real data.
"""

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domains.air.repo import latest_forecast_near, store_forecast_report
from app.domains.air.schemas import DataSourceInfo, Pollutant, RawForecast, Station
from app.domains.air.service import ForecastIngestionService
from tests.db import run_rolled_back, scalar

pytestmark = pytest.mark.integration

NOW = datetime(2026, 11, 28, 12, 10, tzinfo=UTC)
HOUR = datetime(2026, 11, 28, 12, tzinfo=UTC)
UNIT = f"{chr(0x00B5)}g/m{chr(0x00B3)}"
SOURCE = DataSourceInfo(
    name="Forecast repo fixture (not real data)",
    owner="LungGuard",
    source_url="internal://fixtures/forecast-repo",
    licence_id="fixture-not-real-data",
    commercial_use_allowed=False,
    attribution_text="Test fixture values, not measurements.",
)
# About 2.2 km and 5.6 km north of the query point (0.40 N, 0.40 E).
NEAR = Station("FX-NEAR", "Fixture near point", 0.42, 0.40)
FAR = Station("FX-FAR", "Fixture far point", 0.45, 0.40)
QUERY = (0.40, 0.40)


class FixtureForecasts:
    def __init__(self, issued_at: datetime, base: float) -> None:
        self._issued_at = issued_at
        self._base = base

    @property
    def source(self) -> DataSourceInfo:
        return SOURCE

    @property
    def model(self) -> str:
        return "fixture-model"

    async def list_stations(self) -> Sequence[Station]:
        return (NEAR, FAR)

    async def fetch_forecast(self) -> Sequence[RawForecast]:
        raws = []
        for point in (NEAR, FAR):
            for hour in range(3):
                raw = RawForecast(
                    point.source_station_id,
                    self._issued_at,
                    HOUR + timedelta(hours=hour),
                    Pollutant.PM25,
                    self._base + hour,
                    UNIT,
                )
                raws += [raw, replace(raw, pollutant=Pollutant.PM10, value=200.0)]
        # The near point's last hour has no PM2.5 value: it must stay absent, not become zero.
        return [
            r for r in raws if not (r.source_station_id == "FX-NEAR" and r.value == self._base + 2)
        ]


async def _store(connection: AsyncConnection, issued_at: datetime, base: float) -> int:
    provider = FixtureForecasts(issued_at, base)
    report = await ForecastIngestionService(provider).ingest(NOW)
    await connection.execute(text("SET LOCAL ROLE lungguard_api"))
    stored = await store_forecast_report(connection, report, await provider.list_stations())
    return stored.observations_inserted


def test_the_latest_run_at_the_nearest_point_is_returned() -> None:
    async def body(connection: AsyncConnection) -> None:
        assert await _store(connection, NOW - timedelta(hours=1), base=50.0) == 6
        assert await _store(connection, NOW, base=100.0) == 6

        nearest = await latest_forecast_near(connection, *QUERY, max_km=10)

        assert nearest is not None
        assert nearest.station_name == NEAR.name
        assert 2.0 < nearest.distance_km < 2.5
        assert nearest.issued_at == NOW
        assert nearest.model == "fixture-model"
        assert nearest.source_name == SOURCE.name
        assert nearest.source_suspect is False
        assert nearest.pm25_ug_m3 == {HOUR: 100.0, HOUR + timedelta(hours=1): 101.0}

    run_rolled_back(body)


def test_storing_the_same_run_again_changes_nothing() -> None:
    async def body(connection: AsyncConnection) -> None:
        assert await _store(connection, NOW, base=100.0) == 6
        assert await _store(connection, NOW, base=100.0) == 0
        count = await scalar(
            connection,
            "SELECT count(*) FROM aq_forecasts f JOIN aq_stations s ON s.id = f.station_id "
            "WHERE s.source_station_id LIKE 'FX-%'",
        )
        assert count == 6

    run_rolled_back(body)


def test_no_forecast_beyond_the_distance_limit() -> None:
    async def body(connection: AsyncConnection) -> None:
        await _store(connection, NOW, base=100.0)

        assert await latest_forecast_near(connection, *QUERY, max_km=2) is None
        assert await latest_forecast_near(connection, 0.0, -0.5, max_km=10) is None

    run_rolled_back(body)


def test_the_runtime_role_cannot_change_a_stored_forecast() -> None:
    async def body(connection: AsyncConnection) -> None:
        await _store(connection, NOW, base=100.0)
        with pytest.raises(Exception, match="permission denied"):
            await connection.execute(text("UPDATE aq_forecasts SET pm25 = 0"))

    run_rolled_back(body)
