"""Run the retention plan (dry run only): ``python -m app.workers.retention``.

Prints the plan as JSON. Exit status 0 means every class is held pending review; 2 means a
policy has real values but deleting or de-identifying is not implemented yet, so nothing was done.
"""

import asyncio
import json
import sys

from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.retention import ClassPlan, build_plan


def _as_json(plan: list[ClassPlan]) -> str:
    return json.dumps(
        [
            {
                "retention_class": item.policy.retention_class,
                "keep_for_days": item.policy.keep_for_days,
                "action_after": item.policy.action_after,
                "tables": list(item.tables),
                "decision": item.decision,
            }
            for item in plan
        ],
        indent=2,
    )


async def run(database_url: str) -> int:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            plan = await build_plan(connection)
    finally:
        await engine.dispose()
    sys.stdout.write(_as_json(plan) + "\n")
    return 0 if all(item.decision == "hold_pending_review" for item in plan) else 2


def main() -> int:
    settings = get_settings()
    if settings.database_url is None:
        sys.stderr.write("DATABASE_URL is not set\n")
        return 1
    return asyncio.run(run(settings.database_url.get_secret_value()))


if __name__ == "__main__":
    raise SystemExit(main())
