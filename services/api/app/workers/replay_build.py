"""Build the expo and Paper 2 replay dataset from real history (Step 0.15; decision DEC-15).

``python -m app.workers.replay_build --out ml/exposure/replay``

- Days: every day from 1 November to 31 January of 2023-24, 2024-25 and 2025-26, by the
  calendar in Pakistan (UTC+5); all days, none hand-picked.
- Places: Lahore, Faisalabad and Multan, at the fixed city points (never a user's location).
- Source: the Open-Meteo Air Quality API history (CAMS global model, about 45 km grid), labelled
  as model data; every value passes the same validator as live ingestion.
- Daily means need at least 18 of 24 hours (75% completeness); incomplete days have no mean.
  Days are grouped against the Punjab 24-hour PM2.5 standard of 35 micrograms per cubic metre,
  a reference cut-off for analysis, not a clinical threshold.

Writes ``hourly.csv``, ``daily.csv`` and ``manifest.json`` (provenance, counts, file hashes).
"""

import argparse
import asyncio
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from typing import Final

from app.core.config import get_settings
from app.domains.air.schemas import Pollutant, Rejection, Station, ValidatedObservation
from app.domains.air.service import VALIDATOR_VERSION, validate_all
from app.integrations.http import ResilientClient, build_http_client
from app.integrations.open_meteo import SOURCE, OpenMeteoProvider
from app.integrations.regions import CITY_CENTRES

SEASONS: Final = (
    (date(2023, 11, 1), date(2024, 1, 31)),
    (date(2024, 11, 1), date(2025, 1, 31)),
    (date(2025, 11, 1), date(2026, 1, 31)),
)
CITIES: Final = ("Lahore", "Faisalabad", "Multan")
PAKISTAN: Final = timezone(timedelta(hours=5))
MIN_HOURS_PER_DAY: Final = 18
PEQS_PM25_24H: Final = 35.0


@dataclass(frozen=True, slots=True)
class DailyRow:
    city: str
    day: date
    pm25_mean: float | None
    pm25_hours: int
    pm10_mean: float | None
    pm10_hours: int

    @property
    def above_peqs(self) -> bool | None:
        return None if self.pm25_mean is None else self.pm25_mean > PEQS_PM25_24H


def city_points() -> tuple[Station, ...]:
    by_name = {station.name: station for station in CITY_CENTRES}
    return tuple(by_name[name] for name in CITIES)


def in_season(day: date) -> bool:
    return any(start <= day <= end for start, end in SEASONS)


def daily_rows(accepted: Sequence[ValidatedObservation], names: dict[str, str]) -> list[DailyRow]:
    """Per city and Pakistan day: mean PM2.5 and PM10 with their hour counts."""
    values: defaultdict[tuple[str, date, Pollutant], list[float]] = defaultdict(list)
    for obs in accepted:
        day = obs.observed_at.astimezone(PAKISTAN).date()
        if in_season(day):
            values[(names[obs.source_station_id], day, obs.pollutant)].append(obs.value_ug_m3)
    keys = sorted({(city, day) for city, day, _ in values})

    def mean(series: list[float]) -> float | None:
        return round(sum(series) / len(series), 2) if len(series) >= MIN_HOURS_PER_DAY else None

    return [
        DailyRow(
            city,
            day,
            mean(values[(city, day, Pollutant.PM25)]),
            len(values[(city, day, Pollutant.PM25)]),
            mean(values[(city, day, Pollutant.PM10)]),
            len(values[(city, day, Pollutant.PM10)]),
        )
        for city, day in keys
    ]


def render_hourly(accepted: Sequence[ValidatedObservation], names: dict[str, str]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["city", "observed_at_utc", "pollutant", "value_ug_m3"])
    rows = sorted(
        (names[o.source_station_id], o.observed_at, o.pollutant.value, o.value_ug_m3)
        for o in accepted
        if in_season(o.observed_at.astimezone(PAKISTAN).date())
    )
    for city, observed_at, pollutant, value in rows:
        writer.writerow([city, observed_at.strftime("%Y-%m-%dT%H:%M:%SZ"), pollutant, value])
    return out.getvalue()


def render_daily(rows: Sequence[DailyRow]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        [
            "city",
            "date_pkt",
            "pm25_mean_ug_m3",
            "pm25_hours",
            "pm10_mean_ug_m3",
            "pm10_hours",
            "pm25_above_peqs_24h",
        ]
    )
    for r in rows:
        above = "" if r.above_peqs is None else str(r.above_peqs).lower()
        pm25 = "" if r.pm25_mean is None else r.pm25_mean
        pm10 = "" if r.pm10_mean is None else r.pm10_mean
        writer.writerow([r.city, r.day.isoformat(), pm25, r.pm25_hours, pm10, r.pm10_hours, above])
    return out.getvalue()


async def collect(
    provider: OpenMeteoProvider, now: datetime
) -> tuple[list[ValidatedObservation], list[Rejection]]:
    accepted: list[ValidatedObservation] = []
    rejected: list[Rejection] = []
    for start, end in SEASONS:
        # One UTC day earlier, so the first Pakistan day (from 19:00 UTC) is complete.
        raws = await provider.fetch_history(start - timedelta(days=1), end)
        good, bad = validate_all(raws, now)
        accepted.extend(good)
        rejected.extend(bad)
    return accepted, rejected


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


async def build(out: Path, provider: OpenMeteoProvider, now: datetime) -> dict[str, object]:
    accepted, rejected = await collect(provider, now)
    names = {s.source_station_id: s.name for s in city_points()}
    rows = daily_rows(accepted, names)
    hourly, daily = render_hourly(accepted, names), render_daily(rows)
    out.mkdir(parents=True, exist_ok=True)
    (out / "hourly.csv").write_text(hourly, encoding="utf-8", newline="\n")
    (out / "daily.csv").write_text(daily, encoding="utf-8", newline="\n")
    manifest: dict[str, object] = {
        "step": "0.15",
        "decision": "DEC-15",
        "built_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": {
            "name": SOURCE.name,
            "url": SOURCE.source_url,
            "licence": SOURCE.licence_id,
            "commercial_use_allowed": SOURCE.commercial_use_allowed,
            "attribution": SOURCE.attribution_text,
            "data_kind": "model (CAMS global atmospheric composition, about 45 km grid)",
        },
        "seasons": [[s.isoformat(), e.isoformat()] for s, e in SEASONS],
        "cities": [
            {"name": s.name, "latitude": s.latitude, "longitude": s.longitude}
            for s in city_points()
        ],
        "validator_version": VALIDATOR_VERSION,
        "accepted_values": len(accepted),
        "rejected_values": dict(Counter(r.reason.value for r in rejected)),
        "days": len(rows),
        "complete_days": sum(1 for r in rows if r.pm25_mean is not None),
        "days_above_peqs_pm25": sum(1 for r in rows if r.above_peqs),
        "rules": {
            "daily_mean_min_hours": MIN_HOURS_PER_DAY,
            "peqs_pm25_24h_ug_m3": PEQS_PM25_24H,
            "day_boundary": "Pakistan Standard Time (UTC+5)",
        },
        "files": {"hourly.csv": _sha256(hourly), "daily.csv": _sha256(daily)},
    }
    text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    (out / "manifest.json").write_text(text, encoding="utf-8", newline="\n")
    return manifest


async def _run(out: Path) -> int:
    settings = get_settings()
    http = build_http_client(settings.open_meteo_base_url)
    try:
        provider = OpenMeteoProvider(ResilientClient("open-meteo", http), points=city_points())
        manifest = await build(out, provider, datetime.now(UTC))
    finally:
        await http.aclose()
    print(json.dumps({k: manifest[k] for k in ("accepted_values", "days", "complete_days")}))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the Step 0.15 replay dataset.")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    return asyncio.run(_run(Path(str(args.out))))


if __name__ == "__main__":
    raise SystemExit(main())
