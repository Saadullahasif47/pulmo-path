"""Security primitives (ADR-003): keys, passwords, tokens, field encryption, TOTP, OTP, limits."""

import asyncio
import base64
import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import AppEnv, Settings
from app.core.ratelimit import MemoryRateLimiter
from app.core.security import crypto, passwords, totp
from app.core.security.keys import KeyConfigurationError, KeyRing, build_keyring
from app.core.security.tokens import (
    InvalidTokenError,
    decode_access_token,
    hash_refresh_token,
    issue_access_token,
    keyed_digest,
    new_refresh_token,
)
from app.domains.auth.otp import MemoryOtpStore, new_code
from app.domains.auth.sms import masked

NOW = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)


@pytest.fixture
def keys() -> KeyRing:
    return build_keyring(Settings(app_env=AppEnv.DEVELOPMENT))


# --- keys ------------------------------------------------------------------------------


def test_development_gets_random_keys_that_differ_per_process() -> None:
    first = build_keyring(Settings(app_env=AppEnv.DEVELOPMENT))
    second = build_keyring(Settings(app_env=AppEnv.DEVELOPMENT))

    assert len(first.field_encryption_key) == 32
    assert first.jwt_signing_key != second.jwt_signing_key
    assert "jwt_signing_key=" not in repr(first)
    assert str(first.jwt_signing_key) not in repr(first)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("jwt_signing_key", "too-short", "at least 32 bytes"),
        ("secret_key", "too-short", "at least 32 bytes"),
        ("field_encryption_key", "not base64 !!", "base64"),
        ("field_encryption_key", base64.urlsafe_b64encode(b"x" * 16).decode(), "32 bytes"),
    ],
)
def test_malformed_keys_are_refused(field: str, value: str, message: str) -> None:
    settings = Settings.model_validate({"app_env": "development", field: value})

    with pytest.raises(KeyConfigurationError, match=message):
        build_keyring(settings)


def test_configured_keys_are_used_as_given() -> None:
    field_key = base64.urlsafe_b64encode(b"k" * 32).decode()
    ring = build_keyring(
        Settings(
            app_env=AppEnv.DEVELOPMENT,
            jwt_signing_key=SecretStr("j" * 40),
            secret_key=SecretStr("s" * 40),
            field_encryption_key=SecretStr(field_key),
            jwt_key_id="2026-11",
        )
    )

    assert ring.jwt_signing_key == b"j" * 40
    assert ring.field_encryption_key == b"k" * 32
    assert ring.jwt_key_id == "2026-11"


# --- passwords -------------------------------------------------------------------------


def test_password_hashing_uses_argon2id_and_verifies() -> None:
    hashed = passwords.hash_password("correct horse battery")

    assert hashed.startswith("$argon2id$")
    assert passwords.verify_password(hashed, "correct horse battery")
    assert not passwords.verify_password(hashed, "wrong password!")
    assert not passwords.needs_rehash(hashed)


def test_a_missing_or_corrupt_hash_never_verifies() -> None:
    assert not passwords.verify_password(None, "lungguard-timing-equaliser")
    assert not passwords.verify_password("not-a-hash", "anything at all")


# --- tokens ----------------------------------------------------------------------------


def test_access_tokens_round_trip(keys: KeyRing) -> None:
    user, session = uuid.uuid4(), uuid.uuid4()
    now = datetime.now(UTC)
    token = issue_access_token(keys, user, session, now, 600)

    claims = decode_access_token(keys, token)

    assert (claims.user_id, claims.session_id) == (user, session)
    assert claims.expires_at > now


def test_expired_tampered_and_foreign_tokens_are_rejected(keys: KeyRing) -> None:
    user, session = uuid.uuid4(), uuid.uuid4()
    expired = issue_access_token(keys, user, session, datetime.now(UTC) - timedelta(hours=1), 60)
    valid = issue_access_token(keys, user, session, datetime.now(UTC), 600)
    other_keys = build_keyring(Settings(app_env=AppEnv.DEVELOPMENT))
    unsigned = jwt.encode({"sub": str(user), "sid": str(session)}, key="", algorithm="none")
    wrong_kid = jwt.encode(
        {"sub": str(user)}, keys.jwt_signing_key, algorithm="HS256", headers={"kid": "old"}
    )

    for token in (
        expired,
        valid[:-2] + "xx",
        unsigned,
        wrong_kid,
        "not.a.token",
        issue_access_token(other_keys, user, session, datetime.now(UTC), 600),
    ):
        with pytest.raises(InvalidTokenError):
            decode_access_token(keys, token)


def test_refresh_tokens_are_random_and_stored_only_as_hashes() -> None:
    first, second = new_refresh_token(), new_refresh_token()

    assert first != second
    assert len(first) >= 43
    assert hash_refresh_token(first) == hash_refresh_token(first)
    assert first not in hash_refresh_token(first)


def test_keyed_digests_differ_by_purpose(keys: KeyRing) -> None:
    assert keyed_digest(keys, "a", "+923001234567") != keyed_digest(keys, "b", "+923001234567")
    assert "+923001234567" not in keyed_digest(keys, "a", "+923001234567")


# --- field encryption ------------------------------------------------------------------


def test_field_encryption_binds_ciphertext_to_key_and_row() -> None:
    key = b"k" * 32
    stored = crypto.encrypt(key, b"totp-secret", b"users.totp_secret:1")

    assert crypto.decrypt(key, stored, b"users.totp_secret:1") == b"totp-secret"
    assert crypto.encrypt(key, b"totp-secret", b"x") != crypto.encrypt(key, b"totp-secret", b"x")
    for wrong_key, aad in ((b"q" * 32, b"users.totp_secret:1"), (key, b"users.totp_secret:2")):
        with pytest.raises(crypto.DecryptionError):
            crypto.decrypt(wrong_key, stored, aad)
    with pytest.raises(crypto.DecryptionError):
        crypto.decrypt(key, b"short", b"")


# --- TOTP ------------------------------------------------------------------------------

RFC_6238_SHA1_SECRET = b"12345678901234567890"


@pytest.mark.parametrize(
    ("unix_time", "expected"),
    [
        (59, "94287082"),
        (1111111109, "07081804"),
        (1111111111, "14050471"),
        (1234567890, "89005924"),
        (2000000000, "69279037"),
        (20000000000, "65353130"),
    ],
)
def test_totp_matches_the_rfc_6238_test_vectors(unix_time: int, expected: str) -> None:
    step = totp.step_at(datetime.fromtimestamp(unix_time, tz=UTC))

    assert totp.code_at_step(RFC_6238_SHA1_SECRET, step, digits=8) == expected


def test_totp_accepts_one_step_of_drift_and_never_a_replay() -> None:
    secret = totp.new_secret()
    current = totp.step_at(NOW)
    previous_code = totp.code_at_step(secret, current - 1)

    assert totp.matching_step(secret, previous_code, NOW, None) == current - 1
    assert totp.matching_step(secret, previous_code, NOW, current - 1) is None  # replay
    assert totp.matching_step(secret, totp.code_at_step(secret, current - 2), NOW, None) is None
    assert totp.matching_step(secret, "12345", NOW, None) is None
    assert totp.matching_step(secret, "abcdef", NOW, None) is None


def test_totp_provisioning_uri_has_no_personal_data() -> None:
    uri = totp.provisioning_uri(b"s" * 20, "user-1a2b3c4d")

    assert uri.startswith("otpauth://totp/LungGuard:user-1a2b3c4d?")
    assert f"secret={totp.secret_base32(b's' * 20)}" in uri
    assert "period=30" in uri


# --- one-time codes and rate limits ---------------------------------------------------


class _Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def test_a_code_works_once_and_only_before_it_expires() -> None:
    async def body() -> None:
        clock = _Clock()
        store = MemoryOtpStore(ttl_s=300, max_attempts=5, clock=clock)
        await store.save("+923001234567", "123456")

        assert await store.consume("+923001234567", "123456")
        assert not await store.consume("+923001234567", "123456")

        await store.save("+923001234567", "654321")
        clock.now += 300
        assert not await store.consume("+923001234567", "654321")

    asyncio.run(body())


def test_too_many_wrong_attempts_void_the_code() -> None:
    async def body() -> None:
        store = MemoryOtpStore(ttl_s=300, max_attempts=3)
        await store.save("+923001234567", "123456")
        for _ in range(3):
            assert not await store.consume("+923001234567", "000000")

        assert not await store.consume("+923001234567", "123456")

    asyncio.run(body())


def test_codes_have_six_digits() -> None:
    codes = {new_code() for _ in range(200)}

    assert all(len(code) == 6 and code.isdigit() for code in codes)
    assert len(codes) > 150


def test_memory_rate_limiter_counts_per_window() -> None:
    async def body() -> None:
        clock = _Clock()
        limiter = MemoryRateLimiter(clock=clock)

        assert [await limiter.hit("k", 2, 60) for _ in range(3)] == [True, True, False]
        clock.now += 60
        assert await limiter.hit("k", 2, 60)

    asyncio.run(body())


def test_phone_numbers_are_masked_in_logs() -> None:
    assert masked("+923001234567") == "***4567"
    assert masked("123") == "***"


def test_only_valid_ip_addresses_are_used_for_audit_and_limits() -> None:
    from starlette.requests import Request

    from app.domains.auth.dependencies import client_ip

    def request(host: str | None) -> Request:
        scope: dict[str, object] = {"type": "http", "headers": []}
        if host is not None:
            scope["client"] = (host, 1234)
        return Request(scope)

    assert client_ip(request("203.0.113.7")) == "203.0.113.7"
    assert client_ip(request("::1")) == "::1"
    assert client_ip(request("testclient")) is None
    assert client_ip(request(None)) is None


def test_sign_in_answers_503_when_no_database_is_configured(client: TestClient) -> None:
    response = client.post("/api/v1/auth/otp/request", json={"phone": "+923001234567"})

    assert response.status_code == 503
    assert response.json()["code"] == "service_unavailable"
