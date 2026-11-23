"""Application factory. Run locally with: ``uv run uvicorn app.main:app`` (from services/api)."""

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.routing import APIRoute

from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.core.infrastructure import build_infrastructure
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.core.readiness import ReadinessCheck
from app.routers import health

API_PREFIX = "/api/v1"


def operation_id(route: APIRoute) -> str:
    """OpenAPI operationId = the route function's name, so generated clients get clean names."""
    return route.name


def create_app(
    settings: Settings | None = None,
    readiness_checks: Sequence[ReadinessCheck] | None = None,
) -> FastAPI:
    """Build the app. Tests may pass ``readiness_checks`` to replace the real dependency checks."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    infrastructure = build_infrastructure(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await infrastructure.aclose()

    app = FastAPI(
        title="LungGuard API",
        version=settings.release_version,
        # Interactive docs and the schema are not served in production.
        docs_url=None if settings.is_production else f"{API_PREFIX}/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else f"{API_PREFIX}/openapi.json",
        lifespan=lifespan,
        generate_unique_id_function=operation_id,
    )
    app.state.readiness_checks = list(
        readiness_checks if readiness_checks is not None else infrastructure.readiness_checks()
    )
    install_error_handlers(app)
    app.add_middleware(RequestContextMiddleware, settings=settings)
    app.include_router(health.router, prefix=API_PREFIX)
    return app


app = create_app()
