"""Which person uploaded which Lung Check image (migration 0009), as the runtime role under RLS."""

import uuid
from collections.abc import Mapping, Sequence
from typing import Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.db import transaction
from app.core.principal import Principal
from app.domains.research.schemas import UploadReceipt

MAX_LISTED: Final = 50


class DatabaseUploadLog:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def record(self, principal: Principal, receipt: UploadReceipt) -> None:
        async with transaction(self._engine, principal.user_id) as connection:
            await connection.execute(
                text(
                    "INSERT INTO research_xray_uploads (upload_id, user_id, sha256, width, height) "
                    "VALUES (:id, :uid, :sha, :w, :h)"
                ),
                {
                    "id": receipt.upload_id,
                    "uid": principal.user_id,
                    "sha": receipt.sha256,
                    "w": receipt.width,
                    "h": receipt.height,
                },
            )

    async def mine(self, principal: Principal) -> Sequence[Mapping[str, object]]:
        async with transaction(self._engine, principal.user_id) as connection:
            result = await connection.execute(
                text(
                    "SELECT upload_id, width, height, received_at FROM research_xray_uploads "
                    "WHERE user_id = :uid ORDER BY received_at DESC LIMIT :limit"
                ),
                {"uid": principal.user_id, "limit": MAX_LISTED},
            )
            return [{str(k): v for k, v in row.items()} for row in result.mappings().all()]


def upload_id_of(row: Mapping[str, object]) -> uuid.UUID:
    value = row["upload_id"]
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
