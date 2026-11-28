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
