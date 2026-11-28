"""An app wired to the real runtime-role database and Redis, with a capturing SMS sender.

Rows written here are committed (the app owns its transactions) and cannot be deleted by the
runtime role, so every test uses fresh random phone numbers and emails.
"""

import asyncio
import secrets
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import AppEnv, Settings
from app.main import create_app
from tests.db import database_url


@dataclass
class CapturingSms:
    sent: dict[str, str] = field(default_factory=dict)

    async def send_code(self, phone: str, code: str) -> None:
        self.sent[phone] = code


@dataclass
class AuthWorld:
    client: TestClient
    sms: CapturingSms
    owner_url: str

    def owner_sql(self, sql: str, **params: object) -> None:
        """Run one committed statement as the owner (fixtures, ageing or closing an account)."""
        self.owner_scalar(sql, **params)

    def owner_scalar(self, sql: str, **params: object) -> object:
        """Run one committed statement as the owner; return its first column, if it has rows."""

        async def run() -> object:
            engine = create_async_engine(self.owner_url, poolclass=NullPool)
            try:
                async with engine.begin() as connection:
                    result = await connection.execute(text(sql), params)
                    return result.scalar_one() if result.returns_rows else None
            finally:
                await engine.dispose()

        return asyncio.run(run())


def new_phone() -> str:
    return f"+92300{secrets.randbelow(10**7):07d}"


def new_email() -> str:
    return f"{uuid.uuid4().hex}@fixture.invalid"


DEVICE = {"label": "Test phone", "platform": "android"}
# Sign-up needs a birth year (S23); a fixed adult year for every test account.
ADULT: dict[str, object] = {"birth_year": 1990}


@pytest.fixture
def auth_world() -> Iterator[AuthWorld]:
    settings = Settings(
        app_env=AppEnv.DEVELOPMENT,
        database_url=SecretStr(database_url("API_ROLE_DATABASE_URL")),
        redis_url=SecretStr(database_url("REDIS_URL")),
        # IP-wide limits are tested separately; every test client shares one address.
        otp_requests_per_ip_per_hour=100_000,
        sign_in_attempts_per_ip_per_15_min=100_000,
    )
    sms = CapturingSms()
    app = create_app(settings, sms_sender=sms)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield AuthWorld(client, sms, database_url("MIGRATION_DATABASE_URL"))
