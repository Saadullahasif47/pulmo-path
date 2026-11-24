import asyncio
import json
import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from app.core.config import AppEnv, Settings
from app.core.logging import JsonFormatter
from app.core.readiness import ReadinessCheck, config_check, run_checks
from app.main import create_app

SECRET_PASSWORD = "do-not-leak-7f3a"


async def _fails() -> None:
    raise ConnectionError(f"could not connect with password {SECRET_PASSWORD}")


async def _hangs() -> None:
    await asyncio.sleep(10)


def test_ready_is_503_with_per_check_status_when_a_check_fails(settings: Settings) -> None:
    checks = [config_check(), ReadinessCheck("database", _fails)]
    app = create_app(settings, readiness_checks=checks)

    with TestClient(app) as client:
        response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"config": "ok", "database": "fail"},
    }
    assert SECRET_PASSWORD not in response.text


def test_a_failed_check_is_logged_without_its_message(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    app = create_app(settings, readiness_checks=[ReadinessCheck("database", _fails)])

    with caplog.at_level(logging.INFO), TestClient(app) as client:
        client.get("/api/v1/ready")

    lines = [json.loads(JsonFormatter().format(r)) for r in caplog.records]
    (failed,) = [line for line in lines if line["event"] == "readiness_check_failed"]
    assert failed["readiness_check"] == "database"
    assert failed["exception_type"] == "ConnectionError"
    assert SECRET_PASSWORD not in json.dumps(lines)


def test_a_check_that_hangs_fails_at_the_timeout() -> None:
    results = asyncio.run(run_checks([ReadinessCheck("slow", _hangs)], timeout=0.05))

    assert results == {"slow": "fail"}


def test_unreachable_database_and_redis_are_reported_without_leaking_urls() -> None:
    settings = Settings(
        database_url=SecretStr(f"postgresql+asyncpg://u:{SECRET_PASSWORD}@127.0.0.1:1/db"),
        redis_url=SecretStr(f"redis://:{SECRET_PASSWORD}@127.0.0.1:1/0"),
    )

    with TestClient(create_app(settings)) as client:
        response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json()["checks"] == {"config": "ok", "database": "fail", "redis": "fail"}
    assert SECRET_PASSWORD not in response.text


@pytest.mark.parametrize("env", [AppEnv.STAGING, AppEnv.PRODUCTION])
def test_deployed_environments_require_database_and_redis_urls(env: AppEnv) -> None:
    with pytest.raises(ValidationError, match="DATABASE_URL, REDIS_URL, "):
        Settings(app_env=env)


def test_connection_urls_never_appear_in_settings_repr() -> None:
    settings = Settings(
        app_env=AppEnv.DEVELOPMENT,
        database_url=SecretStr(f"postgresql+asyncpg://u:{SECRET_PASSWORD}@db/x"),
        redis_url=SecretStr(f"redis://:{SECRET_PASSWORD}@cache/0"),
        secret_key=SecretStr(SECRET_PASSWORD),
        jwt_signing_key=SecretStr(SECRET_PASSWORD),
        field_encryption_key=SecretStr(SECRET_PASSWORD),
    )

    assert SECRET_PASSWORD not in repr(settings)
    assert SECRET_PASSWORD not in str(settings.model_dump())
