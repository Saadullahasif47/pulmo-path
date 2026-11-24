"""One-time sign-in codes: 6 digits, 5 minutes, single use (Section 11 item 5; ADR-003 item 3).

Only an HMAC of the code is stored, under an HMAC of the phone number. Each wrong attempt is
counted; reaching the limit voids the code. Deleting the code is the single-use guarantee: of two
concurrent correct attempts only the one whose delete removes the key succeeds.
"""

import hmac
import secrets
import time
from collections.abc import Callable
from typing import Protocol

from redis.asyncio import Redis

from app.core.security.keys import KeyRing
from app.core.security.tokens import keyed_digest

CODE_DIGITS = 6


def new_code() -> str:
    return str(secrets.randbelow(10**CODE_DIGITS)).zfill(CODE_DIGITS)


class OtpStore(Protocol):
    async def save(self, phone: str, code: str) -> None: ...

    async def consume(self, phone: str, code: str) -> bool:
        """True exactly once for the right code within its lifetime and attempt limit."""
        ...


class RedisOtpStore:
    def __init__(self, redis: Redis, keys: KeyRing, ttl_s: int, max_attempts: int) -> None:
        self._redis = redis
        self._keys = keys
        self._ttl_s = ttl_s
        self._max_attempts = max_attempts

    def _names(self, phone: str) -> tuple[str, str]:
        base = f"otp:{keyed_digest(self._keys, 'otp-phone', phone)}"
        return base, f"{base}:attempts"

    async def save(self, phone: str, code: str) -> None:
        code_key, attempts_key = self._names(phone)
        mac = keyed_digest(self._keys, "otp-code", f"{phone}:{code}")
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.set(code_key, mac, ex=self._ttl_s)
            pipe.delete(attempts_key)
            await pipe.execute()

    async def consume(self, phone: str, code: str) -> bool:
        code_key, attempts_key = self._names(phone)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.incr(attempts_key)
            pipe.expire(attempts_key, self._ttl_s, nx=True)
            pipe.get(code_key)
            attempts, _, stored = await pipe.execute()
        if stored is None:
            return False
        if int(attempts) > self._max_attempts:
            await self._redis.delete(code_key, attempts_key)
            return False
        expected = stored.decode("ascii") if isinstance(stored, bytes) else str(stored)
        given = keyed_digest(self._keys, "otp-code", f"{phone}:{code}")
        if not hmac.compare_digest(expected, given):
            return False
        removed = await self._redis.delete(code_key)
        await self._redis.delete(attempts_key)
        return int(removed) == 1


class MemoryOtpStore:
    """In-process store with the same rules, for unit tests."""

    def __init__(
        self, ttl_s: int, max_attempts: int, clock: Callable[[], float] = time.time
    ) -> None:
        self._ttl_s = ttl_s
        self._max_attempts = max_attempts
        self._clock = clock
        self._codes: dict[str, tuple[str, float, int]] = {}

    async def save(self, phone: str, code: str) -> None:
        self._codes[phone] = (code, self._clock() + self._ttl_s, 0)

    async def consume(self, phone: str, code: str) -> bool:
        entry = self._codes.get(phone)
        if entry is None:
            return False
        expected, expires_at, attempts = entry
        attempts += 1
        if self._clock() >= expires_at or attempts > self._max_attempts:
            del self._codes[phone]
            return False
        if not hmac.compare_digest(expected, code):
            self._codes[phone] = (expected, expires_at, attempts)
            return False
        del self._codes[phone]
        return True
