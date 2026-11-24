"""The audit writer (Section 11 item 12): access to another person's data, privileged actions,
exports and security events. ``audit_logs`` is append-only for the runtime role."""

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection


async def record(
    connection: AsyncConnection,
    actor: uuid.UUID | None,
    action: str,
    target_type: str,
    target_id: uuid.UUID,
    reason: str | None = None,
    ip: str | None = None,
) -> None:
    """Write one audit entry in the caller's transaction (kept only if the action commits)."""
    await connection.execute(
        text(
            "INSERT INTO audit_logs (actor_id, action, target_type, target_id, reason, ip) "
            "VALUES (:actor, :action, :target_type, :target_id, :reason, CAST(:ip AS INET))"
        ),
        {
            "actor": actor,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "reason": reason,
            "ip": ip,
        },
    )
