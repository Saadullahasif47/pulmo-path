import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from app.core.config import AppEnv, Settings
from app.main import create_app

# Unreachable placeholders: deployed environments must have URLs, but these tests never connect.
_DATABASE_URL = "postgresql+asyncpg://u:p@127.0.0.1:1/db"
_REDIS_URL = "redis://:p@127.0.0.1:1/0"


def test_app_env_is_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setenv("DATABASE_URL", _DATABASE_URL)
    monkeypatch.setenv("REDIS_URL", _REDIS_URL)

    assert Settings().app_env is AppEnv.STAGING


def test_an_unknown_app_env_fails_at_start_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "prod")

    with pytest.raises(ValidationError):
        Settings()


def test_docs_and_schema_are_served_outside_production(client: TestClient) -> None:
    assert client.get("/api/v1/openapi.json").status_code == 200


def test_docs_and_schema_are_not_served_in_production() -> None:
    settings = Settings(
        app_env=AppEnv.PRODUCTION,
        database_url=SecretStr(_DATABASE_URL),
        redis_url=SecretStr(_REDIS_URL),
    )

    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/openapi.json").status_code == 404
        assert client.get("/api/v1/docs").status_code == 404
