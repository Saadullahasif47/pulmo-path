"""The air-quality ingestion worker (plan Section 10.3 item 4)."""

import asyncio
import json

import pytest
from pydantic import SecretStr

from app.core.config import AppEnv, Settings
from app.workers.air_ingest import run
from tests.db import database_url


def _settings(**overrides: object) -> Settings:
    return Settings.model_validate({"app_env": AppEnv.DEVELOPMENT, **overrides})


_UNREACHABLE_DB = "postgresql+asyncpg://u:p@127.0.0.1:1/x"


@pytest.mark.parametrize(
    ("overrides", "provider", "hours", "message"),
    [
        ({}, "mock", 3, "DATABASE_URL is not set"),
        ({"database_url": _UNREACHABLE_DB}, "mock", 0, "--hours"),
        ({"database_url": _UNREACHABLE_DB}, "openaq", 3, "OPENAQ"),
    ],
)
def test_misconfiguration_is_refused_before_any_call(
    overrides: dict[str, object],
    provider: str,
    hours: int,
    message: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Built inside the test, after the unit-test fixture has cleared real connection settings.
    assert asyncio.run(run(_settings(**overrides), provider, hours)) == 1
    assert message in capsys.readouterr().err


@pytest.mark.integration
def test_a_mock_run_stores_values_with_provenance_once(capsys: pytest.CaptureFixture[str]) -> None:
    settings = _settings(database_url=SecretStr(database_url("API_ROLE_DATABASE_URL")))

    assert asyncio.run(run(settings, "mock", 3)) == 0
    first = json.loads(capsys.readouterr().out)
    assert asyncio.run(run(settings, "mock", 3)) == 0
    second = json.loads(capsys.readouterr().out)

    assert first["accepted"] > 0
    assert first["rejected"] == 0
    assert second["stored"] == 0  # idempotent: the same hours are not stored twice
    assert second["accepted"] == first["accepted"]


@pytest.mark.integration
def test_an_unreachable_provider_stores_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    settings = _settings(
        database_url=SecretStr(database_url("API_ROLE_DATABASE_URL")),
        open_meteo_base_url="http://127.0.0.1:9",
    )

    assert asyncio.run(run(settings, "open-meteo", 3)) == 1
    err = capsys.readouterr().err
    assert "provider unavailable: open-meteo" in err
    assert "127.0.0.1" not in err  # no URLs in errors
