"""Daily health check: the trend and the GINA asthma control check (decision log 2026-11-30).

Pure rules, no I/O. Two summaries of the person's own check-ins:

- **Trend:** the average daily symptom score (wheeze, cough, breathlessness and chest tightness,
  each 0-3, so 0-12) over the last 7 days against the 7 days before. Only the direction is
  stated, from the averages as they are; no clinical cut-off is applied.
- **Asthma symptom control** (for people who report asthma): the four questions of the Global
  Initiative for Asthma's symptom-control assessment over the past 4 weeks (GINA 2026 Strategy
  Report; cited, not copied): daytime symptoms more than twice a week, any night waking, reliever
  needed for symptoms more than twice a week, any activity limitation. None of them: well
  controlled; one or two: partly controlled; three or four: uncontrolled. Weekly rates come from
  the days the person logged; with fewer than 14 logged days in the 4 weeks no answer is given.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final, Literal

WINDOW_DAYS: Final = 28  # GINA's "past 4 weeks"
MIN_DAYS_FOR_CONTROL: Final = 14
TIMES_PER_WEEK: Final = 2  # GINA: "more than twice a week" (adults and adolescents)

Direction = Literal["better", "same", "worse", "not_enough_data"]
Control = Literal["well_controlled", "partly_controlled", "uncontrolled"]


@dataclass(frozen=True, slots=True)
class Day:
    """One day's answers; the latest check-in of a day stands for that day."""

    on: date
    score: int  # 0-12
    any_daytime_symptom: bool
    night_waking: bool
    activity_limited: bool
    reliever_uses: int


@dataclass(frozen=True, slots=True)
class Trend:
    direction: Direction
    last_7_days_average: float | None
    previous_7_days_average: float | None


@dataclass(frozen=True, slots=True)
class AsthmaControl:
    control: Control
    daytime_symptoms_more_than_twice_a_week: bool
    any_night_waking: bool
    reliever_more_than_twice_a_week: bool
    any_activity_limitation: bool
    days_logged: int


def _average(days: Sequence[Day]) -> float | None:
    return round(sum(d.score for d in days) / len(days), 1) if days else None


def trend(days: Sequence[Day], today: date) -> Trend:
    last = [d for d in days if today - timedelta(days=6) <= d.on <= today]
    previous = [d for d in days if today - timedelta(days=13) <= d.on <= today - timedelta(days=7)]
    now, before = _average(last), _average(previous)
    if now is None or before is None:
        return Trend("not_enough_data", now, before)
    direction: Direction = "same" if now == before else ("worse" if now > before else "better")
    return Trend(direction, now, before)


def asthma_control(days: Sequence[Day], today: date) -> AsthmaControl | None:
    window = [d for d in days if today - timedelta(days=WINDOW_DAYS - 1) <= d.on <= today]
    if len(window) < MIN_DAYS_FOR_CONTROL:
        return None
    per_week = 7 / len(window)
    daytime = sum(d.any_daytime_symptom for d in window) * per_week > TIMES_PER_WEEK
    reliever = sum(d.reliever_uses for d in window) * per_week > TIMES_PER_WEEK
    waking = any(d.night_waking for d in window)
    limited = any(d.activity_limited for d in window)
    count = sum((daytime, waking, reliever, limited))
    control: Control = (
        "well_controlled" if count == 0 else "partly_controlled" if count <= 2 else "uncontrolled"
    )
    return AsthmaControl(control, daytime, waking, reliever, limited, len(window))
