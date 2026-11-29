"""Lung profile (TB history) and peak-flow log models (Master Plan Sections 5.4b and 8).

The patient reports TB history themself; a clinician-confirmed value is set only through a share
(later). Peak-flow readings are stored as entered; which readings are implausible and the zones
they fall in are clinician-set (rules PEF-001, AP-001; pending G2), so nothing is judged here.
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

# Plan Section 5.4b item 1, verbatim categories (schema lung_profiles.tb_history).
TbHistory = Literal["never", "on_treatment", "treated_lt_2y", "treated_ge_2y", "unknown"]
TbHistorySource = Literal["self_report", "clinician_confirmed"]

# Physical bounds of the schema (peak_flow_logs.pef_l_min), not a clinical plausibility range.
PefLitresPerMinute = Annotated[int, Field(ge=50, le=900)]


class LungProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tb_history: TbHistory


class LungProfile(BaseModel):
    tb_history: TbHistory
    tb_history_source: TbHistorySource
    # REF-001: on TB treatment, the care and referral message comes before any smog guidance.
    care_referral_first: bool
    updated_at: datetime | None


class PeakFlowEntry(BaseModel):
    """A reading from the phone. ``client_event_id`` makes a retried upload harmless (S24)."""

    model_config = ConfigDict(extra="forbid")

    client_event_id: uuid.UUID
    measured_at: AwareDatetime
    pef_l_min: PefLitresPerMinute


class PeakFlowReading(BaseModel):
    id: uuid.UUID
    client_event_id: uuid.UUID
    measured_at: datetime
    received_at: datetime
    pef_l_min: int
    pct_personal_best: int | None


class PeakFlowSaved(BaseModel):
    reading: PeakFlowReading
    status: Literal["stored", "already_stored"]


# --- Respiratory profile (migration 0008; decision log 2026-11-29) ---

Condition = Literal[
    "asthma",
    "copd",
    "bronchiectasis",
    "post_tb_lung_disease",
    "interstitial_lung_disease",
    "other_lung_disease",
    "heart_disease",
    "diabetes",
]
Smoking = Literal["never", "former", "current", "unknown"]
SmokeExposure = Literal["secondhand_smoke", "biomass_cooking"]
Trigger = Literal["smoke", "dust", "cold_air", "exercise", "strong_smells", "pollen"]
Inhaler = Literal["reliever", "preventer"]  # the kind only; doses are never asked or stored
Symptom = Literal[
    "cough",
    "breathlessness",
    "wheeze",
    "chest_tightness",
    "phlegm",
    "cough_2_weeks_or_more",
    "coughing_blood",
    "fever",
    "night_sweats",
    "weight_loss",
]


class RespiratoryProfileUpdate(BaseModel):
    """The patient's own answers; every list holds each code at most once."""

    model_config = ConfigDict(extra="forbid")

    conditions: list[Condition] = Field(default_factory=list, max_length=8)
    smoking: Smoking = "unknown"
    smoke_exposure: list[SmokeExposure] = Field(default_factory=list, max_length=2)
    triggers: list[Trigger] = Field(default_factory=list, max_length=6)
    inhalers: list[Inhaler] = Field(default_factory=list, max_length=2)
    symptoms: list[Symptom] = Field(default_factory=list, max_length=10)


class RespiratoryProfile(BaseModel):
    conditions: list[Condition]
    smoking: Smoking
    smoke_exposure: list[SmokeExposure]
    triggers: list[Trigger]
    inhalers: list[Inhaler]
    symptoms: list[Symptom]
    symptoms_reported_at: datetime | None
    # EPA's sensitive groups: people with heart or lung disease (EPA-452/F-23-002).
    sensitive_group: bool
    # WHO TB symptom screen: any sign means a TB test is advised (decision log, 2026-11-29).
    tb_test_advised: bool
    updated_at: datetime | None


# --- Daily health check (migration 0010; decision log 2026-11-30) ---

SymptomLevel = Annotated[int, Field(ge=0, le=3)]  # none, mild, moderate, severe


class SymptomCheckIn(BaseModel):
    """One check-in from the phone; ``client_event_id`` makes a retried upload harmless (S24)."""

    model_config = ConfigDict(extra="forbid")

    client_event_id: uuid.UUID
    logged_at: AwareDatetime
    wheeze: SymptomLevel
    cough: SymptomLevel
    breathlessness: SymptomLevel
    chest_tightness: SymptomLevel
    night_waking: bool
    activity_limited: bool
    reliever_uses: int = Field(ge=0, le=50)  # times used for symptoms; never a dose


class SymptomEntry(BaseModel):
    id: uuid.UUID
    client_event_id: uuid.UUID
    logged_at: datetime
    wheeze: int
    cough: int
    breathlessness: int
    chest_tightness: int
    night_waking: bool
    activity_limited: bool
    reliever_uses: int
    score: int  # the four symptoms added up, 0-12


class SymptomTrend(BaseModel):
    direction: Literal["better", "same", "worse", "not_enough_data"]
    last_7_days_average: float | None
    previous_7_days_average: float | None


class AsthmaControlOut(BaseModel):
    """GINA 2026 symptom-control questions over the past 4 weeks (cited, not copied)."""

    control: Literal["well_controlled", "partly_controlled", "uncontrolled"]
    daytime_symptoms_more_than_twice_a_week: bool
    any_night_waking: bool
    reliever_more_than_twice_a_week: bool
    any_activity_limitation: bool
    days_logged: int


class SymptomHistory(BaseModel):
    entries: list[SymptomEntry]  # newest first, up to 28 days
    trend: SymptomTrend
    asthma_control: AsthmaControlOut | None  # only for people who report asthma


class SymptomSaved(BaseModel):
    entry: SymptomEntry
    status: Literal["stored", "already_stored"]
