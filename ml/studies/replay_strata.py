"""Strata of the smog replay days (decision DEC-15 as revised on 2026-11-25).

``python -m studies.replay_strata --daily ml/exposure/replay/daily.csv --out ml/exposure/replay``

Every complete city-day (daily mean PM2.5 from at least 18 hours) gets three labels:

- **US AQI PM2.5 category**, from the 24-hour mean truncated to 0.1 micrograms per cubic metre
  (US EPA, PM2.5 breakpoints revised 2024): good up to 9.0; moderate 9.1-35.4; unhealthy for
  sensitive groups 35.5-55.4; unhealthy 55.5-125.4; very unhealthy 125.5-225.4; hazardous from
  225.5.
- **WHO 2021 24-hour interim-target band**: at or below IT-4 (25); above IT-4 up to IT-3 (37.5);
  above IT-3 up to IT-2 (50); above IT-2 up to IT-1 (75); above IT-1.
- **Season-city tercile** (1 lowest, 3 highest) of the daily mean within its season and city,
  ties broken by date.

The Punjab 35 micrograms per cubic metre standard is reported only as the share of days above it.
None of these cut-offs is a clinical threshold or drives advice; they only group days for the
analysis. Values are CAMS model data (``README.md`` in the replay folder).
"""

import argparse
import csv
import io
import json
import math
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Final

US_AQI_PM25: Final = (  # (upper bound of the truncated 24-hour mean, category)
    (9.0, "good"),
    (35.4, "moderate"),
    (55.4, "unhealthy_for_sensitive_groups"),
    (125.4, "unhealthy"),
    (225.4, "very_unhealthy"),
)
US_AQI_TOP: Final = "hazardous"
WHO_INTERIM: Final = ((25.0, "at_or_below_it4"), (37.5, "it4_to_it3"), (50.0, "it3_to_it2"))
WHO_BANDS: Final = (*WHO_INTERIM, (75.0, "it2_to_it1"))
WHO_TOP: Final = "above_it1"
PUNJAB_PM25_24H: Final = 35.0


def us_aqi_category(pm25: float) -> str:
    truncated = math.floor(pm25 * 10 + 1e-9) / 10
    for upper, name in US_AQI_PM25:
        if truncated <= upper:
            return name
    return US_AQI_TOP


def who_band(pm25: float) -> str:
    for upper, name in WHO_BANDS:
        if pm25 <= upper:
            return name
    return WHO_TOP


def season_of(day: date) -> str:
    """Winter seasons run 1 November to 31 January: ``2023-24`` and so on."""
    start = day.year if day.month >= 11 else day.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


@dataclass(frozen=True, slots=True)
class StratifiedDay:
    city: str
    day: date
    pm25: float
    us_aqi: str
    who: str
    tercile: int


def stratify(rows: Sequence[tuple[str, date, float]]) -> list[StratifiedDay]:
    groups: defaultdict[tuple[str, str], list[tuple[str, date, float]]] = defaultdict(list)
    for row in rows:
        groups[(season_of(row[1]), row[0])].append(row)
    tercile: dict[tuple[str, date], int] = {}
    for members in groups.values():
        ordered = sorted(members, key=lambda r: (r[2], r[1]))
        for rank, (city, day, _) in enumerate(ordered):
            tercile[(city, day)] = 1 + (3 * rank) // len(ordered)
    return [
        StratifiedDay(city, day, pm25, us_aqi_category(pm25), who_band(pm25), tercile[(city, day)])
        for city, day, pm25 in sorted(rows)
    ]


def read_daily(text: str) -> tuple[list[tuple[str, date, float]], int]:
    """(complete city-days, incomplete days left out) from the replay ``daily.csv``."""
    complete, incomplete = [], 0
    for row in csv.DictReader(io.StringIO(text)):
        value = row["pm25_mean_ug_m3"]
        if value == "":
            incomplete += 1
            continue
        complete.append((row["city"], date.fromisoformat(row["date_pkt"]), float(value)))
    return complete, incomplete


def render(days: Sequence[StratifiedDay]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["city", "date_pkt", "pm25_mean_ug_m3", "us_aqi_pm25", "who_2021", "tercile"])
    for d in days:
        writer.writerow([d.city, d.day.isoformat(), d.pm25, d.us_aqi, d.who, d.tercile])
    return out.getvalue()


def summary(days: Sequence[StratifiedDay], incomplete: int) -> dict[str, object]:
    by_city: defaultdict[str, list[StratifiedDay]] = defaultdict(list)
    for d in days:
        by_city[d.city].append(d)
    return {
        "decision": "DEC-15 (revised 2026-11-25)",
        "complete_days": len(days),
        "incomplete_days_left_out": incomplete,
        "us_aqi_pm25": dict(sorted(Counter(d.us_aqi for d in days).items())),
        "who_2021": dict(sorted(Counter(d.who for d in days).items())),
        "share_above_punjab_35": {
            city: round(sum(d.pm25 > PUNJAB_PM25_24H for d in members) / len(members), 3)
            for city, members in sorted(by_city.items())
        },
        "note": "Grouping cut-offs for analysis only; not clinical thresholds; CAMS model data.",
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stratify the smog replay days (DEC-15).")
    parser.add_argument("--daily", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    rows, incomplete = read_daily(Path(str(args.daily)).read_text(encoding="utf-8"))
    days = stratify(rows)
    out = Path(str(args.out))
    out.mkdir(parents=True, exist_ok=True)
    (out / "strata.csv").write_text(render(days), encoding="utf-8", newline="\n")
    text = json.dumps(summary(days, incomplete), indent=2, sort_keys=True) + "\n"
    (out / "strata.json").write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
