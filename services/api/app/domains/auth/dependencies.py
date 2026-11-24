"""FastAPI dependencies for the authenticated caller (ADR-003 items 5 and 8)."""

import ipaddress
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.dependencies import from_state
from app.core.errors import AppError
from app.core.principal import Principal
from app.domains.auth.service import AuthService

_bearer = HTTPBearer(auto_error=False, description="Access token from sign-in or refresh")


auth_service = from_state("auth", AuthService)


def client_ip(request: Request) -> str | None:
    """The peer address if it is a valid IP (it is stored in INET columns), else None."""
    if request.client is None:
        return None
    try:
        return str(ipaddress.ip_address(request.client.host))
    except ValueError:
        return None


async def current_principal(
    service: Annotated[AuthService, Depends(auth_service)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError("unauthenticated", "Authentication is required.", status_code=401)
    return await service.authenticate(credentials.credentials)


AuthServiceDep = Annotated[AuthService, Depends(auth_service)]
PrincipalDep = Annotated[Principal, Depends(current_principal)]
