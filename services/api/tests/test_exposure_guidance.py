"""Published smog guidance (EPA-452/F-23-002; EPA 2024 PM2.5 AQI; WHO 2024 Q&A)."""

import asyncio
from datetime import timedelta

import pytest

from app.domains.exposure.guidance import (
    GUIDANCE_VERSION,
    SOURCES,
    Action,
    AqiCategory,
    Tip,
    category,
    guidance_for,
)
from app.domains.exposure.schemas import Activity, Certainty, PlanRequest
from tests.test_planner import HOUR, REQUEST, FakeLookup, _nearest, _planner


@pytest.mark.parametrize(
    ("pm25", "expected"),
    [
        (0.0, AqiCategory.GOOD),
        (9.0, AqiCategory.GOOD),
        (9.09, AqiCategory.GOOD),  # truncated to 9.0 first (EPA)
        (9.1, AqiCategory.MODERATE),
        (35.4, AqiCategory.MODERATE),
        (35.5, AqiCategory.UNHEALTHY_FOR_SENSITIVE_GROUPS),
        (55.4, AqiCategory.UNHEALTHY_FOR_SENSITIVE_GROUPS),
        (55.5, AqiCategory.UNHEALTHY),
        (125.4, AqiCategory.UNHEALTHY),
        (125.5, AqiCategory.VERY_UNHEALTHY),
        (225.4, AqiCategory.VERY_UNHEALTHY),
        (225.5, AqiCategory.HAZARDOUS),
        (900.0, AqiCategory.HAZARDOUS),
    ],
)
def test_epa_2024_pm25_breakpoints(pm25: float, expected: AqiCategory) -> None:
    assert category(pm25) is expected


@pytest.mark.parametrize("bad", [-0.1, float("nan"), float("inf")])
def test_invalid_concentrations_are_refused(bad: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        category(bad)


def test_the_worst_hour_of_the_activity_sets_the_level() -> None:
    found = guidance_for([20.0, 60.0, 30.0])
    assert found.category is AqiCategory.UNHEALTHY and found.pm25_ug_m3 == 60.0
    with pytest.raises(ValueError, match="no forecast hours"):
        guidance_for([])


def test_actions_follow_the_epa_guide_for_each_level() -> None:
    good = guidance_for([5.0])
    assert good.sensitive_groups == good.everyone_else == (Action.GREAT_DAY_ACTIVE,)
    assert good.tips == ()

    moderate = guidance_for([20.0])
    assert moderate.sensitive_groups == (
        Action.CONSIDER_SHORTER_LESS_INTENSE,
        Action.SYMPTOMS_TAKE_IT_EASIER,
    )
    assert moderate.everyone_else == (Action.GREAT_DAY_ACTIVE,)

    usg = guidance_for([40.0])
    assert usg.sensitive_groups[:3] == (
        Action.SHORTER_LESS_INTENSE,
        Action.OK_ACTIVE_MORE_BREAKS,
        Action.WATCH_SYMPTOMS,
    )
    assert usg.everyone_else == ()  # the guide lists no action for others at this level
    assert usg.tips == (Tip.AWAY_FROM_BUSY_ROADS, Tip.INDOOR_PARTICLES)

    very = guidance_for([200.0])
    assert very.sensitive_groups[:2] == (
        Action.AVOID_ALL_OUTDOOR_ACTIVITY,
        Action.RESCHEDULE_OR_INDOORS,
    )
    assert very.everyone_else == (Action.AVOID_LONG_INTENSE, Action.CONSIDER_RESCHEDULE_INDOORS)

    hazardous = guidance_for([300.0])
    assert hazardous.everyone_else == (Action.AVOID_ALL_OUTDOOR_ACTIVITY,)
    assert Action.REMAIN_INDOORS_LOW_ACTIVITY in hazardous.sensitive_groups


@pytest.mark.parametrize("pm25", [40.0, 100.0, 200.0, 300.0])
def test_asthma_and_heart_notes_from_sensitive_level_up(pm25: float) -> None:
    found = guidance_for([pm25])
    assert found.sensitive_groups[-2:] == (
        Action.ASTHMA_ACTION_PLAN,
        Action.HEART_SYMPTOMS_CONTACT_PROVIDER,
    )
    assert Action.ASTHMA_ACTION_PLAN not in found.everyone_else


def test_the_who_mask_note_only_from_unhealthy_up() -> None:
    assert Tip.MASK_RESPIRATOR_ONLY not in guidance_for([40.0]).tips
    for pm25 in (60.0, 200.0, 300.0):
        assert Tip.MASK_RESPIRATOR_ONLY in guidance_for([pm25]).tips


def test_the_planner_returns_guidance_for_the_planned_hours() -> None:
    # The fixture forecast is 100 + 20 h µg/m³ from 12:00; a 90-minute plan from 13:30 overlaps
    # 13:00 and 14:00 (120 and 140), so the worst hour, 140, sets the level.
    request = REQUEST.model_copy(
        update={"start": HOUR + timedelta(hours=1, minutes=30), "duration_min": 90}
    )
    result = asyncio.run(_planner(FakeLookup(_nearest())).compare(request))

    assert result.guidance is not None
    assert result.guidance.aqi_category == "very_unhealthy"
    assert result.guidance.pm25_ug_m3 == 140.0
    assert result.guidance.basis == "highest_hourly_forecast_during_activity"
    assert result.guidance.guidance_version == GUIDANCE_VERSION
    assert result.guidance.sources == list(SOURCES)
    assert "mask_respirator_only" in result.guidance.tips


def test_no_guidance_when_the_planner_abstains() -> None:
    stale = _nearest(issued_at=HOUR - timedelta(hours=10))
    result = asyncio.run(_planner(FakeLookup(stale)).compare(REQUEST))
    assert result.certainty is Certainty.ABSTAIN and result.guidance is None
    assert asyncio.run(_planner(FakeLookup(None)).compare(REQUEST)).guidance is None


def test_no_guidance_when_an_hour_of_the_activity_has_no_forecast() -> None:
    late = PlanRequest(
        start=HOUR + timedelta(hours=7, minutes=30),
        duration_min=60,
        activity=Activity.LIGHT,
        latitude=REQUEST.latitude,
        longitude=REQUEST.longitude,
    )
    result = asyncio.run(_planner(FakeLookup(_nearest())).compare(late))
    assert result.guidance is None
