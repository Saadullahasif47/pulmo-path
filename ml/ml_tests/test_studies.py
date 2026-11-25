"""Replay-day strata (DEC-15) and the Urdu comprehension pass rules (DEC-18, DEC-19), on small
hand-made inputs."""

import json
from datetime import date
from pathlib import Path

import pytest

from studies import comprehension as comp
from studies import replay_strata as strata


def test_us_aqi_categories_use_the_2024_breakpoints_on_truncated_means() -> None:
    cases = {
        9.0: "good",
        9.09: "good",  # truncated to 9.0
        9.1: "moderate",
        35.49: "moderate",
        35.5: "unhealthy_for_sensitive_groups",
        55.5: "unhealthy",
        125.5: "very_unhealthy",
        225.4: "very_unhealthy",
        225.5: "hazardous",
    }
    assert {value: strata.us_aqi_category(value) for value in cases} == cases


def test_who_interim_target_bands() -> None:
    cases = {25.0: "at_or_below_it4", 25.1: "it4_to_it3", 37.5: "it4_to_it3"}
    cases |= {50.0: "it3_to_it2", 75.0: "it2_to_it1", 75.1: "above_it1"}
    assert {value: strata.who_band(value) for value in cases} == cases


def test_terciles_are_within_season_and_city() -> None:
    rows = [("Lahore", date(2023, 11, d), float(v)) for d, v in ((1, 30), (2, 10), (3, 20))]
    rows += [("Lahore", date(2024, 11, 1), 500.0), ("Multan", date(2023, 11, 1), 1.0)]

    found = {(d.city, d.day): d.tercile for d in strata.stratify(rows)}

    assert [found[("Lahore", date(2023, 11, d))] for d in (1, 2, 3)] == [3, 1, 2]
    assert found[("Lahore", date(2024, 11, 1))] == 1  # alone in its season
    assert strata.season_of(date(2024, 1, 31)) == "2023-24"


def test_the_strata_command_writes_labels_and_a_summary(tmp_path: Path) -> None:
    header = "city,date_pkt,pm25_mean_ug_m3,pm25_hours,pm10_mean_ug_m3,pm10_hours,x"
    lines = [header, "Lahore,2023-11-01,80.0,24,1,24,true", "Lahore,2023-11-02,,10,,10,"]
    (tmp_path / "daily.csv").write_text("\n".join(lines) + "\n")

    assert strata.main(["--daily", str(tmp_path / "daily.csv"), "--out", str(tmp_path)]) == 0

    summary = json.loads((tmp_path / "strata.json").read_text())
    assert (summary["complete_days"], summary["incomplete_days_left_out"]) == (1, 1)
    assert summary["share_above_punjab_35"] == {"Lahore": 1.0}
    row = (tmp_path / "strata.csv").read_text().splitlines()[1]
    assert row == "Lahore,2023-11-01,80.0,unhealthy,above_it1,1"


def test_red_zone_screens_need_the_bound_both_groups_and_no_dangerous_action() -> None:
    good = comp.screen_result(comp.ScriptGroup(28, 30), comp.ScriptGroup(27, 30), red_zone=True)
    assert good.passed and good.lower_bound == pytest.approx(0.816, abs=5e-4)

    weak_group = comp.screen_result(comp.ScriptGroup(30, 30), comp.ScriptGroup(26, 30), True)
    assert weak_group.lower_bound > 0.80 and not weak_group.groups_ok and not weak_group.passed

    danger = comp.screen_result(comp.ScriptGroup(30, 30), comp.ScriptGroup(30, 30), True, 1)
    assert not danger.passed
    assert not comp.screen_result(comp.ScriptGroup(27, 30), comp.ScriptGroup(27, 30), True).passed


def test_other_screens_and_the_minimum_counts() -> None:
    assert comp.screen_result(comp.ScriptGroup(25, 30), comp.ScriptGroup(25, 30), False).passed
    assert not comp.screen_result(comp.ScriptGroup(24, 30), comp.ScriptGroup(25, 30), False).passed
    assert (comp.minimum_correct(60, 0.80), comp.minimum_correct(60, 0.70)) == (55, 50)
    with pytest.raises(ValueError):
        comp.minimum_correct(5, 0.80)
    with pytest.raises(ValueError):
        comp.ScriptGroup(31, 30)
    with pytest.raises(ValueError):
        comp.screen_result(comp.ScriptGroup(1, 1), comp.ScriptGroup(1, 1), True, -1)
