"""Planner ranking stability across the activity-weight ranges (spec Section 8; Paper 2).

Hourly values here are labelled fixtures (plan Section 2.4), not data.
"""

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from app.domains.air.schemas import Pollutant
from app.domains.exposure.engine import ACTIVITY_WEIGHTS
from app.domains.exposure.schemas import Activity, HourlySeries, OutdoorOption, SourceKind
from app.domains.exposure.sensitivity import (
    WEIGHT_RANGES,
    corner_weights,
    ranking,
    share,
    stability,
)
from app.workers import replay_weight_stability as worker

HOUR = datetime(2026, 11, 28, 2, tzinfo=UTC)  # 07:00 in Pakistan


def _series(values: list[float]) -> HourlySeries:
    return HourlySeries(
        Pollutant.PM25,
        "fixture",
        SourceKind.OBSERVATION,
        {HOUR + timedelta(hours=h): v for h, v in enumerate(values)},
    )


def _plan(activity: Activity = Activity.MODERATE, minutes: int = 60) -> OutdoorOption:
    return OutdoorOption(HOUR, timedelta(minutes=minutes), activity)


def test_corners_cover_every_low_high_combination_with_rest_as_reference() -> None:
    corners = corner_weights(WEIGHT_RANGES["adult_group_means"])

    assert len(corners) == 8
    assert all(c[Activity.REST] == 1.0 for c in corners)
    assert {c[Activity.LIGHT] for c in corners} == {2.40, 2.86}
    assert {c[Activity.VIGOROUS] for c in corners} == {9.40, 11.90}
    # The method's weights (medians of the group means) lie inside the means range; the
    # 95th-percentile range is lower for light (2.08-2.46 against 2.6), as the spec reports.
    for activity, (low, high) in WEIGHT_RANGES["adult_group_means"].items():
        assert low <= ACTIVITY_WEIGHTS[activity] <= high
    low, high = WEIGHT_RANGES["percentile_95"][Activity.LIGHT]
    assert high < ACTIVITY_WEIGHTS[Activity.LIGHT]


def test_ranking_orders_options_by_index_with_ties_in_display_order() -> None:
    # Resting, 60 minutes from hour 0: planned 100 (position 0), later at hour 1 is 50 (1),
    # later at hour 2 is 200 (2), shorter (30 minutes of 100) is 50 (3): the tie at 50 keeps the
    # display order, later before shorter.
    order = ranking(_plan(Activity.REST), _series([100.0, 50.0, 200.0]), ACTIVITY_WEIGHTS)

    assert order == (1, 3, 0, 2)


def test_when_only_the_air_differs_the_ranking_never_depends_on_the_weights() -> None:
    # Resting has no lighter option: every option is the same activity.
    found = stability(_plan(Activity.REST), _series([80.0, 120.0, 40.0, 90.0]))

    assert found.top_kind == "later"
    assert all(found.top_stable.values()) and all(found.ranking_stable.values())


def test_a_close_call_between_resting_and_later_flips_within_the_means_range() -> None:
    # Moderate, 60 minutes: "lighter: rest" now is 100 x 1.0 = 100; moderate one hour later is
    # 17 x 5.8 = 98.6, the lowest under the method's weights. At moderate's upper mean weight 6.28
    # it is 106.8 and resting wins; within the 95th-percentile range (up to 5.85, 99.45) it does
    # not flip.
    found = stability(_plan(Activity.MODERATE), _series([100.0, 17.0]))

    assert found.top_kind == "later"
    assert found.top_stable == {"adult_group_means": False, "percentile_95": True}
    assert found.ranking_stable["adult_group_means"] is False


def test_no_data_means_no_ranking_and_never_stable() -> None:
    found = stability(_plan(), _series([]))

    assert (found.options, found.top_kind) == (0, None)
    assert not any(found.top_stable.values())
    assert share([]) is None and share([True, False]) == 0.5


def _replay(folder: Path) -> None:
    folder.mkdir(parents=True)
    hourly = ["city,observed_at_utc,pollutant,value_ug_m3"]
    start = datetime(2025, 11, 30, 19, tzinfo=UTC)  # 00:00 on 1 December in Pakistan
    for h in range(24):
        at = (start + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
        hourly.append(f"Lahore,{at},pm25,{100 + 10 * (h % 5)}")
        hourly.append(f"Lahore,{at},pm10,200")
    (folder / "hourly.csv").write_text("\n".join(hourly) + "\n", encoding="utf-8")
    (folder / "strata.csv").write_text(
        "city,date_pkt,pm25_mean_ug_m3,us_aqi_pm25,who_2021,tercile\n"
        "Lahore,2025-12-01,120.0,unhealthy,above_it1,2\n",
        encoding="utf-8",
    )


def test_the_worker_reports_every_group_from_the_replay_files(tmp_path: Path) -> None:
    _replay(tmp_path / "replay")
    out = tmp_path / "out"

    assert worker.main(["--replay", str(tmp_path / "replay"), "--out", str(out)]) == 0

    result = json.loads((out / "weight_stability.json").read_text(encoding="utf-8"))
    assert result["city_days"] == 1 and result["plans_per_day"] == 27
    assert result["overall"]["scenarios"] == 27
    assert set(result["by"]["activity"]) == {"light", "moderate", "vigorous"}
    assert set(result["by"]["us_aqi_pm25"]) == {"unhealthy"}
    assert sum(result["overall"]["lowest_index_option_kind"].values()) == 27
    table = (out / "weight_stability.md").read_text(encoding="utf-8")
    assert "| **All** | 27 |" in table and "CAMS model data" in table
    for name in ("weight_stability.md", "weight_stability.json"):
        assert b"\r" not in (out / name).read_bytes()  # LF on every platform


def test_a_day_series_holds_only_that_pakistan_day() -> None:
    hourly = {
        datetime(2025, 11, 30, 18, tzinfo=UTC): 1.0,
        datetime(2025, 11, 30, 19, tzinfo=UTC): 2.0,
    }

    series = worker.day_series(hourly, date(2025, 12, 1))

    assert list(series.values_ug_m3.values()) == [2.0]


def test_the_worker_needs_the_replay_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert worker.main(["--replay", str(tmp_path), "--out", str(tmp_path / "o")]) == 1
    assert "strata.csv" in capsys.readouterr().err
