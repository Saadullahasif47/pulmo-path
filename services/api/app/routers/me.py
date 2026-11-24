"""The signed-in user's own account and device sessions (Section 11 item 7)."""

import uuid

from fastapi import APIRouter, Response, status

from app.domains.auth.dependencies import AuthServiceDep, PrincipalDep
from app.domains.auth.schemas import DeviceSession, Me

router = APIRouter(prefix="/me", tags=["me"])


@router.get("")
async def me(principal: PrincipalDep, service: AuthServiceDep) -> Me:
    return await service.me(principal)


@router.get("/sessions")
async def sessions(principal: PrincipalDep, service: AuthServiceDep) -> list[DeviceSession]:
    """Every live device session of this account."""
    return await service.sessions(principal)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(
    session_id: uuid.UUID, principal: PrincipalDep, service: AuthServiceDep
) -> Response:
    """Sign a device out at once."""
    await service.revoke_device(principal, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
