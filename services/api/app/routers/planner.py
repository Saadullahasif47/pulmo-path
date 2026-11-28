"""Smog Planner: compare a planned outdoor activity with its alternatives (transport only)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.dependencies import from_state
from app.domains.auth.dependencies import PrincipalDep
from app.domains.exposure.schemas import PlanComparison, PlanRequest
from app.domains.exposure.service import PlannerService

router = APIRouter(prefix="/planner", tags=["planner"])
PlannerDep = Annotated[PlannerService, Depends(from_state("planner", PlannerService))]


@router.post("/compare")
async def compare_plan(
    body: PlanRequest, principal: PrincipalDep, service: PlannerDep
) -> PlanComparison:
    """Relative exposure index of the planned activity and of later, shorter, lighter and indoor
    options, with certainty and the data source. Signed-in users only; nothing is stored, and
    the location is rounded to about 100 m before use."""
    del principal  # sign-in is required; the comparison does not depend on who asks
    return await service.compare(body)
