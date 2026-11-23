import asyncio
import json
import logging
from collections.abc import Callable

import httpx
import pytest

from app.integrations.http import (
    CircuitBreaker,
    CircuitOpenError,
    ProviderError,
    ResilientClient,
    RetryPolicy,
)

Handler = Callable[[httpx.Request], httpx.Response]
SECRET = "do-not-leak-key-91"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _client(
    handler: Handler,
    *,
    breaker: CircuitBreaker | None = None,
    delays: list[float] | None = None,
) -> tuple[ResilientClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    async def fake_sleep(seconds: float) -> None:
        if delays is not None:
            delays.append(seconds)

    http = httpx.AsyncClient(transport=httpx.MockTransport(record), base_url="https://p.test")
    client = ResilientClient(
        "fixture", http, RetryPolicy(), breaker, sleep=fake_sleep, jitter=lambda: 0.5
    )
    return client, seen


def _get(client: ResilientClient, **params: str) -> object:
    return asyncio.run(client.get_json("/data", params=params or None))


def test_a_successful_call_returns_json_and_logs_no_url(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, _ = _client(lambda r: httpx.Response(200, json={"ok": True}))

    with caplog.at_level(logging.INFO, logger="lungguard.upstream"):
        assert _get(client, key=SECRET) == {"ok": True}

    (record,) = [r for r in caplog.records if r.name == "lungguard.upstream"]
    assert record.__dict__["upstream_provider"] == "fixture"
    assert record.__dict__["status_code"] == 200
    assert SECRET not in json.dumps(record.__dict__, default=str)


def test_transient_errors_are_retried_with_jittered_backoff() -> None:
    responses = iter([httpx.Response(503), httpx.Response(502), httpx.Response(200, json=[1])])
    delays: list[float] = []
    client, seen = _client(lambda r: next(responses), delays=delays)

    assert _get(client) == [1]
    assert len(seen) == 3
    # Full jitter with jitter() = 0.5: half of 0.5 s, then half of 1.0 s.
    assert delays == [0.25, 0.5]


def test_client_errors_are_not_retried_and_do_not_open_the_circuit() -> None:
    breaker = CircuitBreaker(failure_threshold=1)
    client, seen = _client(lambda r: httpx.Response(400), breaker=breaker)

    with pytest.raises(ProviderError) as caught:
        _get(client)

    assert caught.value.reason == "http_400"
    assert len(seen) == 1
    assert not breaker.is_open


def test_timeouts_are_retried_then_reported() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    client, seen = _client(timeout)

    with pytest.raises(ProviderError) as caught:
        _get(client)

    assert caught.value.reason == "timeout"
    assert len(seen) == 3


def test_connection_errors_are_retried_then_reported() -> None:
    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    client, _ = _client(refused)

    with pytest.raises(ProviderError) as caught:
        _get(client)

    assert caught.value.reason == "connection_error"


def test_retry_after_is_respected_up_to_the_cap() -> None:
    responses = iter(
        [
            httpx.Response(429, headers={"Retry-After": "2"}),
            httpx.Response(429, headers={"Retry-After": "600"}),
            httpx.Response(200, json={}),
        ]
    )
    delays: list[float] = []
    client, _ = _client(lambda r: next(responses), delays=delays)

    _get(client)

    assert delays == [2.0, 8.0]


def test_the_circuit_opens_fails_fast_and_recovers_after_the_reset_time() -> None:
    clock = FakeClock()
    breaker = CircuitBreaker(failure_threshold=2, reset_after_s=60, clock=clock)
    healthy = False

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={}) if healthy else httpx.Response(503)

    client, seen = _client(handler, breaker=breaker)
    for _ in range(2):
        with pytest.raises(ProviderError):
            _get(client)
    calls_before = len(seen)

    with pytest.raises(CircuitOpenError):
        _get(client)
    assert len(seen) == calls_before  # failed fast, provider not called

    clock.now += 61
    healthy = True
    assert _get(client) == {}
    assert not breaker.is_open


def test_invalid_json_is_a_provider_error() -> None:
    client, _ = _client(lambda r: httpx.Response(200, content=b"not json"))

    with pytest.raises(ProviderError) as caught:
        _get(client)

    assert caught.value.reason == "invalid_json"


def test_errors_never_contain_query_values() -> None:
    client, _ = _client(lambda r: httpx.Response(401))

    with pytest.raises(ProviderError) as caught:
        _get(client, api_key=SECRET)

    assert SECRET not in str(caught.value)


def test_invalid_settings_are_rejected() -> None:
    with pytest.raises(ValueError):
        RetryPolicy(max_attempts=0)
    with pytest.raises(ValueError):
        CircuitBreaker(failure_threshold=0)
