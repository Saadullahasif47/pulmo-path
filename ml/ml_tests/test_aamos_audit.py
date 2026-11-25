"""AAMOS-00 feasibility check (Step 0.16; DEC-16, DEC-17): event dating, episodes, the
peak-flow proxy, coverage, missing values and the Riley sample size, on tiny hand-made files in
the AAMOS-00 layout (not the real data)."""

import csv
import json
import math
from collections.abc import Sequence
from pathlib import Path

import pytest

from risk import aamos_audit as audit


def _csv(path: Path, header: list[str], rows: Sequence[Sequence[object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


WEEKLY = ["user_key", "date", "weekly_er", "weekly_hospital", "weekly_oral"]


def _weekly(rows: list[list[object]]) -> list[dict[str, str]]:
    return [dict(zip(WEEKLY, map(str, row), strict=True)) for row in rows]


def test_missing_values_are_none_not_zero() -> None:
    assert audit.number("NA") is None
    assert audit.number("") is None
    assert audit.number(None) is None
    assert audit.number("-3") == -3.0


def test_weekly_events_are_dated_by_days_ago_and_steroids_more_than_usual() -> None:
    events = audit.weekly_events(
        _weekly(
            [[101, 14, -3, 0, 1], [101, 21, 0, -1, 3], [102, 7, 0, 0, 2], [102, 14, 0, 0, "NA"]]
        )
    )

    assert [(e.user, e.day, e.kind) for e in events] == [
        ("101", 11, "emergency_visit"),
        ("101", 20, "hospital_admission"),
        ("101", 20, "oral_steroids_more_than_usual"),
    ]


def test_episodes_follow_dec_16_and_the_conservative_rule_merges_consecutive_weeks() -> None:
    events = [audit.Event("101", day, "oral_steroids_more_than_usual") for day in (6, 13, 20, 40)]

    assert audit.episodes(events) == {"101": [6, 13, 20, 40]}  # each 7 or more days apart
    assert audit.episodes(events, audit.CONSERVATIVE_GAP_DAYS) == {"101": [6, 40]}
    same_week = [
        audit.Event("102", 5, "emergency_visit"),
        audit.Event("102", 9, "hospital_admission"),
    ]
    assert audit.episodes(same_week) == {"102": [5]}


def _dataset(root: Path) -> None:
    info = ["user_key", "phase2_start", "phase2_end", "pef_best", "severity"]
    _csv(
        root / "anonym_aamos00_patient_info.csv",
        info,
        [[101, 0, 9, 500, "Mild"], [102, 0, 9, "NA", "Severe"]],
    )
    _csv(
        root / "anonym_aamos00_weeklyquestionnaire.csv",
        WEEKLY,
        [[101, 7, -2, 0, 3], [102, 7, 0, 0, 1]],
    )
    _csv(
        root / "anonym_aamos00_dailyquestionnaire.csv",
        ["user_key", "date"],
        [[101, d] for d in range(10)] + [[102, d] for d in range(5)],
    )
    _csv(
        root / "anonym_aamos00_peakflow.csv",
        ["user_key", "date", "pef_max"],
        [[101, 1, 380], [101, 2, 390], [101, 3, 450], [102, 1, 300]],  # 101: 2 days below 400
    )
    _csv(root / "anonym_aamos00_smartinhaler.csv", ["user_key", "date"], [[101, 3]])
    _csv(root / "anonym_aamos00_environment.csv", ["user_key", "date"], [[101, 1], [102, 1]])


def test_the_audit_reports_coverage_outcomes_and_feasibility(tmp_path: Path) -> None:
    _dataset(tmp_path)

    summary = audit.audit(tmp_path)

    assert summary["participants"] == 2
    coverage = summary["coverage"]
    assert isinstance(coverage, dict)
    assert coverage["daily_questionnaire"]["median_share_of_days"] == 0.75  # 1.0 and 0.5
    pef = summary["peak_flow_vs_stated_best"]
    assert isinstance(pef, dict)
    assert (pef["readings"], pef["median_share_of_best"]) == (3, 0.78)  # 102's best is NA
    proxy = summary["primary_outcome_proxy"]
    assert isinstance(proxy, dict)
    assert proxy["event_reports"] == {"emergency_visit": 1, "oral_steroids_more_than_usual": 1}
    assert proxy["independent_episodes"] == 1  # days 5 and 6: one episode
    feasibility = summary["feasibility"]
    assert isinstance(feasibility, dict) and feasibility["model_development_supported"] is False
    assert (feasibility["participant_days"], feasibility["outcome_days"]) == (15, 5)  # days 0-4
    assert "not counted" in str(summary["moderate_events"])
    proxy_pef = summary["peak_flow_proxy"]
    assert isinstance(proxy_pef, dict) and proxy_pef["independent_episodes"] == 1


def test_the_command_writes_the_report_and_its_figures(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    _dataset(tmp_path / "data")

    assert audit.main(["--data", str(tmp_path / "data"), "--out", str(tmp_path / "out")]) == 0
    report = (tmp_path / "out" / "aamos00_audit.md").read_text(encoding="utf-8")
    assert "model development is not supported" in report
    assert "AAMOS-00 study" in report  # the depositors' acknowledgement
    figures = json.loads((tmp_path / "out" / "aamos00_audit.json").read_text(encoding="utf-8"))
    assert figures["step"] == "0.16"


def test_malformed_summaries_are_refused() -> None:
    with pytest.raises(TypeError):
        audit.render({"feasibility": [], "primary_outcome_proxy": {}, "follow_up_days": {}})


def test_peak_flow_proxy_needs_two_consecutive_low_days() -> None:
    info = [{"user_key": "1", "pef_best": "500"}]
    rows = [
        {"user_key": "1", "date": str(d), "pef_max": str(v)}
        for d, v in ((1, 390), (3, 390), (4, 390), (5, 380), (9, 450))
    ]

    assert [e.day for e in audit.pef_proxy_events(info, rows)] == [3]  # day 1 stands alone


def test_riley_sample_size_matches_the_published_formulas() -> None:
    # Riley et al. BMJ 2020: outcome proportion 0.5, 10 predictors, max R2_CS 0.75.
    size = audit.riley_sample_size(0.5, 10, r2_share=0.1)

    assert size.max_r2_cs == pytest.approx(0.75, abs=1e-4)
    r2 = 0.075
    expected_1 = 10 / ((0.9 - 1) * math.log(1 - r2 / 0.9))
    assert size.n_shrinkage == math.ceil(expected_1)
    assert size.n_intercept == math.ceil((1.959964 / 0.05) ** 2 * 0.25)  # 385
    assert size.required_n == max(size.n_shrinkage, size.n_optimism, size.n_intercept)
    assert size.required_events == math.ceil(size.required_n * 0.5)
    with pytest.raises(ValueError):
        audit.riley_sample_size(0.0, 8)
