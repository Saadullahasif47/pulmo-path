"""Resilient HTTP access to external providers (Master Plan Section 15.4).

- Connect and read timeouts on every request.
- Bounded retries with full jitter, for transient failures only: timeouts, connection errors and
  HTTP 429, 502, 503 and 504. A numeric Retry-After header is respected, up to the delay cap.
- A circuit breaker: after ``failure_threshold`` consecutive transient failures the circuit opens
  and calls fail fast until ``reset_after`` seconds pass; the next call is a trial that closes it
  on success or reopens it on failure. Client errors (other 4xx) are not retried and do not open
  the circuit: they mean the request itself is wrong.

Errors and logs carry only the provider name, a reason code and timings. They never contain URLs,
query strings or headers, which may hold API keys.
"""

import asyncio
import logging
import random
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Final

import httpx

RETRYABLE_STATUS: Final = frozenset({429, 502, 503, 504})
USER_AGENT: Final = "LungGuard-research-prototype"

logger = logging.getLogger("lungguard.upstream")


class ProviderError(Exception):
    """A provider call failed. ``reason`` is a stable code, never a URL or header value."""

    def __init__(self, provider: str, reason: str) -> None:
        super().__init__(f"{provider}: {reason}")
        self.provider = provider
        self.reason = reason


class CircuitOpenError(ProviderError):
    """The circuit is open: the provider failed repeatedly and is not being called."""


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay_s: float = 0.5
    max_delay_s: float = 8.0

    def __post_init__(self) -> None:
        if self.max_attempts < 1 or self.base_delay_s < 0 or self.max_delay_s < 0:
            raise ValueError("invalid retry policy")


class CircuitBreaker:
    def __init__(
        self,
        failure_threshold: int = 5,
        reset_after_s: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if failure_threshold < 1 or reset_after_s <= 0:
            raise ValueError("invalid circuit breaker settings")
        self._threshold = failure_threshold
        self._reset_after = reset_after_s
        self._clock = clock
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def is_open(self) -> bool:
        return self._opened_at is not None and self._clock() - self._opened_at < self._reset_after

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self._threshold:
            self._opened_at = self._clock()


def build_http_client(base_url: str) -> httpx.AsyncClient:
    """An HTTP client with explicit timeouts, no redirects and a generic User-Agent."""
    return httpx.AsyncClient(
        base_url=base_url,
        timeout=httpx.Timeout(connect=5.0, read=15.0, write=10.0, pool=5.0),
        follow_redirects=False,
        headers={"User-Agent": USER_AGENT},
    )


class ResilientClient:
    def __init__(
        self,
        provider: str,
        client: httpx.AsyncClient,
        retry: RetryPolicy | None = None,
        breaker: CircuitBreaker | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        self.provider = provider
        self._client = client
        self._retry = retry or RetryPolicy()
        self._breaker = breaker or CircuitBreaker()
        self._sleep = sleep
        self._jitter = jitter

    async def get_json(
        self,
        path: str,
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> object:
        if self._breaker.is_open:
            raise CircuitOpenError(self.provider, "circuit_open")

        for attempt in range(1, self._retry.max_attempts + 1):
            started = time.perf_counter()
            retry_after: float | None = None
            try:
                response = await self._client.get(path, params=params, headers=headers)
            except httpx.TimeoutException:
                reason, transient = "timeout", True
            except httpx.TransportError:
                reason, transient = "connection_error", True
            else:
                self._log(response.status_code, started)
                if response.status_code < 400:
                    self._breaker.record_success()
                    try:
                        return response.json()
                    except ValueError as exc:
                        raise ProviderError(self.provider, "invalid_json") from exc
                reason = f"http_{response.status_code}"
                transient = response.status_code in RETRYABLE_STATUS
                retry_after = _retry_after_seconds(response)

            if not transient:
                raise ProviderError(self.provider, reason)
            if attempt == self._retry.max_attempts:
                self._breaker.record_failure()
                raise ProviderError(self.provider, reason)
            await self._sleep(self._delay(attempt, retry_after))

        raise ProviderError(self.provider, "no_attempts")  # unreachable: max_attempts >= 1

    def _delay(self, attempt: int, retry_after: float | None) -> float:
        cap = self._retry.max_delay_s
        if retry_after is not None:
            return min(retry_after, cap)
        backoff = min(cap, self._retry.base_delay_s * 2.0 ** (attempt - 1))
        return self._jitter() * backoff

    def _log(self, status_code: int, started: float) -> None:
        logger.info(
            "upstream_call",
            extra={
                "upstream_provider": self.provider,
                "status_code": status_code,
                "upstream_latency_ms": round((time.perf_counter() - started) * 1000, 2),
            },
        )


def _retry_after_seconds(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        return None
    return seconds if seconds >= 0 else None
