"""Shared helpers for integration tests against the real PostgreSQL database.

Each test body runs in one transaction that is always rolled back. Fixtures are written as the
owner role; checks switch to the runtime role ``lungguard_api`` acting for a given user, so real
privileges and row-level security apply. Locally the tests skip without a database URL; CI sets
REQUIRE_INTEGRATION=1 so a missing URL fails instead.
"""

import asyncio
import os
import uuid
from collections.abc import Awaitable, Callable

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.pool import NullPool

Body = Callable[[AsyncConnection], Awaitable[None]]


def database_url(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        if os.environ.get("REQUIRE_INTEGRATION") == "1":
            pytest.fail(f"{name} must be set when REQUIRE_INTEGRATION=1")
        pytest.skip(f"{name} is not set")
    return value


def run_rolled_back(body: Body, url_variable: str = "MIGRATION_DATABASE_URL") -> None:
    url = database_url(url_variable)

    async def run() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                transaction = await connection.begin()
                try:
                    await body(connection)
                finally:
                    await transaction.rollback()
        finally:
            await engine.dispose()

    asyncio.run(run())


async def scalar(connection: AsyncConnection, sql: str, **params: object) -> object:
    return (await connection.execute(text(sql), params)).scalar_one()


async def act_as(connection: AsyncConnection, user_id: str) -> None:
    """Become the runtime role acting for ``user_id`` until the transaction ends."""
    await connection.execute(text("RESET ROLE"))
    await connection.execute(text("SELECT set_config('app.user_id', :u, true)"), {"u": user_id})
    await connection.execute(text("SET LOCAL ROLE lungguard_api"))


async def act_as_owner(connection: AsyncConnection) -> None:
    await connection.execute(text("RESET ROLE"))


async def expect_error(connection: AsyncConnection, sql: str, fragment: str) -> None:
    """Run ``sql`` in a savepoint and assert that it fails with ``fragment`` in the message."""
    savepoint = await connection.begin_nested()
    with pytest.raises(DBAPIError) as caught:
        await connection.execute(text(sql))
    await savepoint.rollback()
    assert fragment in str(caught.value)


async def new_user(connection: AsyncConnection) -> str:
    return str(
        await scalar(
            connection,
            "INSERT INTO users (email) VALUES (:e) RETURNING id",
            e=f"{uuid.uuid4()}@fixture.invalid",
        )
    )


async def new_consent(connection: AsyncConnection, user_id: str, consent_type: str) -> str:
    return str(
        await scalar(
            connection,
            "INSERT INTO consents (user_id, consent_type, document_version, granted) "
            "VALUES (:u, :k, 'v1', true) RETURNING id",
            u=user_id,
            k=consent_type,
        )
    )
