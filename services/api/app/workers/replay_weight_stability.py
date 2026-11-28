"""Paper 2 groundwork: planner ranking stability across the activity-weight ranges.

``python -m app.workers.replay_weight_stability --replay ml/exposure/replay``
``--out ml/results/paper2``

Pre-specified (2026-11-28, before any result): every complete city-day of the replay set (828);
27 planned activities per day (start 07:00, 12:00 or 17:00 Pakistan time; 30, 60 or 90 minutes;
light, moderate or vigorous); each plan sees only its own Pakistan calendar day of hourly PM2.5,
so "later" options end at midnight. Stability is computed by ``app.domains.exposure.sensitivity``
and reported overall and by activity, city and US AQI PM2.5 stratum. The replay values are CAMS
model data, not station measurements (replay README).
"""

import argparse
import csv
import json
import sys
from collections import defaultdict
from collections.abc import Iterator, Sequence
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from typing import Final

from app.domains.air.schemas import Pollutant
from app.domains.exposure.schemas import Activity, HourlySeries, OutdoorOption, SourceKind
from app.domains.exposure.sensitivity import WEIGHT_RANGES, Stability, share, stability

PKT: Final = timezone(timedelta(hours=5))
STARTS_PKT: Final = (7, 12, 17)
DURATIONS_MIN: Final = (30, 60, 90)
ACTIVITIES: Final = (Activity.LIGHT, Activity.MODERATE, Activity.VIGOROUS)
SOURCE_ID: Final = "open-meteo-cams-replay"


def load_hourly(path: Path) -> dict[str, dict[datetime, float]]:
    values: dict[str, dict[datetime, float]] = defaultdict(dict)
    with path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["pollutant"] == "pm25":
                at = datetime.fromisoformat(row["observed_at_utc"].replace("Z", "+00:00"))
                values[row["city"]][at] = float(row["value_ug_m3"])
    return values


def load_days(path: Path) -> list[tuple[str, date, str]]:
    """(city, Pakistan date, US AQI PM2.5 category) of every complete city-day."""
    with path.open(encoding="utf-8") as handle:
        return [
            (row["city"], date.fromisoformat(row["date_pkt"]), row["us_aqi_pm25"])
            for row in csv.DictReader(handle)
        ]


def day_series(hourly: dict[datetime, float], day: date) -> HourlySeries:
    start = datetime(day.year, day.month, day.day, tzinfo=PKT).astimezone(UTC)
    hours = {start + timedelta(hours=h) for h in range(24)}
    return HourlySeries(
        Pollutant.PM25,
        SOURCE_ID,
        SourceKind.OBSERVATION,
        {at: value for at, value in hourly.items() if at in hours},
    )


def plans(day: date) -> Iterator[OutdoorOption]:
    for hour in STARTS_PKT:
        for minutes in DURATIONS_MIN:
            for activity in ACTIVITIES:
                start = datetime(day.year, day.month, day.day, hour, tzinfo=PKT)
                yield OutdoorOption(start, timedelta(minutes=minutes), activity)


def _summary(results: Sequence[Stability]) -> dict[str, object]:
    kinds: dict[str, int] = defaultdict(int)
    for r in results:
        kinds[r.top_kind or "none"] += 1
    return {
        "scenarios": len(results),
        "top_option_stable": {n: share([r.top_stable[n] for r in results]) for n in WEIGHT_RANGES},
        "ranking_stable": {n: share([r.ranking_stable[n] for r in results]) for n in WEIGHT_RANGES},
        "lowest_index_option_kind": dict(sorted(kinds.items())),
    }


def analyse(replay: Path) -> dict[str, object]:
    hourly = load_hourly(replay / "hourly.csv")
    groups: dict[str, dict[str, list[Stability]]] = {
        "activity": defaultdict(list),
        "city": defaultdict(list),
        "us_aqi_pm25": defaultdict(list),
    }
    everything: list[Stability] = []
    days = load_days(replay / "strata.csv")
    for city, day, category in days:
        series = day_series(hourly[city], day)
        for plan in plans(day):
            found = stability(plan, series)
            everything.append(found)
            groups["activity"][plan.activity.value].append(found)
            groups["city"][city].append(found)
            groups["us_aqi_pm25"][category].append(found)
    return {
        "analysis": "planner ranking stability across the activity-weight ranges (spec Section 8)",
        "pre_specified": "2026-11-28, before any result (app/workers/replay_weight_stability.py)",
        "city_days": len(days),
        "plans_per_day": len(STARTS_PKT) * len(DURATIONS_MIN) * len(ACTIVITIES),
        "weight_ranges": {
            name: {a.value: list(bounds) for a, bounds in ranges.items()}
            for name, ranges in WEIGHT_RANGES.items()
        },
        "overall": _summary(everything),
        "by": {
            group: {key: _summary(values) for key, values in sorted(members.items())}
            for group, members in groups.items()
        },
        "data": (
            "CAMS global model data via Open-Meteo (ml/exposure/replay), not station measurements"
        ),
    }


def _pct(value: object) -> str:
    return f"{100 * value:.1f}%" if isinstance(value, float) else "n/a"


def render(result: dict[str, object]) -> str:
    lines = [
        "# Paper 2 groundwork: planner ranking stability across activity weights",
        "",
        f"Generated by `python -m app.workers.replay_weight_stability`. {result['city_days']} "
        f"city-days x {result['plans_per_day']} planned activities; CAMS model data.",
        "",
        "| Group | Scenarios | Lowest-index option unchanged (means / 95th pct) | "
        "Whole ranking unchanged (means / 95th pct) |",
        "| --- | --- | --- | --- |",
    ]

    def row(label: str, summary: object) -> str:
        assert isinstance(summary, dict)
        top, order = summary["top_option_stable"], summary["ranking_stable"]
        return (
            f"| {label} | {summary['scenarios']} | {_pct(top['adult_group_means'])} / "
            f"{_pct(top['percentile_95'])} | {_pct(order['adult_group_means'])} / "
            f"{_pct(order['percentile_95'])} |"
        )

    lines.append(row("**All**", result["overall"]))
    by = result["by"]
    assert isinstance(by, dict)
    for group, members in by.items():
        for key, summary in members.items():
            lines.append(row(f"{group}: {key}", summary))
    overall = result["overall"]
    assert isinstance(overall, dict)
    lines += [
        "",
        "Lowest-index option under the method's weights, all scenarios: "
        + ", ".join(f"{k} {v}" for k, v in overall["lowest_index_option_kind"].items())
        + ".",
        "",
        "Only options that change the activity (lighter) can change rank when the weights move; "
        "later and shorter options keep the activity, so their order is fixed by the air data.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", required=True, help="folder with hourly.csv and strata.csv")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    replay, out = Path(args.replay), Path(args.out)
    if not (replay / "hourly.csv").is_file() or not (replay / "strata.csv").is_file():
        sys.stderr.write("hourly.csv and strata.csv are needed in --replay\n")
        return 1
    result = analyse(replay)
    out.mkdir(parents=True, exist_ok=True)
    # LF on every platform, so the committed files are byte-identical wherever they are made.
    (out / "weight_stability.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    (out / "weight_stability.md").write_text(render(result), encoding="utf-8", newline="\n")
    sys.stdout.write(json.dumps(result["overall"]) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
