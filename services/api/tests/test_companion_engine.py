"""Pure companion rules: referral first on TB treatment, % of personal best, clock skew."""

from datetime import UTC, datetime, timedelta

import pytest

from app.domains.companion.engine import (
    MAX_CLOCK_SKEW,
    care_referral_first,
    is_in_the_future,
    pct_personal_best,
)
from app.domains.companion.schemas import TbHistory

NOW = datetime(2026, 11, 28, 9, 0, tzinfo=UTC)


HISTORIES: list[tuple[TbHistory, bool]] = [
    ("on_treatment", True),
    ("never", False),
    ("treated_lt_2y", False),
    ("treated_ge_2y", False),
    ("unknown", False),
]


@pytest.mark.safety_case("S49")
@pytest.mark.parametrize(("tb_history", "first"), HISTORIES)
def test_care_and_referral_come_first_on_tb_treatment(tb_history: TbHistory, first: bool) -> None:
    assert care_referral_first(tb_history) is first


@pytest.mark.parametrize(
    ("reading", "best", "pct"),
    [(400, 500, 80), (333, 500, 67), (500, None, None), (500, 0, None), (900, 400, None)],
)
def test_percent_of_personal_best(reading: int, best: int | None, pct: int | None) -> None:
    assert pct_personal_best(reading, best) == pct


@pytest.mark.safety_case("S26")
def test_a_reading_from_the_future_beyond_clock_skew_is_refused() -> None:
    assert not is_in_the_future(NOW + MAX_CLOCK_SKEW, NOW)
    assert is_in_the_future(NOW + MAX_CLOCK_SKEW + timedelta(seconds=1), NOW)
    assert not is_in_the_future(NOW - timedelta(days=3), NOW)
