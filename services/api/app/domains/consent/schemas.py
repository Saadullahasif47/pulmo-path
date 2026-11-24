"""Models for consents, shares and caregiver links (Sections 7 and 11; schema design 4)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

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


Language = Literal["ur-PK", "ur-Latn-PK", "en-PK"]
# Share and caregiver consents are created and withdrawn with their share or link.
DirectConsentType = Literal["app_terms", "research", "xray_processing", "session_location"]
ConsentType = Literal[
    "app_terms",
    "research",
    "xray_processing",
    "session_location",
    "caregiver_share",
    "clinic_share",
]


class ConsentDocument(BaseModel):
    consent_type: ConsentType
    version: str
    language: Language
    title: str
    body: str
    body_sha256: str
    published_at: datetime


class ConsentDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent_type: DirectConsentType
    document_version: Annotated[str, StringConstraints(min_length=1, max_length=20)]
    language: Language
    granted: bool


class ConsentRecord(BaseModel):
    id: uuid.UUID
    consent_type: ConsentType
    document_version: str
    granted: bool
    granted_at: datetime
    withdrawn_at: datetime | None
