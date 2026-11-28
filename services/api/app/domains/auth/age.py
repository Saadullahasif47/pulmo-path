"""Adults only (Intended Use v1, Section 2.1; safety case S23): the sign-up age rule.

Only the birth year is collected (schema ``users.birth_year``; less personal data than a date of
birth). With a year alone, someone who turns 18 this year may still be 17, so in that one year the
person must also confirm that they are 18 or older. Pure function, no I/O.
"""

from enum import StrEnum
from typing import Final

MINIMUM_AGE: Final = 18
EARLIEST_BIRTH_YEAR: Final = 1900


class AgeDecision(StrEnum):
    ADULT = "adult"
    CONFIRMATION_NEEDED = "confirmation_needed"
    UNDER_18 = "under_18"
    INVALID_YEAR = "invalid_year"


def check_age(birth_year: int, confirms_adult: bool, current_year: int) -> AgeDecision:
    if not EARLIEST_BIRTH_YEAR <= birth_year <= current_year:
        return AgeDecision.INVALID_YEAR
    years = current_year - birth_year
    if years < MINIMUM_AGE:
        return AgeDecision.UNDER_18
    if years == MINIMUM_AGE and not confirms_adult:
        return AgeDecision.CONFIRMATION_NEEDED
    return AgeDecision.ADULT
