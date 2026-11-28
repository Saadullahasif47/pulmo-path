"""Liveness and readiness endpoints (transport only; checks live in app.core.readiness)."""

from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.config import Settings
from app.core.readiness import CheckStatus, ReadinessCheck, run_checks

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]


class Features(BaseModel):
    """What this server offers, for the app to show or hide screens (no sign-in needed).

    ``research_lab`` and ``lung_check`` can be true only on a sandbox server (S48, S58); the app
    also needs its own sandbox build to show them.
    """

    sandbox: bool
    research_lab: bool
    lung_check: bool


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: dict[str, CheckStatus]


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Liveness: the process is up and serving requests."""
    return HealthResponse(status="ok")


@router.get("/features")
async def features(request: Request) -> Features:
    settings: Settings = request.app.state.settings
    return Features(
        sandbox=settings.sandbox_mode,
        research_lab=settings.research_lab_enabled,
        lung_check=settings.research_lab_enabled and settings.tb_feature_enabled,
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ReadinessResponse}},
)
async def ready(request: Request) -> JSONResponse:
    """Readiness: every configured dependency is reachable (503 otherwise)."""
    checks: list[ReadinessCheck] = request.app.state.readiness_checks
    results = await run_checks(checks)
    all_ok = all(status == "ok" for status in results.values())
    body = ReadinessResponse(status="ready" if all_ok else "not_ready", checks=results)
    return JSONResponse(status_code=200 if all_ok else 503, content=body.model_dump())
