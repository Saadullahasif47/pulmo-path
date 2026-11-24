"""Step 0.15 replay dataset builder (DEC-15), against a fake Open-Meteo server."""

import asyncio
import csv
import hashlib
import io
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from app.domains.air.schemas import Pollutant, ValidatedObservation
from app.integrations.http import ResilientClient, RetryPolicy
from app.integrations.open_meteo import OpenMeteoProvider
from app.workers import replay_build

GREEK_MU_UNIT = f"{chr(0x03BC)}g/m{chr(0x00B3)}"
NOW = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)


def _fake_server(seen: list[httpx.Request], missing_hours: int = 0) -> ResilientClient:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        first = date.fromisoformat(request.url.params["start_date"])
        last = date.fromisoformat(request.url.params["end_date"])
        start = datetime.combine(first, datetime.min.time(), UTC)
        hours = int((last - first).days + 1) * 24
        times = [int((start + timedelta(hours=h)).timestamp()) for h in range(hours)]
        pm25: list[float | None] = [40.0] * hours
        for h in range(missing_hours):
            pm25[h] = None  # the model has gaps; the validator rejects them
        body = {
            "hourly_units": {"time": "unixtime", "pm2_5": GREEK_MU_UNIT, "pm10": GREEK_MU_UNIT},
            "hourly": {"time": times, "pm2_5": pm25, "pm10": [80.0] * hours},
        }
        return httpx.Response(200, json=body)

    async def no_sleep(_: float) -> None:
        return None

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://p.test")
    return ResilientClient("open-meteo", http, RetryPolicy(max_attempts=1), sleep=no_sleep)


def _provider(seen: list[httpx.Request], missing_hours: int = 0) -> OpenMeteoProvider:
    return OpenMeteoProvider(
        _fake_server(seen, missing_hours), points=replay_build.city_points(), clock=lambda: NOW
    )


def test_history_asks_for_whole_days_at_the_city_points_and_never_the_future() -> None:
    seen: list[httpx.Request] = []
    provider = _provider(seen)

    observations = asyncio.run(provider.fetch_history(date(2026, 11, 23), date(2026, 11, 25)))

    assert [r.url.params["latitude"] for r in seen] == ["31.5204", "31.4504", "30.1575"]
    assert {r.url.params["start_date"] for r in seen} == {"2026-11-23"}
    assert "past_days" not in seen[0].url.params
    assert max(o.observed_at for o in observations) <= NOW
    with pytest.raises(ValueError):
        asyncio.run(provider.fetch_history(date(2026, 1, 2), date(2026, 1, 1)))


def test_the_replay_files_follow_dec_15_and_hash_into_the_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(replay_build, "SEASONS", ((date(2025, 11, 1), date(2025, 11, 2)),))
    seen: list[httpx.Request] = []

    manifest = asyncio.run(replay_build.build(tmp_path, _provider(seen, missing_hours=8), NOW))

    # Fetched from one UTC day early, so 1 November in Pakistan (from 19:00 UTC) is complete.
    assert {r.url.params["start_date"] for r in seen} == {"2025-10-31"}
    daily = list(csv.DictReader(io.StringIO((tmp_path / "daily.csv").read_text())))
    assert [(d["city"], d["date_pkt"]) for d in daily] == [
        (city, day)
        for city in ("Faisalabad", "Lahore", "Multan")
        for day in ("2025-11-01", "2025-11-02")
    ]
    assert {d["pm25_mean_ug_m3"] for d in daily} == {"40.0"}
    assert {d["pm25_above_peqs_24h"] for d in daily} == {"true"}
    assert manifest["rejected_values"] == {"missing_value": 24}  # 8 gaps x 3 cities
    assert manifest["decision"] == "DEC-15"
    files = manifest["files"]
    assert isinstance(files, dict)
    for name in ("hourly.csv", "daily.csv"):
        assert files[name] == hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
    assert json.loads((tmp_path / "manifest.json").read_text()) == manifest


def test_days_with_too_few_hours_get_no_mean() -> None:
    names = {"city-lahore": "Lahore"}
    observations = [
        ValidatedObservation(
            "city-lahore",
            datetime(2025, 11, 1, 19, tzinfo=UTC) + timedelta(hours=h),
            Pollutant.PM25,
            20.0,
            "x",
            "v",
        )
        for h in range(17)  # 17 of 24 hours on 2 November (Pakistan)
    ]

    rows = replay_build.daily_rows(observations, names)

    assert [(r.day, r.pm25_hours, r.pm25_mean, r.above_peqs) for r in rows] == [
        (date(2025, 11, 2), 17, None, None)
    ]
