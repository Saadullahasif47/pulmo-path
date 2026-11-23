"""Integration tests against the real docker-compose stack (run with ``-m integration``).

Locally they are skipped unless DATABASE_URL and REDIS_URL are set. In CI the job sets
REQUIRE_INTEGRATION=1, so a missing URL fails instead of silently skipping.
"""

import asyncio
import os

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings
from app.main import create_app

pytestmark = pytest.mark.integration


@pytest.fixture
def infra_settings() -> Settings:
    database_url = os.environ.get("DATABASE_URL")
    redis_url = os.environ.get("REDIS_URL")
    if not database_url or not redis_url:
        if os.environ.get("REQUIRE_INTEGRATION") == "1":
            pytest.fail("DATABASE_URL and REDIS_URL must be set when REQUIRE_INTEGRATION=1")
        pytest.skip("DATABASE_URL and REDIS_URL are not set")
    return Settings(database_url=SecretStr(database_url), redis_url=SecretStr(redis_url))


def test_ready_reports_every_real_dependency_ok(infra_settings: Settings) -> None:
    with TestClient(create_app(infra_settings)) as client:
        response = client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"config": "ok", "database": "ok", "redis": "ok"},
    }


def test_main_database_has_postgis(infra_settings: Settings) -> None:
    assert infra_settings.database_url is not None
    database_url = infra_settings.database_url.get_secret_value()

    async def postgis_version() -> str:
        engine = create_async_engine(database_url)
        try:
            async with engine.connect() as connection:
                result = await connection.execute(text("SELECT PostGIS_Lib_Version()"))
                return str(result.scalar_one())
        finally:
            await engine.dispose()

    assert asyncio.run(postgis_version()).startswith("3.6")
