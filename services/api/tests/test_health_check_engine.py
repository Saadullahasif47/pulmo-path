"""Daily health check: the 7-day trend and the GINA symptom-control questions (fixtures only)."""

from datetime import date, timedelta

import pytest

from app.domains.companion.health_check import Day, asthma_control, trend

TODAY = date(2026, 11, 30)


def _day(
    back: int, score: int = 0, *, waking: bool = False, limited: bool = False, reliever: int = 0
) -> Day:
    return Day(TODAY - timedelta(days=back), score, score > 0, waking, limited, reliever)


def test_the_trend_compares_the_last_7_days_with_the_7_before() -> None:
    worse = [_day(b, 4) for b in range(7)] + [_day(b, 2) for b in range(7, 14)]
    better = [_day(b, 1) for b in range(7)] + [_day(b, 3) for b in range(7, 14)]
    same = [_day(b, 2) for b in range(14)]

    assert trend(worse, TODAY).direction == "worse"
    found = trend(better, TODAY)
    assert found.direction == "better"
    assert (found.last_7_days_average, found.previous_7_days_average) == (1.0, 3.0)
    assert trend(same, TODAY).direction == "same"


def test_no_trend_without_both_weeks() -> None:
    assert trend([_day(0, 3)], TODAY).direction == "not_enough_data"
    assert trend([], TODAY).last_7_days_average is None


def test_well_controlled_when_none_of_the_four_apply() -> None:
    days = [_day(b, 0) for b in range(28)]
    found = asthma_control(days, TODAY)
    assert found is not None and found.control == "well_controlled" and found.days_logged == 28


def test_twice_a_week_is_not_more_than_twice() -> None:
    # 8 symptom days and 8 reliever uses in 28 days = exactly 2 a week: not "more than twice".
    days = [
        _day(b, 1 if b % 7 in (0, 1) else 0, reliever=1 if b % 7 in (0, 1) else 0)
        for b in range(28)
    ]
    found = asthma_control(days, TODAY)
    assert found is not None
    assert not found.daytime_symptoms_more_than_twice_a_week
    assert not found.reliever_more_than_twice_a_week
    assert found.control == "well_controlled"


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"waking": True}, "partly_controlled"),
        ({"waking": True, "limited": True}, "partly_controlled"),
        ({"waking": True, "limited": True, "reliever": 2}, "uncontrolled"),
        ({"waking": True, "limited": True, "reliever": 2, "score": 2}, "uncontrolled"),
    ],
)
def test_one_or_two_is_partly_three_or_four_uncontrolled(
    changes: dict[str, object], expected: str
) -> None:
    score = int(changes.get("score", 0))  # type: ignore[call-overload]  # fixture values
    reliever = int(changes.get("reliever", 0))  # type: ignore[call-overload]  # fixture values
    days = [_day(b, score, reliever=reliever) for b in range(28)]
    days[0] = _day(
        0,
        score,
        waking=bool(changes.get("waking")),
        limited=bool(changes.get("limited")),
        reliever=reliever,
    )
    found = asthma_control(days, TODAY)
    assert found is not None and found.control == expected


def test_no_control_answer_from_too_few_days_or_old_days() -> None:
    assert asthma_control([_day(b, 3) for b in range(13)], TODAY) is None
    assert asthma_control([_day(b, 3) for b in range(30, 60)], TODAY) is None
