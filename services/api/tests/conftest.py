from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.core.config import AppEnv, Settings
from app.core.errors import AppError, ErrorDetail
from app.main import create_app

# A value that must never appear in any response or log line (stands in for health data).
SENSITIVE_MARKER = "SENSITIVE-PEF-412"


class _Reading(BaseModel):
    pef_l_min: int = Field(ge=50, le=900)


def _add_test_routes(app: FastAPI) -> None:
    """Routes that exist only in tests, to exercise every error path."""

    @app.post("/api/v1/_test/reading")
    async def accept_reading(reading: _Reading) -> dict[str, int]:
        return {"pef_l_min": reading.pef_l_min}

    @app.get("/api/v1/_test/app-error")
    async def raise_app_error() -> None:
        raise AppError(
            "share_revoked",
            "This share has been revoked.",
            status_code=403,
            details=[ErrorDetail(field="share_id", issue="revoked")],
        )

    @app.get("/api/v1/_test/crash")
    async def crash() -> None:
        raise RuntimeError(f"database said: {SENSITIVE_MARKER}")


# Read from the environment by Settings; CI's integration job sets them for every test.
_INFRASTRUCTURE_VARIABLES = ("DATABASE_URL", "REDIS_URL", "APP_ENV")


@pytest.fixture(autouse=True)
def _unit_tests_run_without_infrastructure(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unit tests never see real connection settings; integration tests keep them."""
    if request.node.get_closest_marker("integration") is None:
        for name in _INFRASTRUCTURE_VARIABLES:
            monkeypatch.delenv(name, raising=False)


@pytest.fixture
def settings() -> Settings:
    return Settings(app_env=AppEnv.DEVELOPMENT, release_version="9.9.9-test", git_sha="abc1234")


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    application = create_app(settings)
    _add_test_routes(application)
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    # raise_server_exceptions=False: assert on what a real client receives.
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
