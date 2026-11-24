"""Clinician views of a clinic (MFA required; every access audited)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.core.dependencies import from_state
from app.domains.auth.dependencies import PrincipalDep, client_ip
from app.domains.consent.schemas import ClinicPatient
from app.domains.consent.service import SharingService

router = APIRouter(prefix="/clinics", tags=["clinics"])
SharingDep = Annotated[SharingService, Depends(from_state("sharing", SharingService))]


@router.get("/{clinic_id}/patients")
async def clinic_patients(
    clinic_id: uuid.UUID, request: Request, principal: PrincipalDep, service: SharingDep
) -> list[ClinicPatient]:
    """Patients with an active share with this clinic."""
    return await service.clinic_patients(principal, clinic_id, client_ip(request))
