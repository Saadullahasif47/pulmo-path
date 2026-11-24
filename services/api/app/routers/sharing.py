"""The patient's clinic shares and caregiver links (transport only; logic in the consent
domain). Revocation takes effect at once (Section 7; F2-F4)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.dependencies import from_state
from app.domains.auth.dependencies import PrincipalDep
from app.domains.consent.schemas import CaregiverLink, ClinicShare
from app.domains.consent.service import SharingService

router = APIRouter(prefix="/me", tags=["sharing"])
SharingDep = Annotated[SharingService, Depends(from_state("sharing", SharingService))]


@router.get("/shares")
async def shares(principal: PrincipalDep, service: SharingDep) -> list[ClinicShare]:
    return await service.shares(principal)


@router.delete("/shares/{share_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_share(
    share_id: uuid.UUID, principal: PrincipalDep, service: SharingDep
) -> Response:
    """Stop sharing with a clinic; the clinic loses access at once."""
    await service.revoke_share(principal, share_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/caregiver-links")
async def caregiver_links(principal: PrincipalDep, service: SharingDep) -> list[CaregiverLink]:
    return await service.caregiver_links(principal)


@router.delete("/caregiver-links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_caregiver_link(
    link_id: uuid.UUID, principal: PrincipalDep, service: SharingDep
) -> Response:
    """Unlink a caregiver; queued alerts to them are cancelled in the same step."""
    await service.revoke_caregiver_link(principal, link_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
