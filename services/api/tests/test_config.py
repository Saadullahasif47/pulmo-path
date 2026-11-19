import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import AppEnv, Settings
from app.main import create_app


def test_app_env_is_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "staging")

    assert Settings().app_env is AppEnv.STAGING


def test_an_unknown_app_env_fails_at_start_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "prod")

    with pytest.raises(ValidationError):
        Settings()


def test_docs_and_schema_are_served_outside_production(client: TestClient) -> None:
    assert client.get("/api/v1/openapi.json").status_code == 200


def test_docs_and_schema_are_not_served_in_production() -> None:
    app = create_app(Settings(app_env=AppEnv.PRODUCTION))

    with TestClient(app) as client:
        assert client.get("/api/v1/openapi.json").status_code == 404
        assert client.get("/api/v1/docs").status_code == 404
