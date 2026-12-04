"""Application factory. Run locally with: ``uv run uvicorn app.main:app`` (from services/api)."""

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.routing import APIRoute

from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.core.infrastructure import build_infrastructure
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.core.ratelimit import RedisRateLimiter
from app.core.readiness import ReadinessCheck
from app.core.security.keys import build_keyring
from app.domains.air.service import ForecastReader
from app.domains.auth.otp import RedisOtpStore
from app.domains.auth.service import AuthService, DataRequestService
from app.domains.auth.sms import ConsoleSmsSender, SmsSender
from app.domains.companion.service import CompanionService
from app.domains.consent.service import ConsentService, SharingService
from app.domains.exposure.service import PlannerService
from app.domains.research.repo import DatabaseUploadLog
from app.domains.research.service import ResearchService
from app.integrations.research_store import EncryptedFileStore
from app.integrations.tb_scorer import BundleScorer
from app.routers import (
    auth,
    clinics,
    companion,
    consents,
    data_requests,
    health,
    me,
    planner,
    research,
    sharing,
)

API_PREFIX = "/api/v1"


def operation_id(route: APIRoute) -> str:
    """OpenAPI operationId = the route function's name, so generated clients get clean names."""
    return route.name


def create_app(
    settings: Settings | None = None,
    readiness_checks: Sequence[ReadinessCheck] | None = None,
    sms_sender: SmsSender | None = None,
) -> FastAPI:
    """Build the app.

    Tests may pass ``readiness_checks`` to replace the real dependency checks, and
    ``sms_sender`` to receive sign-in codes instead of the sender chosen by ``SMS_PROVIDER``.
    """
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    infrastructure = build_infrastructure(settings)
    keys = build_keyring(settings)  # fails fast on a malformed key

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
    app.state.settings = settings
    app.state.readiness_checks = list(
        readiness_checks if readiness_checks is not None else infrastructure.readiness_checks()
    )
    if infrastructure.engine is not None and infrastructure.redis is not None:
        sms = sms_sender
        if sms is None and settings.sms_provider == "console":
            sms = ConsoleSmsSender()
        app.state.auth = AuthService(
            engine=infrastructure.engine,
            keys=keys,
            otp_store=RedisOtpStore(
                infrastructure.redis, keys, settings.otp_ttl_s, settings.otp_max_attempts
            ),
            sms=sms,
            limiter=RedisRateLimiter(infrastructure.redis),
            settings=settings,
        )
    if infrastructure.engine is not None:
        app.state.sharing = SharingService(infrastructure.engine)
        app.state.consent = ConsentService(infrastructure.engine)
        app.state.data_requests = DataRequestService(infrastructure.engine)
        app.state.companion = CompanionService(infrastructure.engine)
        store = (
            EncryptedFileStore(Path(settings.research_upload_dir), keys.field_encryption_key)
            if settings.research_upload_dir
            else None
        )
        app.state.research = ResearchService(
            enabled=settings.research_lab_enabled and settings.tb_feature_enabled,
            consents=app.state.consent,
            store=store,
            uploads=DatabaseUploadLog(infrastructure.engine),
            scorer=(
                BundleScorer(
                    Path(settings.tb_model_bundle_dir),
                    settings.tb_model_alias,
                    settings.tb_demo_glare_max,
                )
                if settings.tb_model_bundle_dir
                else None
            ),
        )
        app.state.planner = PlannerService(
            ForecastReader(infrastructure.engine),
            stale_after=timedelta(minutes=settings.aq_stale_after_min),
            max_station_km=settings.aq_max_station_km,
        )
    install_error_handlers(app)
    app.add_middleware(RequestContextMiddleware, settings=settings)
    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(me.router, prefix=API_PREFIX)
    app.include_router(sharing.router, prefix=API_PREFIX)
    app.include_router(clinics.router, prefix=API_PREFIX)
    app.include_router(consents.router, prefix=API_PREFIX)
    app.include_router(data_requests.router, prefix=API_PREFIX)
    app.include_router(planner.router, prefix=API_PREFIX)
    app.include_router(companion.router, prefix=API_PREFIX)
    app.include_router(research.router, prefix=API_PREFIX)
    return app


app = create_app()
