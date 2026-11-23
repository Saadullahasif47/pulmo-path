import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.domains.air.provider import AirQualityProvider
from app.domains.air.schemas import IngestionReport, RejectionReason
from app.domains.air.service import AirIngestionService
from app.integrations.mock_air import FIXTURE_SOURCE, MockAirQualityProvider, MockScenario

NOW = datetime(2026, 11, 23, 12, 30, tzinfo=UTC)
# Mock data is at most 2 h 59 min old; the STALE scenario shifts it 6 hours back.
STALE_AFTER = timedelta(hours=3)
SINCE = NOW - timedelta(hours=24)


def _ingest(scenario: MockScenario) -> IngestionReport:
    provider = MockAirQualityProvider(scenario, clock=lambda: NOW)
    service = AirIngestionService(provider, STALE_AFTER)
    return asyncio.run(service.ingest(SINCE, NOW))


def test_mock_implements_the_provider_interface() -> None:
    assert isinstance(MockAirQualityProvider(), AirQualityProvider)


def test_mock_source_is_labelled_as_not_real_data() -> None:
    assert "not real data" in FIXTURE_SOURCE.name
    assert FIXTURE_SOURCE.commercial_use_allowed is False


def test_mock_lists_its_fixture_stations() -> None:
    stations = asyncio.run(MockAirQualityProvider().list_stations())

    assert [s.source_station_id for s in stations] == ["FIXTURE-LHR-1", "FIXTURE-LHR-2"]


def test_normal_data_is_all_accepted_fresh_and_trusted() -> None:
    report = _ingest(MockScenario.NORMAL)

    assert len(report.accepted) == 6
    assert report.rejected == ()
    assert report.stale == ()
    assert report.source_suspect is False
    assert report.source == FIXTURE_SOURCE


@pytest.mark.parametrize(
    ("scenario", "reason"),
    [
        (MockScenario.NEGATIVE_VALUE, RejectionReason.NEGATIVE_VALUE),
        (MockScenario.MISSING_VALUE, RejectionReason.MISSING_VALUE),
        (MockScenario.IMPLAUSIBLE_VALUE, RejectionReason.IMPLAUSIBLE_VALUE),
        (MockScenario.UNIT_CHANGE, RejectionReason.UNIT_NOT_CANONICAL),
        (MockScenario.FUTURE_TIMESTAMP, RejectionReason.FUTURE_TIMESTAMP),
    ],
)
def test_each_bad_value_is_rejected_and_the_rest_kept(
    scenario: MockScenario, reason: RejectionReason
) -> None:
    report = _ingest(scenario)

    assert [r.reason for r in report.rejected] == [reason]
    assert len(report.accepted) == 5


def test_a_unit_change_marks_the_source_suspect() -> None:
    assert _ingest(MockScenario.UNIT_CHANGE).source_suspect is True
    assert _ingest(MockScenario.NEGATIVE_VALUE).source_suspect is False


def test_old_data_is_accepted_but_reported_stale() -> None:
    report = _ingest(MockScenario.STALE)

    assert len(report.accepted) == 6
    assert report.stale == report.accepted


def test_fetch_returns_only_observations_since_the_given_time() -> None:
    provider = MockAirQualityProvider(clock=lambda: NOW)

    recent = asyncio.run(provider.fetch_observations(NOW - timedelta(minutes=90)))

    assert recent
    assert all(o.observed_at >= NOW - timedelta(minutes=90) for o in recent)
    assert len(recent) < 6


def test_ingest_requires_timezone_aware_times() -> None:
    service = AirIngestionService(MockAirQualityProvider(), STALE_AFTER)
    naive = datetime(2026, 11, 23, 12, 0)  # deliberately naive

    with pytest.raises(ValueError, match="timezone-aware"):
        asyncio.run(service.ingest(naive, NOW))


def test_staleness_limit_must_be_positive() -> None:
    with pytest.raises(ValueError, match="positive"):
        AirIngestionService(MockAirQualityProvider(), timedelta(0))
