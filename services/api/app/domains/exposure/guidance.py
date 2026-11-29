"""Published smog guidance for a planned activity (`published-guidance-v1`, 2026-11-29).

Every action comes from a published public-health source, never from LungGuard's own numbers:

- **US EPA, Air Quality Guide for Particle Pollution, EPA-452/F-23-002 (February 2023)**: the
  AQI category and, for each category, the actions for sensitive groups (people with heart or
  lung disease, older adults, children and teenagers, pregnant people, outdoor workers) and for
  everyone else; the asthma and heart-disease notes; the exposure-reduction and indoor tips.
- **US EPA PM2.5 AQI breakpoints (2024 revision)**: good up to 9.0, moderate to 35.4, unhealthy
  for sensitive groups to 55.4, unhealthy to 125.4, very unhealthy to 225.4, hazardous above,
  on the concentration truncated to 0.1 µg/m³.
- **WHO, Air pollution: personal interventions and risk communication (Q&A, 4 October 2024)**:
  the mask note (only a certified, tight-fitting respirator filters fine particles; not
  recommended as a general measure; caution with heart or lung disease) and indoor sources.

The AQI is defined on a 24-hour average; here the category is taken from the highest hourly
forecast value during the planned activity, a protective reading of a forecast (stated in the
response as a limitation). The app shows these codes in the user's language; nothing here
diagnoses, doses or calls any level "safe". Decision log, 2026-11-29: applied before the partner
pulmonologist's review, which can replace any of it through the rule table (gate G2).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

GUIDANCE_VERSION: Final = "published-guidance-v1"
SOURCES: Final = ("epa-452-f-23-002", "epa-pm25-aqi-2024", "who-personal-interventions-2024")


class AqiCategory(StrEnum):
    GOOD = "good"
    MODERATE = "moderate"
    UNHEALTHY_FOR_SENSITIVE_GROUPS = "unhealthy_for_sensitive_groups"
    UNHEALTHY = "unhealthy"
    VERY_UNHEALTHY = "very_unhealthy"
    HAZARDOUS = "hazardous"


# (upper bound of the truncated concentration in µg/m³, category); EPA 2024 PM2.5 breakpoints.
_BREAKPOINTS: Final = (
    (9.0, AqiCategory.GOOD),
    (35.4, AqiCategory.MODERATE),
    (55.4, AqiCategory.UNHEALTHY_FOR_SENSITIVE_GROUPS),
    (125.4, AqiCategory.UNHEALTHY),
    (225.4, AqiCategory.VERY_UNHEALTHY),
)


class Action(StrEnum):
    """One sentence of published guidance; the app holds its text in each language."""

    GREAT_DAY_ACTIVE = "great_day_active"  # EPA: "It's a great day to be active outside."
    CONSIDER_SHORTER_LESS_INTENSE = "consider_shorter_less_intense"
    SYMPTOMS_TAKE_IT_EASIER = "symptoms_take_it_easier"
    SHORTER_LESS_INTENSE = "shorter_less_intense"
    OK_ACTIVE_MORE_BREAKS = "ok_active_more_breaks"
    WATCH_SYMPTOMS = "watch_symptoms"
    ASTHMA_ACTION_PLAN = "asthma_action_plan"
    HEART_SYMPTOMS_CONTACT_PROVIDER = "heart_symptoms_contact_provider"
    AVOID_LONG_INTENSE = "avoid_long_intense"
    CONSIDER_RESCHEDULE_INDOORS = "consider_reschedule_indoors"
    REDUCE_LONG_INTENSE_MORE_BREAKS = "reduce_long_intense_more_breaks"
    AVOID_ALL_OUTDOOR_ACTIVITY = "avoid_all_outdoor_activity"
    RESCHEDULE_OR_INDOORS = "reschedule_or_indoors"
    REMAIN_INDOORS_LOW_ACTIVITY = "remain_indoors_low_activity"


class Tip(StrEnum):
    """Extra published tips shown with the actions."""

    AWAY_FROM_BUSY_ROADS = "away_from_busy_roads"  # EPA: "Exercise away from busy roads."
    INDOOR_PARTICLES = "indoor_particles"  # EPA indoor tips + WHO indoor sources
    MASK_RESPIRATOR_ONLY = "mask_respirator_only"  # WHO mask note
    HEAT_CAUTION = "heat_caution"  # EPA note on staying indoors in extreme heat


@dataclass(frozen=True, slots=True)
class Guidance:
    category: AqiCategory
    pm25_ug_m3: float  # the hourly forecast value the category came from
    sensitive_groups: tuple[Action, ...]
    everyone_else: tuple[Action, ...]
    tips: tuple[Tip, ...]


_SENSITIVE: Final[dict[AqiCategory, tuple[Action, ...]]] = {
    AqiCategory.GOOD: (Action.GREAT_DAY_ACTIVE,),
    AqiCategory.MODERATE: (Action.CONSIDER_SHORTER_LESS_INTENSE, Action.SYMPTOMS_TAKE_IT_EASIER),
    AqiCategory.UNHEALTHY_FOR_SENSITIVE_GROUPS: (
        Action.SHORTER_LESS_INTENSE,
        Action.OK_ACTIVE_MORE_BREAKS,
        Action.WATCH_SYMPTOMS,
    ),
    AqiCategory.UNHEALTHY: (Action.AVOID_LONG_INTENSE, Action.CONSIDER_RESCHEDULE_INDOORS),
    AqiCategory.VERY_UNHEALTHY: (
        Action.AVOID_ALL_OUTDOOR_ACTIVITY,
        Action.RESCHEDULE_OR_INDOORS,
    ),
    AqiCategory.HAZARDOUS: (
        Action.AVOID_ALL_OUTDOOR_ACTIVITY,
        Action.REMAIN_INDOORS_LOW_ACTIVITY,
    ),
}
_EVERYONE: Final[dict[AqiCategory, tuple[Action, ...]]] = {
    AqiCategory.GOOD: (Action.GREAT_DAY_ACTIVE,),
    AqiCategory.MODERATE: (Action.GREAT_DAY_ACTIVE,),  # EPA: "a good day to be active outside"
    AqiCategory.UNHEALTHY_FOR_SENSITIVE_GROUPS: (),  # EPA lists no action for others here
    AqiCategory.UNHEALTHY: (Action.REDUCE_LONG_INTENSE_MORE_BREAKS,),
    AqiCategory.VERY_UNHEALTHY: (Action.AVOID_LONG_INTENSE, Action.CONSIDER_RESCHEDULE_INDOORS),
    AqiCategory.HAZARDOUS: (Action.AVOID_ALL_OUTDOOR_ACTIVITY,),
}
# EPA gives the asthma and heart notes at "unhealthy for sensitive groups"; they are kept at every
# worse level too, since the guide's actions only grow stricter (decision log, 2026-11-29).
_AT_OR_ABOVE_USG: Final = (
    AqiCategory.UNHEALTHY_FOR_SENSITIVE_GROUPS,
    AqiCategory.UNHEALTHY,
    AqiCategory.VERY_UNHEALTHY,
    AqiCategory.HAZARDOUS,
)


def category(pm25_ug_m3: float) -> AqiCategory:
    if not math.isfinite(pm25_ug_m3) or pm25_ug_m3 < 0:
        raise ValueError("PM2.5 must be a finite, non-negative concentration")
    truncated = math.floor(pm25_ug_m3 * 10) / 10
    for upper, name in _BREAKPOINTS:
        if truncated <= upper:
            return name
    return AqiCategory.HAZARDOUS


def guidance_for(hourly_pm25: Sequence[float]) -> Guidance:
    """Guidance for an activity from the forecast values of the hours it overlaps."""
    if not hourly_pm25:
        raise ValueError("no forecast hours for the activity")
    worst = max(hourly_pm25)
    level = category(worst)
    sensitive = _SENSITIVE[level]
    if level in _AT_OR_ABOVE_USG:
        sensitive += (Action.ASTHMA_ACTION_PLAN, Action.HEART_SYMPTOMS_CONTACT_PROVIDER)
    tips: tuple[Tip, ...] = ()
    if level in _AT_OR_ABOVE_USG:
        tips = (Tip.AWAY_FROM_BUSY_ROADS, Tip.INDOOR_PARTICLES)
    if level in (AqiCategory.UNHEALTHY, AqiCategory.VERY_UNHEALTHY, AqiCategory.HAZARDOUS):
        tips += (Tip.MASK_RESPIRATOR_ONLY, Tip.HEAT_CAUTION)
    return Guidance(level, round(worst, 1), sensitive, _EVERYONE[level], tips)
