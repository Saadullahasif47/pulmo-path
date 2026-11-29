"""The patient's lung profile and peak-flow log (transport only; companion domain)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.dependencies import from_state
from app.domains.auth.dependencies import PrincipalDep
from app.domains.companion.schemas import (
    LungProfile,
    LungProfileUpdate,
    PeakFlowEntry,
    PeakFlowReading,
    PeakFlowSaved,
    RespiratoryProfile,
    RespiratoryProfileUpdate,
    SymptomCheckIn,
    SymptomHistory,
    SymptomSaved,
)
from app.domains.companion.service import MAX_RECENT_READINGS, CompanionService

router = APIRouter(prefix="/me", tags=["companion"])
CompanionDep = Annotated[CompanionService, Depends(from_state("companion", CompanionService))]


@router.get("/lung-profile")
async def lung_profile(principal: PrincipalDep, service: CompanionDep) -> LungProfile:
    """TB history and its source. ``care_referral_first`` is true on TB treatment (REF-001)."""
    return await service.lung_profile(principal)


@router.put("/lung-profile")
async def set_lung_profile(
    body: LungProfileUpdate, principal: PrincipalDep, service: CompanionDep
) -> LungProfile:
    """Record the patient's own TB history (always a self-report)."""
    return await service.set_tb_history(principal, body)


@router.get("/respiratory-profile")
async def respiratory_profile(principal: PrincipalDep, service: CompanionDep) -> RespiratoryProfile:
    """Conditions, smoking, smoke exposure, triggers, inhaler kinds and current symptoms, with
    ``sensitive_group`` (EPA) and ``tb_test_advised`` (WHO symptom screen)."""
    return await service.respiratory_profile(principal)


@router.put("/respiratory-profile")
async def set_respiratory_profile(
    body: RespiratoryProfileUpdate, principal: PrincipalDep, service: CompanionDep
) -> RespiratoryProfile:
    """Record the patient's own answers (self-reports; no doses are asked or stored)."""
    return await service.set_respiratory_profile(principal, body)


@router.post("/symptoms", status_code=status.HTTP_201_CREATED)
async def add_symptoms(
    body: SymptomCheckIn, principal: PrincipalDep, service: CompanionDep, response: Response
) -> SymptomSaved:
    """Store a daily health check. The same ``client_event_id`` again stores nothing new (200)."""
    saved = await service.add_symptoms(principal, body)
    if saved.status == "already_stored":
        response.status_code = status.HTTP_200_OK
    return saved


@router.get("/symptoms")
async def symptom_history(principal: PrincipalDep, service: CompanionDep) -> SymptomHistory:
    """The last 4 weeks of check-ins (newest first), the 7-day trend and, for people who report
    asthma, the GINA symptom-control check."""
    return await service.symptom_history(principal)


@router.post("/peak-flow", status_code=status.HTTP_201_CREATED)
async def add_peak_flow(
    body: PeakFlowEntry, principal: PrincipalDep, service: CompanionDep, response: Response
) -> PeakFlowSaved:
    """Store a reading. Sending the same ``client_event_id`` again stores nothing new (200)."""
    saved = await service.add_peak_flow(principal, body)
    if saved.status == "already_stored":
        response.status_code = status.HTTP_200_OK
    return saved


@router.get("/peak-flow")
async def peak_flow(
    principal: PrincipalDep,
    service: CompanionDep,
    limit: Annotated[int, Query(ge=1, le=MAX_RECENT_READINGS)] = 30,
) -> list[PeakFlowReading]:
    """Recent readings, newest measurement first."""
    return await service.recent_peak_flow(principal, limit)
