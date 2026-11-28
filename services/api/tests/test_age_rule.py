"""The sign-up age rule (S23): adults 18+ only, from the birth year."""

import pytest

from app.domains.auth.age import AgeDecision, check_age


@pytest.mark.safety_case("S23")
@pytest.mark.parametrize(
    ("birth_year", "confirms", "decision"),
    [
        (1990, False, AgeDecision.ADULT),
        (2007, False, AgeDecision.ADULT),  # 19 this year: certainly 18+
        (2008, False, AgeDecision.CONFIRMATION_NEEDED),  # 18 this year: may still be 17
        (2008, True, AgeDecision.ADULT),
        (2009, True, AgeDecision.UNDER_18),  # confirming cannot override the year
        (2026, False, AgeDecision.UNDER_18),
        (2027, False, AgeDecision.INVALID_YEAR),
        (1899, False, AgeDecision.INVALID_YEAR),
    ],
)
def test_age_from_the_birth_year(birth_year: int, confirms: bool, decision: AgeDecision) -> None:
    assert check_age(birth_year, confirms, current_year=2026) is decision
