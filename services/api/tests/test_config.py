import base64

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from app.core.config import AppEnv, Settings
from app.main import create_app

# Unreachable placeholders: deployed environments must have URLs, but these tests never connect.
_DATABASE_URL = "postgresql+asyncpg://u:p@127.0.0.1:1/db"
_REDIS_URL = "redis://:p@127.0.0.1:1/0"
# Obviously fake keys, built at run time so no key-like literal is committed.
_FIELD_KEY = base64.urlsafe_b64encode(b"k" * 32).decode()

_DEPLOYED_ENV = {
    "DATABASE_URL": _DATABASE_URL,
    "REDIS_URL": _REDIS_URL,
    "SECRET_KEY": "s" * 40,
    "JWT_SIGNING_KEY": "j" * 40,
    "FIELD_ENCRYPTION_KEY": _FIELD_KEY,
    "SMS_PROVIDER": "disabled",
}


def _deployed_settings(app_env: AppEnv) -> Settings:
    return Settings(
        app_env=app_env,
        database_url=SecretStr(_DATABASE_URL),
        redis_url=SecretStr(_REDIS_URL),
        secret_key=SecretStr(_DEPLOYED_ENV["SECRET_KEY"]),
        jwt_signing_key=SecretStr(_DEPLOYED_ENV["JWT_SIGNING_KEY"]),
        field_encryption_key=SecretStr(_FIELD_KEY),
        sms_provider="disabled",
    )


def test_app_env_is_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "staging")
    for name, value in _DEPLOYED_ENV.items():
        monkeypatch.setenv(name, value)

    assert Settings().app_env is AppEnv.STAGING


@pytest.mark.parametrize("missing", ["SECRET_KEY", "JWT_SIGNING_KEY", "FIELD_ENCRYPTION_KEY"])
def test_deployed_environments_need_every_key(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    for name, value in _DEPLOYED_ENV.items():
        if name != missing:
            monkeypatch.setenv(name, value)

    with pytest.raises(ValidationError, match=missing):
        Settings()


def test_the_console_sms_sender_is_refused_outside_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "staging")
    for name, value in _DEPLOYED_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("SMS_PROVIDER", "console")

    with pytest.raises(ValidationError, match="development only"):
        Settings()


def test_an_unknown_app_env_fails_at_start_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "prod")

    with pytest.raises(ValidationError):
        Settings()


def test_docs_and_schema_are_served_outside_production(client: TestClient) -> None:
    assert client.get("/api/v1/openapi.json").status_code == 200


def test_docs_and_schema_are_not_served_in_production() -> None:
    with TestClient(create_app(_deployed_settings(AppEnv.PRODUCTION))) as client:
        assert client.get("/api/v1/openapi.json").status_code == 404
        assert client.get("/api/v1/docs").status_code == 404


@pytest.mark.safety_case("S58")
@pytest.mark.parametrize("flag", ["research_lab_enabled", "tb_feature_enabled"])
def test_research_features_exist_only_in_a_sandbox(flag: str) -> None:
    with pytest.raises(ValidationError, match="SANDBOX_MODE"):
        Settings.model_validate({flag: True})

    assert getattr(Settings.model_validate({flag: True, "sandbox_mode": True}), flag) is True


@pytest.mark.safety_case("S48")
def test_production_is_never_a_sandbox() -> None:
    with pytest.raises(ValidationError, match="SANDBOX_MODE"):
        Settings.model_validate(
            {**_deployed_settings(AppEnv.PRODUCTION).model_dump(), "sandbox_mode": True}
        )


@pytest.mark.safety_case("S58")
@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({}, {"sandbox": False, "research_lab": False, "lung_check": False}),
        (
            {"sandbox_mode": True, "research_lab_enabled": True},
            {"sandbox": True, "research_lab": True, "lung_check": False},
        ),
        (
            {"sandbox_mode": True, "research_lab_enabled": True, "tb_feature_enabled": True},
            {"sandbox": True, "research_lab": True, "lung_check": True},
        ),
    ],
)
def test_the_app_is_told_which_research_features_exist(
    values: dict[str, bool], expected: dict[str, bool]
) -> None:
    settings = Settings.model_validate({"app_env": AppEnv.DEVELOPMENT, **values})

    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/features").json() == expected
