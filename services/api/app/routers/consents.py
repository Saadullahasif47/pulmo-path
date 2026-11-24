"""Consent documents and the user's consent decisions (transport only; consent domain)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.dependencies import from_state
from app.domains.auth.dependencies import PrincipalDep
from app.domains.consent.schemas import ConsentDecision, ConsentDocument, ConsentRecord, Language
from app.domains.consent.service import ConsentService

router = APIRouter(tags=["consent"])
ConsentDep = Annotated[ConsentService, Depends(from_state("consent", ConsentService))]


@router.get("/consents/documents")
async def documents(
    service: ConsentDep, language: Annotated[Language | None, Query()] = None
) -> list[ConsentDocument]:
    """The newest published version of each consent document (no sign-in needed to read)."""
    return await service.documents(language)


@router.get("/me/consents")
async def my_consents(principal: PrincipalDep, service: ConsentDep) -> list[ConsentRecord]:
    """Every consent decision of this account, newest first, withdrawals included."""
    return await service.consents(principal)


@router.post("/me/consents", status_code=status.HTTP_201_CREATED)
async def decide(
    body: ConsentDecision, principal: PrincipalDep, service: ConsentDep
) -> ConsentRecord:
    """Grant or decline one published document version."""
    return await service.decide(principal, body)


@router.post("/me/consents/{consent_id}/withdraw", status_code=status.HTTP_204_NO_CONTENT)
async def withdraw(consent_id: uuid.UUID, principal: PrincipalDep, service: ConsentDep) -> Response:
    await service.withdraw(principal, consent_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
