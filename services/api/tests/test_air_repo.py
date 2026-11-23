"""Storing air-quality values with provenance, as the runtime role (``-m integration``)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domains.air.repo import StoreResult, store_report
from app.domains.air.service import AirIngestionService
from app.integrations.mock_air import FIXTURE_SOURCE, MockAirQualityProvider, MockScenario
from tests.db import run_rolled_back, scalar

pytestmark = pytest.mark.integration

NOW = datetime(2026, 11, 23, 12, 30, tzinfo=UTC)


async def _ingest_and_store(connection: AsyncConnection, scenario: MockScenario) -> StoreResult:
    provider = MockAirQualityProvider(scenario, clock=lambda: NOW)
    report = await AirIngestionService(provider, timedelta(hours=3)).ingest(
        NOW - timedelta(hours=24), NOW
    )
    await connection.execute(text("SET LOCAL ROLE lungguard_api"))
    return await store_report(connection, report, await provider.list_stations())


def test_values_are_stored_with_their_station_and_source_provenance() -> None:
    async def body(connection: AsyncConnection) -> None:
        await _ingest_and_store(connection, MockScenario.NORMAL)

        source = (
            await connection.execute(
                text(
                    "SELECT licence_id, commercial_use_allowed, attribution_text, accessed_at "
                    "FROM data_sources WHERE name = :name"
                ),
                {"name": FIXTURE_SOURCE.name},
            )
        ).one()
        assert source.licence_id == FIXTURE_SOURCE.licence_id
        assert source.commercial_use_allowed is False
        assert source.accessed_at is not None

        rows = (
            await connection.execute(
                text(
                    "SELECT s.source_station_id, ST_Y(s.location::geometry) AS lat, o.pm25, "
                    "o.validator_version FROM aq_observations o "
                    "JOIN aq_stations s ON s.id = o.station_id "
                    "JOIN data_sources d ON d.id = s.data_source_id WHERE d.name = :name"
                ),
                {"name": FIXTURE_SOURCE.name},
            )
        ).all()
        assert len(rows) == 6  # 2 stations x 3 hours
        assert {row.source_station_id for row in rows} == {"FIXTURE-LHR-1", "FIXTURE-LHR-2"}
        assert all(row.validator_version == "aq-validator-0.1.0" for row in rows)
        assert all(abs(row.lat - 31.5) < 0.1 for row in rows)

    run_rolled_back(body)


def test_storing_the_same_hours_again_changes_nothing() -> None:
    async def body(connection: AsyncConnection) -> None:
        first = await _ingest_and_store(connection, MockScenario.NORMAL)
        second = await _ingest_and_store(connection, MockScenario.NORMAL)

        assert first.observations_inserted == 6
        assert second.observations_inserted == 0
        count = await scalar(connection, "SELECT count(*) FROM aq_observations")
        assert count == 6

    run_rolled_back(body)


@pytest.mark.safety_case("S27")
@pytest.mark.safety_case("S28")
def test_rejected_values_are_not_stored_and_a_unit_change_marks_the_source_suspect() -> None:
    async def body(connection: AsyncConnection) -> None:
        await _ingest_and_store(connection, MockScenario.UNIT_CHANGE)

        assert await scalar(connection, "SELECT count(*) FROM aq_observations") == 5
        suspect = await scalar(
            connection,
            "SELECT suspect_since FROM data_sources WHERE name = :n",
            n=FIXTURE_SOURCE.name,
        )
        assert suspect is not None

    run_rolled_back(body)
