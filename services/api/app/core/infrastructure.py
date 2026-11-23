"""Connections to the database and Redis, created from settings and closed on shutdown.

Nothing connects at start-up: the engine and client connect lazily, so the API starts even if a
dependency is briefly down, and /api/v1/ready reports it.
"""

from dataclasses import dataclass
from typing import Final

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import Settings
from app.core.readiness import ReadinessCheck, config_check, database_check, redis_check

CONNECT_TIMEOUT_SECONDS: Final = 2.0


@dataclass
class Infrastructure:
    engine: AsyncEngine | None
    redis: Redis | None

    def readiness_checks(self) -> list[ReadinessCheck]:
        checks = [config_check()]
        if self.engine is not None:
            checks.append(database_check(self.engine))
        if self.redis is not None:
            checks.append(redis_check(self.redis))
        return checks

    async def aclose(self) -> None:
        if self.redis is not None:
            await self.redis.aclose()
        if self.engine is not None:
            await self.engine.dispose()


def build_infrastructure(settings: Settings) -> Infrastructure:
    engine = None
    if settings.database_url is not None:
        engine = create_async_engine(
            settings.database_url.get_secret_value(),
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
            connect_args={"timeout": CONNECT_TIMEOUT_SECONDS},
        )
    redis = None
    if settings.redis_url is not None:
        redis = Redis.from_url(
            settings.redis_url.get_secret_value(),
            socket_connect_timeout=CONNECT_TIMEOUT_SECONDS,
            socket_timeout=CONNECT_TIMEOUT_SECONDS,
        )
    return Infrastructure(engine=engine, redis=redis)
