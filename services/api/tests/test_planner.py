"""Smog Planner: forecast validation and ingestion, the planner service and its endpoint.

Forecast values here are labelled test fixtures (plan Section 2.4), not real data.
"""

import asyncio
import uuid
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import AppEnv, Settings
from app.core.principal import Principal
from app.domains.air.engine import VALIDATOR_VERSION, validate_forecast
from app.domains.air.provider import ForecastProvider
from app.domains.air.schemas import (
    DataSourceInfo,
    ForecastRejection,
    NearestForecast,
    Pollutant,
    RawForecast,
    RejectionReason,
    Station,
    ValidatedForecast,
)
from app.domains.air.service import ForecastIngestionService
from app.domains.auth.dependencies import current_principal
from app.domains.exposure.engine import METHOD_VERSION, PLANNER_VERSION
from app.domains.exposure.schemas import (
    Activity,
    Certainty,
    CertaintyReason,
    Limitation,
    OptionKind,
    PlanRequest,
)
from app.domains.exposure.service import PlannerService
from app.workers.air_ingest import main, run_forecast

NOW = datetime(2026, 11, 28, 12, 10, tzinfo=UTC)
HOUR = datetime(2026, 11, 28, 12, tzinfo=UTC)
UNIT = f"{chr(0x00B5)}g/m{chr(0x00B3)}"
SOURCE = DataSourceInfo(
    name="Planner fixture (not real data)",
    owner="LungGuard",
    source_url="internal://fixtures/planner",
    licence_id="fixture-not-real-data",
    commercial_use_allowed=False,
    attribution_text="Test fixture values, not measurements.",
)


RAW = RawForecast("P1", NOW, HOUR + timedelta(hours=5), Pollutant.PM25, 140.0, UNIT)


# --- validation ---


def test_a_future_hour_is_a_valid_forecast() -> None:
    result = validate_forecast(RAW, NOW)

    assert result == ValidatedForecast(
        "P1", NOW, HOUR + timedelta(hours=5), Pollutant.PM25, 140.0, UNIT, VALIDATOR_VERSION
    )


@pytest.mark.safety_case("S28")
@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (replace(RAW, issued_at=NOW + timedelta(hours=1)), RejectionReason.FUTURE_TIMESTAMP),
        (replace(RAW, issued_at=NOW.replace(tzinfo=None)), RejectionReason.NAIVE_TIMESTAMP),
        (replace(RAW, valid_at=HOUR.replace(tzinfo=None)), RejectionReason.NAIVE_TIMESTAMP),
        (replace(RAW, value=None), RejectionReason.MISSING_VALUE),
        (replace(RAW, value=-1.0), RejectionReason.NEGATIVE_VALUE),
        (replace(RAW, value=5000.0), RejectionReason.IMPLAUSIBLE_VALUE),
        (replace(RAW, unit="ppb"), RejectionReason.UNIT_NOT_CANONICAL),
    ],
)
def test_forecasts_follow_the_same_value_rules(raw: RawForecast, reason: RejectionReason) -> None:
    result = validate_forecast(raw, NOW)

    assert isinstance(result, ForecastRejection)
    assert result.reason is reason


# --- ingestion ---


class FakeForecasts:
    def __init__(self, raws: Sequence[RawForecast]) -> None:
        self._raws = raws

    @property
    def source(self) -> DataSourceInfo:
        return SOURCE

    @property
    def model(self) -> str:
        return "fixture-model"

    async def list_stations(self) -> Sequence[Station]:
        return (Station("P1", "Fixture point", 0.5, 0.5),)

    async def fetch_forecast(self) -> Sequence[RawForecast]:
        return self._raws


@pytest.mark.safety_case("S27")
def test_ingestion_keeps_valid_values_and_a_unit_change_marks_the_source_suspect() -> None:
    provider = FakeForecasts([RAW, replace(RAW, value=None), replace(RAW, unit="ppb")])
    assert isinstance(provider, ForecastProvider)

    report = asyncio.run(ForecastIngestionService(provider).ingest(NOW))

    assert [f.value_ug_m3 for f in report.accepted] == [140.0]
    assert [r.reason for r in report.rejected] == [
        RejectionReason.MISSING_VALUE,
        RejectionReason.UNIT_NOT_CANONICAL,
    ]
    assert report.source_suspect is True
    assert report.model == "fixture-model"
    with pytest.raises(ValueError, match="timezone"):
        asyncio.run(ForecastIngestionService(provider).ingest(NOW.replace(tzinfo=None)))


# --- planner service ---


class FakeLookup:
    def __init__(self, result: NearestForecast | None) -> None:
        self.result = result
        self.calls: list[tuple[float, float, float]] = []

    async def latest_near(
        self, latitude: float, longitude: float, max_km: float
    ) -> NearestForecast | None:
        self.calls.append((latitude, longitude, max_km))
        return self.result


def _nearest(issued_at: datetime = NOW, *, suspect: bool = False) -> NearestForecast:
    return NearestForecast(
        data_source_id="11111111-1111-1111-1111-111111111111",
        source_name=SOURCE.name,
        attribution_text=SOURCE.attribution_text,
        source_suspect=suspect,
        station_name="Fixture point",
        distance_km=3.456,
        model="fixture-model",
        issued_at=issued_at,
        pm25_ug_m3={HOUR + timedelta(hours=h): 100.0 + 20 * h for h in range(0, 8)},
    )


REQUEST = PlanRequest(
    start=HOUR + timedelta(hours=1),
    duration_min=60,
    activity=Activity.MODERATE,
    latitude=31.520449,
    longitude=74.358749,
)


def _planner(lookup: FakeLookup) -> PlannerService:
    return PlannerService(lookup, timedelta(minutes=120), 10.0, clock=lambda: NOW)


def test_the_planner_compares_options_on_the_nearest_forecast() -> None:
    lookup = FakeLookup(_nearest())

    result = asyncio.run(_planner(lookup).compare(REQUEST))

    assert lookup.calls == [(31.52, 74.359, 10.0)]  # rounded to about 100 m before use
    assert result.certainty is Certainty.LIMITED
    assert result.certainty_reasons == [
        CertaintyReason.NO_SIGNED_PROFILE,
        CertaintyReason.FORECAST_ERROR_NOT_ASSESSED,
    ]
    assert result.limitations == [
        Limitation.RELATIVE_NOT_A_DOSE,
        Limitation.NOT_A_PERSONAL_MEASUREMENT,
    ]
    assert result.source is not None and result.source.distance_km == 3.5
    planned, later = result.options[0], result.options[1]
    assert planned.kind is OptionKind.PLANNED
    assert planned.exposure_index == pytest.approx(5.8 * 120.0)
    assert planned.relative_to_planned == 100.0
    assert later.kind is OptionKind.LATER and later.exposure_index == pytest.approx(5.8 * 140.0)
    stay_in = result.options[-1]
    assert stay_in.kind is OptionKind.STAY_IN
    assert stay_in.start is None and stay_in.exposure_index is None
    assert stay_in.no_index_reason is not None
    assert (result.method_version, result.planner_version) == (METHOD_VERSION, PLANNER_VERSION)


def test_no_forecast_nearby_means_abstain_without_options() -> None:
    result = asyncio.run(_planner(FakeLookup(None)).compare(REQUEST))

    assert result.certainty is Certainty.ABSTAIN
    assert result.certainty_reasons == [CertaintyReason.NO_DATA_NEARBY]
    assert result.options == [] and result.source is None and result.data_as_of is None


@pytest.mark.safety_case("S27")
def test_a_suspect_source_is_not_used() -> None:
    result = asyncio.run(_planner(FakeLookup(_nearest(suspect=True))).compare(REQUEST))

    assert result.certainty is Certainty.ABSTAIN
    assert result.certainty_reasons == [CertaintyReason.SOURCE_SUSPECT]
    assert result.options == [] and result.source is not None


@pytest.mark.safety_case("S35")
def test_an_old_forecast_run_gives_no_numbers_and_its_age() -> None:
    issued = NOW - timedelta(hours=3)

    result = asyncio.run(_planner(FakeLookup(_nearest(issued))).compare(REQUEST))

    assert result.certainty is Certainty.ABSTAIN
    assert result.certainty_reasons == [CertaintyReason.DATA_STALE]
    assert result.data_as_of == issued
    assert all(option.exposure_index is None for option in result.options)


def test_the_planner_needs_positive_limits() -> None:
    with pytest.raises(ValueError):
        PlannerService(FakeLookup(None), timedelta(0), 10.0)
    with pytest.raises(ValueError):
        PlannerService(FakeLookup(None), timedelta(minutes=1), 0.0)


# --- endpoint ---

URL = "/api/v1/planner/compare"
BODY = {
    "start": "2026-11-28T18:00:00+05:00",
    "duration_min": 60,
    "activity": "moderate",
    "latitude": 31.5204,
    "longitude": 74.3587,
}


def _signed_in(app: FastAPI, lookup: FakeLookup) -> TestClient:
    app.state.planner = _planner(lookup)
    principal = Principal(user_id=uuid.uuid4(), session_id=uuid.uuid4(), mfa_verified=False)
    app.dependency_overrides[current_principal] = lambda: principal
    return TestClient(app)


def test_the_endpoint_returns_the_comparison(app: FastAPI) -> None:
    client = _signed_in(app, FakeLookup(_nearest()))

    response = client.post(URL, json=BODY)

    assert response.status_code == 200
    body = response.json()
    assert body["certainty"] == "limited"
    assert body["options"][0]["kind"] == "planned"
    assert body["options"][0]["relative_to_planned"] == 100.0
    assert body["source"]["attribution"] == SOURCE.attribution_text


@pytest.mark.parametrize(
    "change",
    [
        {"start": "2026-11-28T18:00:00"},  # no time zone
        {"duration_min": 0},
        {"duration_min": 721},
        {"activity": "sprint"},
        {"latitude": 91},
        {"longitude": -181},
        {"extra": "field"},
    ],
)
def test_the_endpoint_rejects_invalid_plans(app: FastAPI, change: dict[str, object]) -> None:
    lookup = FakeLookup(_nearest())
    client = _signed_in(app, lookup)

    response = client.post(URL, json={**BODY, **change})

    assert response.status_code == 422
    assert lookup.calls == []


def test_the_endpoint_needs_sign_in(app: FastAPI) -> None:
    lookup = FakeLookup(_nearest())
    app.state.planner = _planner(lookup)

    response = TestClient(app).post(URL, json=BODY)

    assert response.status_code in (401, 503)  # 503 here: no auth service without a database
    assert lookup.calls == []


# --- worker ---


def test_the_forecast_worker_refuses_misconfiguration(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--provider", "mock", "--forecast"]) == 1
    assert "--forecast needs --provider open-meteo" in capsys.readouterr().err
    settings = Settings.model_validate({"app_env": AppEnv.DEVELOPMENT})
    assert asyncio.run(run_forecast(settings)) == 1
    assert "DATABASE_URL is not set" in capsys.readouterr().err
