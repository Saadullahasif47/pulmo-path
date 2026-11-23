"""Readiness checks: is each dependency reachable right now?

Each check is a named probe that raises on failure. Probes run concurrently with a timeout. A
failure is logged with its exception type and stack only (never the message, which may hold a
connection string), and the response says only "ok" or "fail".
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Final, Literal, cast

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

CheckStatus = Literal["ok", "fail"]
Probe = Callable[[], Awaitable[None]]

CHECK_TIMEOUT_SECONDS: Final = 3.0

logger = logging.getLogger("lungguard.readiness")


@dataclass(frozen=True)
class ReadinessCheck:
    name: str
    probe: Probe


async def _run_one(check: ReadinessCheck, timeout: float) -> CheckStatus:
    try:
        await asyncio.wait_for(check.probe(), timeout=timeout)
    except Exception:
        logger.warning(
            "readiness_check_failed", exc_info=True, extra={"readiness_check": check.name}
        )
        return "fail"
    return "ok"


async def run_checks(
    checks: Sequence[ReadinessCheck], timeout: float = CHECK_TIMEOUT_SECONDS
) -> dict[str, CheckStatus]:
    results = await asyncio.gather(*(_run_one(check, timeout) for check in checks))
    return {check.name: status for check, status in zip(checks, results, strict=True)}


async def _config_ok() -> None:
    """Settings were parsed and validated at start-up, so configuration is ready."""


def config_check() -> ReadinessCheck:
    return ReadinessCheck("config", _config_ok)


def database_check(engine: AsyncEngine) -> ReadinessCheck:
    async def probe() -> None:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

    return ReadinessCheck("database", probe)


def redis_check(client: Redis) -> ReadinessCheck:
    async def probe() -> None:
        # redis-py types ping() loosely for its sync and async clients; on the asyncio client
        # it returns an awaitable.
        reply = await cast(Awaitable[object], client.ping())
        if reply is not True:
            raise ConnectionError("unexpected PING reply")

    return ReadinessCheck("redis", probe)
