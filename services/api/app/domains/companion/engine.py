"""Pure rules of the companion domain (ADR-001): no I/O, no clinical thresholds.

Only what the plan states outright is decided here: being on TB treatment puts the care and
referral message first (rule REF-001, Section 5.4b item 4), and a peak-flow reading is expressed
as a percentage of the clinician-set personal best when one exists.
"""

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Final

from app.domains.companion.schemas import Condition, Symptom, TbHistory

# Allowed difference between the phone's clock and ours (S26: a skewed clock is never trusted).
MAX_CLOCK_SKEW: Final = timedelta(minutes=5)

# Schema bound of peak_flow_logs.pct_personal_best; outside it no percentage is stored.
MAX_PCT_PERSONAL_BEST: Final = 200


def care_referral_first(tb_history: TbHistory) -> bool:
    return tb_history == "on_treatment"


def pct_personal_best(pef_l_min: int, personal_best: int | None) -> int | None:
    """``round(100 * reading / personal best)``, or None without a personal best or out of range."""
    if personal_best is None or personal_best <= 0:
        return None
    pct = round(100 * pef_l_min / personal_best)
    return pct if 0 <= pct <= MAX_PCT_PERSONAL_BEST else None


def is_in_the_future(measured_at: datetime, now: datetime) -> bool:
    return measured_at > now + MAX_CLOCK_SKEW


# EPA "sensitive groups" include people with heart or lung disease (EPA-452/F-23-002, 2023).
LUNG_OR_HEART: Final[frozenset[Condition]] = frozenset(
    {
        "asthma",
        "copd",
        "bronchiectasis",
        "post_tb_lung_disease",
        "interstitial_lung_disease",
        "other_lung_disease",
        "heart_disease",
    }
)

# WHO TB screening by symptoms: a cough for two weeks or more, coughing blood, fever, night sweats
# or weight loss (WHO consolidated guidelines on tuberculosis, Module 2: screening, 2021). Any one
# of them means a TB test is advised; this never says that a person has TB.
TB_SIGNS: Final[frozenset[Symptom]] = frozenset(
    {"cough_2_weeks_or_more", "coughing_blood", "fever", "night_sweats", "weight_loss"}
)


def sensitive_group(conditions: Iterable[Condition]) -> bool:
    return any(condition in LUNG_OR_HEART for condition in conditions)


def tb_test_advised(symptoms: Iterable[Symptom]) -> bool:
    return any(symptom in TB_SIGNS for symptom in symptoms)
