"""Data-subject requests: export, correction, deletion, research withdrawal (Section 11 item 17)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status

from app.core.dependencies import from_state
from app.domains.auth.dependencies import PrincipalDep, client_ip
from app.domains.auth.schemas import DataRequest, DataRequestCreate
from app.domains.auth.service import DataRequestService

router = APIRouter(prefix="/me/data-requests", tags=["data-requests"])
RequestsDep = Annotated[
    DataRequestService, Depends(from_state("data_requests", DataRequestService))
]


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def submit(
    body: DataRequestCreate, request: Request, principal: PrincipalDep, service: RequestsDep
) -> DataRequest:
    """Record a request. A deletion request ends access and every session at once."""
    return await service.submit(principal, body, client_ip(request))


@router.get("")
async def requests(principal: PrincipalDep, service: RequestsDep) -> list[DataRequest]:
    return await service.requests(principal)
