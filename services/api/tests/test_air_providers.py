"""Open-Meteo and OpenAQ adapters against fake HTTP servers shaped like the documented APIs."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from pydantic import SecretStr

from app.domains.air.provider import AirQualityProvider, ForecastProvider
from app.domains.air.schemas import Pollutant, RejectionReason
from app.domains.air.service import AirIngestionService
from app.integrations.http import ProviderError, ResilientClient, RetryPolicy
from app.integrations.open_meteo import OpenMeteoProvider
from app.integrations.openaq import PAGE_LIMIT, OpenAQProvider
from app.integrations.regions import CITY_CENTRES

GREEK_MU_UNIT = f"{chr(0x03BC)}g/m{chr(0x00B3)}"  # as Open-Meteo writes it
MICRO_SIGN_UNIT = f"{chr(0x00B5)}g/m{chr(0x00B3)}"  # as OpenAQ writes it
NOW = datetime(2026, 11, 23, 12, 30, tzinfo=UTC)
API_KEY = "openaq-key-must-not-leak"

Handler = Callable[[httpx.Request], httpx.Response]


def _resilient(handler: Handler, seen: list[httpx.Request]) -> ResilientClient:
    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    async def no_sleep(_: float) -> None:
        return None

    http = httpx.AsyncClient(transport=httpx.MockTransport(record), base_url="https://p.test")
    return ResilientClient("test", http, RetryPolicy(max_attempts=1), sleep=no_sleep)


def _unix(hours_before_now: int) -> int:
    top = NOW.replace(minute=0)
    return int((top - timedelta(hours=hours_before_now)).timestamp())


# --- Open-Meteo -----------------------------------------------------------------------------


def _open_meteo_body(pm25: list[float | None]) -> dict[str, object]:
    times = [_unix(2), _unix(1), _unix(0), _unix(-1)]  # the last hour is a forecast
    return {
        "latitude": 31.5,
        "longitude": 74.375,
        "hourly_units": {"time": "unixtime", "pm2_5": GREEK_MU_UNIT, "pm10": GREEK_MU_UNIT},
        "hourly": {"time": times, "pm2_5": pm25, "pm10": [90.0, 95.0, 99.0, 101.0]},
    }


def test_open_meteo_queries_only_the_fixed_city_points() -> None:
    seen: list[httpx.Request] = []
    body = _open_meteo_body([80.0, 85.0, 90.0, 95.0])
    provider = OpenMeteoProvider(
        _resilient(lambda r: httpx.Response(200, json=body), seen), clock=lambda: NOW
    )

    asyncio.run(provider.fetch_observations(NOW - timedelta(hours=3)))

    queried = {(r.url.params["latitude"], r.url.params["longitude"]) for r in seen}
    assert queried == {(f"{c.latitude:.4f}", f"{c.longitude:.4f}") for c in CITY_CENTRES}
    params = seen[0].url.params
    assert params["timeformat"] == "unixtime"
    assert params["hourly"] == "pm2_5,pm10"
    assert seen[0].url.path == "/v1/air-quality"


def test_open_meteo_returns_past_hours_only_with_the_reported_unit() -> None:
    seen: list[httpx.Request] = []
    body = _open_meteo_body([80.0, 85.0, 90.0, 95.0])
    provider = OpenMeteoProvider(
        _resilient(lambda r: httpx.Response(200, json=body), seen),
        points=CITY_CENTRES[:1],
        clock=lambda: NOW,
    )

    observations = asyncio.run(provider.fetch_observations(NOW - timedelta(hours=3)))

    assert len(observations) == 6  # 3 past hours x 2 pollutants; the forecast hour is dropped
    assert all(o.observed_at <= NOW for o in observations)
    assert all(o.unit == GREEK_MU_UNIT for o in observations)
    pm25 = [o.value for o in observations if o.pollutant is Pollutant.PM25]
    assert pm25 == [80.0, 85.0, 90.0]


def test_open_meteo_values_pass_the_validator_and_nulls_are_rejected() -> None:
    seen: list[httpx.Request] = []
    body = _open_meteo_body([None, 85.0, 90.0, 95.0])
    provider = OpenMeteoProvider(
        _resilient(lambda r: httpx.Response(200, json=body), seen),
        points=CITY_CENTRES[:1],
        clock=lambda: NOW,
    )
    service = AirIngestionService(provider, timedelta(hours=3))

    report = asyncio.run(service.ingest(NOW - timedelta(hours=3), NOW))

    assert len(report.accepted) == 5  # the Greek-mu unit is accepted as micrograms per m3
    assert [r.reason for r in report.rejected] == [RejectionReason.MISSING_VALUE]
    assert report.source_suspect is False


def test_open_meteo_forecast_keeps_the_current_and_later_hours_at_the_city_points() -> None:
    seen: list[httpx.Request] = []
    body = _open_meteo_body([80.0, 85.0, 90.0, 95.0])
    provider = OpenMeteoProvider(
        _resilient(lambda r: httpx.Response(200, json=body), seen), clock=lambda: NOW
    )
    assert isinstance(provider, ForecastProvider)

    forecasts = asyncio.run(provider.fetch_forecast())

    queried = {(r.url.params["latitude"], r.url.params["longitude"]) for r in seen}
    assert queried == {(f"{c.latitude:.4f}", f"{c.longitude:.4f}") for c in CITY_CENTRES}
    assert seen[0].url.params["forecast_days"] == "2"
    assert "past_days" not in seen[0].url.params
    assert len(forecasts) == len(CITY_CENTRES) * 2 * 2  # current and next hour x 2 pollutants
    assert {f.valid_at for f in forecasts} == {
        NOW.replace(minute=0),
        NOW.replace(minute=0) + timedelta(hours=1),
    }
    assert all(f.issued_at == NOW for f in forecasts)  # Open-Meteo gives no run time
    assert provider.model == "cams_global"
    pm25 = sorted({f.value for f in forecasts if f.pollutant is Pollutant.PM25 and f.value})
    assert pm25 == [90.0, 95.0]


def test_open_meteo_caps_the_look_back_at_92_days() -> None:
    seen: list[httpx.Request] = []
    body = _open_meteo_body([1.0, 1.0, 1.0, 1.0])
    provider = OpenMeteoProvider(
        _resilient(lambda r: httpx.Response(200, json=body), seen),
        points=CITY_CENTRES[:1],
        clock=lambda: NOW,
    )

    asyncio.run(provider.fetch_observations(NOW - timedelta(days=400)))

    assert seen[0].url.params["past_days"] == "92"


def test_open_meteo_rejects_a_malformed_response() -> None:
    seen: list[httpx.Request] = []
    body = _open_meteo_body([1.0, 2.0])  # arrays of different lengths
    provider = OpenMeteoProvider(
        _resilient(lambda r: httpx.Response(200, json=body), seen),
        points=CITY_CENTRES[:1],
        clock=lambda: NOW,
    )

    with pytest.raises(ProviderError) as caught:
        asyncio.run(provider.fetch_observations(NOW - timedelta(hours=3)))
    assert caught.value.reason == "unexpected_response"


# --- OpenAQ ---------------------------------------------------------------------------------


def _location(location_id: int, *, with_coordinates: bool = True) -> dict[str, object]:
    return {
        "id": location_id,
        "name": f"Station {location_id}",
        "coordinates": {"latitude": 31.5, "longitude": 74.3} if with_coordinates else None,
        "licenses": [{"id": 33, "name": "CC BY 4.0", "attribution": {"name": "X"}}],
        "sensors": [
            {"id": location_id * 10 + 1, "parameter": {"name": "pm25", "units": MICRO_SIGN_UNIT}},
            {"id": location_id * 10 + 2, "parameter": {"name": "o3", "units": "ppb"}},
        ],
    }


def _hour(hours_before_now: int, value: float | None) -> dict[str, object]:
    start = datetime.fromtimestamp(_unix(hours_before_now), tz=UTC)
    return {
        "value": value,
        "parameter": {"name": "pm25", "units": MICRO_SIGN_UNIT},
        "period": {
            "datetimeFrom": {"utc": start.isoformat(), "local": start.isoformat()},
            "datetimeTo": {"utc": (start + timedelta(hours=1)).isoformat()},
        },
    }


def _openaq_server(locations: list[dict[str, object]]) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v3/locations":
            return httpx.Response(200, json={"meta": {}, "results": locations})
        if request.url.path.endswith("/hours"):
            return httpx.Response(200, json={"results": [_hour(2, 140.0), _hour(1, 150.0)]})
        return httpx.Response(404)

    return handler


def _openaq(handler: Handler, seen: list[httpx.Request]) -> OpenAQProvider:
    return OpenAQProvider(
        _resilient(handler, seen),
        SecretStr(API_KEY),
        cities=CITY_CENTRES[:1],
        clock=lambda: NOW,
    )


def test_openaq_implements_the_provider_interface() -> None:
    assert isinstance(_openaq(_openaq_server([]), []), AirQualityProvider)


def test_openaq_finds_stations_by_city_box_with_the_key_in_a_header_only() -> None:
    seen: list[httpx.Request] = []
    provider = _openaq(_openaq_server([_location(7), _location(8, with_coordinates=False)]), seen)

    stations = asyncio.run(provider.list_stations())

    assert [s.source_station_id for s in stations] == ["openaq-7"]
    assert stations[0].licence_ids == ("33",)
    request = seen[0]
    assert request.headers["X-API-Key"] == API_KEY
    assert API_KEY not in str(request.url)
    assert set(request.url.params) == {"bbox", "limit", "page"}  # no user coordinates


def test_openaq_reads_every_page_of_locations() -> None:
    seen: list[httpx.Request] = []
    full_page = [_location(i) for i in range(1, PAGE_LIMIT + 1)]

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        return httpx.Response(200, json={"results": full_page if page == 1 else [_location(999)]})

    stations = asyncio.run(_openaq(handler, seen).list_stations())

    assert [r.url.params["page"] for r in seen] == ["1", "2"]
    assert len(stations) == PAGE_LIMIT + 1


def test_openaq_observations_pass_the_validator() -> None:
    seen: list[httpx.Request] = []
    provider = _openaq(_openaq_server([_location(7)]), seen)
    service = AirIngestionService(provider, timedelta(hours=3))

    report = asyncio.run(service.ingest(NOW - timedelta(hours=3), NOW))

    assert [o.value_ug_m3 for o in report.accepted] == [140.0, 150.0]
    assert {o.source_station_id for o in report.accepted} == {"openaq-7"}
    assert report.rejected == ()
    hours_requests = [r for r in seen if r.url.path.endswith("/hours")]
    assert [r.url.path for r in hours_requests] == ["/v3/sensors/71/hours"]  # pm25 sensor only


def test_openaq_errors_do_not_leak_the_api_key() -> None:
    seen: list[httpx.Request] = []
    provider = _openaq(lambda r: httpx.Response(401), seen)

    with pytest.raises(ProviderError) as caught:
        asyncio.run(provider.list_stations())

    assert caught.value.reason == "http_401"
    assert API_KEY not in str(caught.value)
