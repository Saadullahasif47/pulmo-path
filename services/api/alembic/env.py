"""Alembic environment for the main database (async, asyncpg).

The connection URL comes only from MIGRATION_DATABASE_URL (the owner role). The runtime role
``lungguard_api`` owns no tables and must never run migrations (Master Plan Section 15.4).
"""

import asyncio
import os

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine


def _migration_url() -> str:
    url = os.environ.get("MIGRATION_DATABASE_URL")
    if not url:
        raise RuntimeError("MIGRATION_DATABASE_URL is not set (use the owner role, not the API)")
    return url


def _run_with_connection(connection: Connection) -> None:
    # Each migration runs in its own transaction, so a failure leaves earlier ones applied.
    context.configure(connection=connection, transaction_per_migration=True)
    with context.begin_transaction():
        context.run_migrations()


async def _run_online() -> None:
    engine = create_async_engine(_migration_url(), poolclass=pool.NullPool)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_run_with_connection)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    context.configure(url=_migration_url(), literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(_run_online())
