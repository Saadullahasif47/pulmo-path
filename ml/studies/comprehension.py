"""Pass rules of the Urdu comprehension test (DEC-18 and DEC-19 as revised on 2026-11-25).

60 participants per screen, 30 reading Urdu script and 30 Roman Urdu. The statistic is the
two-sided 95% Clopper-Pearson lower bound of the share who chose the intended action.

- Red-zone and emergency screens pass when the lower bound is above 80% overall (at least 55/60)
  **and** each script group has at least 90% correct (27/30; a consistency check, not an 80%
  claim) **and** nobody chose an action the pulmonologist defined in advance as dangerous.
- Other screens pass when the lower bound is above 70% (at least 50/60).

A failed screen is rewritten and retested on new participants. Testing many screens at 95%
gives some false passes; the report says so (or a family-wise adjustment is used for red-zone
screens).
"""

import math
from dataclasses import dataclass
from typing import Final

from xray.metrics.inference import clopper_pearson

RED_ZONE_LOWER_BOUND: Final = 0.80
OTHER_LOWER_BOUND: Final = 0.70
GROUP_SHARE: Final = 0.90  # 27 of 30


@dataclass(frozen=True, slots=True)
class ScriptGroup:
    correct: int
    participants: int

    def __post_init__(self) -> None:
        if self.participants <= 0 or not 0 <= self.correct <= self.participants:
            raise ValueError("need 0 <= correct <= participants and participants > 0")


@dataclass(frozen=True, slots=True)
class ScreenResult:
    red_zone: bool
    correct: int
    participants: int
    lower_bound: float
    groups_ok: bool
    dangerous_actions: int
    passed: bool


def screen_result(
    urdu: ScriptGroup, roman: ScriptGroup, red_zone: bool, dangerous_actions: int = 0
) -> ScreenResult:
    if dangerous_actions < 0:
        raise ValueError("dangerous actions cannot be negative")
    correct = urdu.correct + roman.correct
    participants = urdu.participants + roman.participants
    lower, _ = clopper_pearson(correct, participants)
    if red_zone:
        groups_ok = all(
            g.correct >= math.ceil(GROUP_SHARE * g.participants - 1e-9) for g in (urdu, roman)
        )
        passed = lower > RED_ZONE_LOWER_BOUND and groups_ok and dangerous_actions == 0
    else:
        groups_ok = True
        passed = lower > OTHER_LOWER_BOUND
    return ScreenResult(
        red_zone, correct, participants, lower, groups_ok, dangerous_actions, passed
    )


def minimum_correct(participants: int, lower_bound: float) -> int:
    """The fewest correct answers whose two-sided 95% lower bound is above ``lower_bound``."""
    for correct in range(participants + 1):
        if clopper_pearson(correct, participants)[0] > lower_bound:
            return correct
    raise ValueError(f"no count out of {participants} clears {lower_bound}")
