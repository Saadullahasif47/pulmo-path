"""Request and response models for sign-in, sessions and MFA (Section 11 item 13)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.security.passwords import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH

PhoneNumber = Annotated[str, StringConstraints(pattern=r"^\+[1-9]\d{7,14}$")]
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]
Password = Annotated[
    str, StringConstraints(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)
]
OtpCode = Annotated[str, StringConstraints(pattern=r"^\d{6}$")]
Platform = Literal["android", "ios", "web"]
# Checked against the current year by the age rule (app.domains.auth.age, S23).
BirthYear = Annotated[int, Field(ge=1900, le=2100)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DeviceInfo(_Strict):
    label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    platform: Platform


class OtpRequest(_Strict):
    phone: PhoneNumber


class OtpRequestAccepted(BaseModel):
    status: Literal["sent"] = "sent"


class OtpSignIn(_Strict):
    phone: PhoneNumber
    code: OtpCode
    device: DeviceInfo
    # Required the first time a number signs in (sign-up), ignored afterwards (S23).
    birth_year: BirthYear | None = None
    confirms_adult: bool = False


class PasswordRegistration(_Strict):
    email: Email
    password: Password
    device: DeviceInfo
    # Required (422 birth_year_required); optional in the schema so older clients get a clear
    # error instead of a contract break.
    birth_year: BirthYear | None = None
    # Needed only when the person turns 18 this year (S23).
    confirms_adult: bool = False


class PasswordSignIn(_Strict):
    email: Email
    password: Annotated[str, StringConstraints(min_length=1, max_length=MAX_PASSWORD_LENGTH)]
    device: DeviceInfo


class RefreshRequest(_Strict):
    refresh_token: Annotated[str, StringConstraints(min_length=20, max_length=200)]


class TokenPair(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Access-token lifetime in seconds")
    refresh_token: str
    session_id: uuid.UUID


class DeviceSession(BaseModel):
    id: uuid.UUID
    label: str | None
    platform: Platform | None
    created_at: datetime
    last_seen_at: datetime | None
    expires_at: datetime
    current: bool


class TotpSetup(BaseModel):
    secret: str = Field(description="Base32 secret for manual entry")
    otpauth_uri: str


class TotpCode(_Strict):
    code: OtpCode


class Me(BaseModel):
    id: uuid.UUID
    phone: str | None
    email: str | None
    preferred_language: Literal["ur-PK", "ur-Latn-PK", "en-PK"]
    mfa_enabled: bool
    session_mfa_verified: bool


DataRequestType = Literal["export", "delete", "correct", "withdraw_research"]


class DataRequestCreate(_Strict):
    """A data-subject request (Section 11 item 17). ``notes`` says what to correct."""

    request_type: DataRequestType
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None


class DataRequest(BaseModel):
    id: uuid.UUID
    request_type: DataRequestType
    status: Literal["received", "in_progress", "completed", "rejected"]
    received_at: datetime
    completed_at: datetime | None
