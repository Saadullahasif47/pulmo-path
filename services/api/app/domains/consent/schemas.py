"""Models for shares and caregiver links (Section 7; schema design Section 4)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

SharePermission = Literal["view_reports", "set_action_plan", "set_personal_best"]
CaregiverPermission = Literal["view_alerts", "view_status"]


class ClinicShare(BaseModel):
    id: uuid.UUID
    clinic_id: uuid.UUID
    clinic_name: str
    permissions: list[SharePermission]
    shared_at: datetime


class CaregiverLink(BaseModel):
    id: uuid.UUID
    caregiver_id: uuid.UUID
    permissions: list[CaregiverPermission]
    created_at: datetime


class ClinicPatient(BaseModel):
    """What a clinician sees in the clinic's list: the share, not health data."""

    patient_id: uuid.UUID
    share_id: uuid.UUID
    permissions: list[SharePermission]
    shared_at: datetime
