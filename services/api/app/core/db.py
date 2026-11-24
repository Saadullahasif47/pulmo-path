"""Request transactions as the runtime role, scoped to the acting user (ADR-003 item 8).

``app.user_id`` is set with ``set_config(..., true)``: it lasts only for this transaction, so it
can never leak to the next request on a pooled connection. Row-level security reads it, and
fails closed when it is unset.
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine


@asynccontextmanager
async def transaction(
    engine: AsyncEngine, acting_user: uuid.UUID | None = None
) -> AsyncIterator[AsyncConnection]:
    async with engine.begin() as connection:
        if acting_user is not None:
            await connection.execute(
                text("SELECT set_config('app.user_id', :user_id, true)"),
                {"user_id": str(acting_user)},
            )
        yield connection
