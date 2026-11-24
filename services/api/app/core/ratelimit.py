"""Fixed-window rate limits counted in Redis (Section 11 item 8; ADR-003 item 9).

Keys are HMAC digests (never raw phone numbers, emails or IP addresses), so Redis holds no
personal data. If Redis is unreachable the limiter fails closed for sign-in endpoints: the
caller turns the error into 503, never into "allowed".
"""

import time
from collections.abc import Callable
from typing import Protocol

from redis.asyncio import Redis


class RateLimiter(Protocol):
    async def hit(self, key: str, limit: int, window_s: int) -> bool:
        """Count one event; True if it is within ``limit`` events per window."""
        ...


class RedisRateLimiter:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def hit(self, key: str, limit: int, window_s: int) -> bool:
        window = int(time.time()) // window_s
        name = f"rl:{key}:{window}"
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.incr(name)
            pipe.expire(name, window_s, nx=True)
            count, _ = await pipe.execute()
        return int(count) <= limit


class MemoryRateLimiter:
    """In-process limiter for unit tests and development without Redis."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._counts: dict[str, int] = {}

    async def hit(self, key: str, limit: int, window_s: int) -> bool:
        name = f"{key}:{int(self._clock()) // window_s}"
        self._counts[name] = self._counts.get(name, 0) + 1
        return self._counts[name] <= limit
