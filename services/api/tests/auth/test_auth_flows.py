"""Sign-in, refresh rotation, device revocation, MFA and the auth isolation cases (Section 11
items 5-10), end to end over HTTP as the real runtime role (``-m integration``)."""

import base64
from datetime import UTC, datetime

import pytest

from app.core.security import totp
from tests.auth.conftest import ADULT, DEVICE, AuthWorld, new_email, new_phone

pytestmark = pytest.mark.integration

API = "/api/v1"


def _otp_sign_in(world: AuthWorld, phone: str) -> dict[str, str]:
    assert world.client.post(f"{API}/auth/otp/request", json={"phone": phone}).status_code == 202
    response = world.client.post(
        f"{API}/auth/otp/verify",
        json={"phone": phone, "code": world.sms.sent[phone], "device": DEVICE, **ADULT},
    )
    assert response.status_code == 200, response.text
    tokens: dict[str, str] = response.json()
    return tokens


def _bearer(tokens: dict[str, str]) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def _code(response_json: dict[str, str]) -> str:
    return str(response_json["code"])


def test_phone_sign_in_works_once_per_code_and_opens_a_session(auth_world: AuthWorld) -> None:
    phone = new_phone()
    client = auth_world.client
    assert client.post(f"{API}/auth/otp/request", json={"phone": phone}).status_code == 202
    code = auth_world.sms.sent[phone]
    wrong = "000000" if code != "000000" else "111111"

    bad = client.post(
        f"{API}/auth/otp/verify", json={"phone": phone, "code": wrong, "device": DEVICE, **ADULT}
    )
    good = client.post(
        f"{API}/auth/otp/verify", json={"phone": phone, "code": code, "device": DEVICE, **ADULT}
    )
    again = client.post(
        f"{API}/auth/otp/verify", json={"phone": phone, "code": code, "device": DEVICE, **ADULT}
    )

    assert _code(bad.json()) == "invalid_code"
    assert good.status_code == 200
    assert _code(again.json()) == "invalid_code"  # single use
    tokens = good.json()
    me = client.get(f"{API}/me", headers=_bearer(tokens))
    assert me.status_code == 200
    assert me.json()["phone"] == phone
    sessions = client.get(f"{API}/me/sessions", headers=_bearer(tokens)).json()
    assert [(s["current"], s["platform"]) for s in sessions] == [(True, "android")]


def test_refresh_rotates_and_reuse_ends_the_session(auth_world: AuthWorld) -> None:
    client = auth_world.client
    first = _otp_sign_in(auth_world, new_phone())

    second = client.post(f"{API}/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert second.status_code == 200
    assert second.json()["refresh_token"] != first["refresh_token"]
    assert second.json()["session_id"] == first["session_id"]

    reuse = client.post(f"{API}/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert _code(reuse.json()) == "refresh_token_reused"
    # The whole session is gone: the newer refresh token and the access token stop working.
    after = client.post(
        f"{API}/auth/refresh", json={"refresh_token": second.json()["refresh_token"]}
    )
    assert _code(after.json()) == "invalid_refresh_token"
    assert _code(client.get(f"{API}/me", headers=_bearer(second.json())).json()) == (
        "session_inactive"
    )


def test_password_sign_in_never_reveals_whether_an_account_exists(auth_world: AuthWorld) -> None:
    client = auth_world.client
    email = new_email()
    body = {"email": email.upper(), "password": "long enough password", "device": DEVICE}

    created = client.post(f"{API}/auth/register", json={**body, **ADULT})
    duplicate = client.post(f"{API}/auth/register", json={**body, **ADULT})
    wrong = client.post(f"{API}/auth/login", json={**body, "password": "a wrong password"})
    unknown = client.post(f"{API}/auth/login", json={**body, "email": new_email()})
    right = client.post(f"{API}/auth/login", json=body)

    assert created.status_code == 201
    assert _code(duplicate.json()) == "email_taken"
    assert (wrong.status_code, _code(wrong.json())) == (401, "invalid_credentials")
    assert (unknown.status_code, _code(unknown.json())) == (401, "invalid_credentials")
    assert right.status_code == 200
    assert client.get(f"{API}/me", headers=_bearer(right.json())).json()["email"] == email


def test_short_passwords_and_malformed_phones_are_refused(auth_world: AuthWorld) -> None:
    client = auth_world.client
    short = client.post(
        f"{API}/auth/register",
        json={"email": new_email(), "password": "tiny-pw", "device": DEVICE, **ADULT},
    )
    phone = client.post(f"{API}/auth/otp/request", json={"phone": "03001234567"})

    assert short.status_code == 422
    assert phone.status_code == 422
    assert "tiny-pw" not in short.text  # submitted values are never echoed


def test_a_user_can_sign_out_other_devices_at_once(auth_world: AuthWorld) -> None:
    client = auth_world.client
    phone = new_phone()
    laptop = _otp_sign_in(auth_world, phone)
    handset = _otp_sign_in(auth_world, phone)

    revoked = client.delete(f"{API}/me/sessions/{handset['session_id']}", headers=_bearer(laptop))
    assert revoked.status_code == 204
    assert _code(client.get(f"{API}/me", headers=_bearer(handset)).json()) == "session_inactive"
    # Someone else's session, or one already gone, is simply not found.
    stranger = _otp_sign_in(auth_world, new_phone())
    for target in (stranger["session_id"], handset["session_id"]):
        missing = client.delete(f"{API}/me/sessions/{target}", headers=_bearer(laptop))
        assert missing.status_code == 404
    assert client.get(f"{API}/me", headers=_bearer(stranger)).status_code == 200

    assert client.post(f"{API}/auth/logout", headers=_bearer(laptop)).status_code == 204
    assert _code(client.get(f"{API}/me", headers=_bearer(laptop)).json()) == "session_inactive"


def test_totp_enrolment_marks_the_session_and_refuses_replays(auth_world: AuthWorld) -> None:
    client = auth_world.client
    tokens = _otp_sign_in(auth_world, new_phone())
    headers = _bearer(tokens)

    setup = client.post(f"{API}/auth/mfa/totp/setup", headers=headers)
    assert setup.status_code == 200
    secret_b32 = setup.json()["secret"]
    secret = base64.b32decode(secret_b32 + "=" * (-len(secret_b32) % 8))
    code = totp.code_at_step(secret, totp.step_at(datetime.now(UTC)))

    assert (
        client.post(f"{API}/auth/mfa/totp/verify", headers=headers, json={"code": code}).status_code
        == 204
    )
    replay = client.post(f"{API}/auth/mfa/totp/verify", headers=headers, json={"code": code})
    assert _code(replay.json()) == "invalid_code"
    me = client.get(f"{API}/me", headers=headers).json()
    assert (me["mfa_enabled"], me["session_mfa_verified"]) == (True, True)
    again = client.post(f"{API}/auth/mfa/totp/setup", headers=headers)
    assert _code(again.json()) == "mfa_already_enabled"


def test_sign_in_code_requests_are_rate_limited_per_number(auth_world: AuthWorld) -> None:
    phone = new_phone()
    statuses = [
        auth_world.client.post(f"{API}/auth/otp/request", json={"phone": phone}).status_code
        for _ in range(6)
    ]

    assert statuses == [202] * 5 + [429]


def test_requests_without_a_valid_token_are_refused(auth_world: AuthWorld) -> None:
    client = auth_world.client

    assert _code(client.get(f"{API}/me").json()) == "unauthenticated"
    garbage = client.get(f"{API}/me", headers={"Authorization": "Bearer not-a-token"})
    assert _code(garbage.json()) == "invalid_token"


def test_an_expired_session_fails_closed(auth_world: AuthWorld) -> None:
    """Isolation case "expired session" (Section 11 item 10; Step 0.13)."""
    tokens = _otp_sign_in(auth_world, new_phone())
    auth_world.owner_sql(
        "UPDATE device_sessions SET created_at = NOW() - interval '31 days', "
        "expires_at = NOW() - interval '1 day' WHERE id = :sid",
        sid=tokens["session_id"],
    )

    me = auth_world.client.get(f"{API}/me", headers=_bearer(tokens))
    refresh = auth_world.client.post(
        f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )

    assert _code(me.json()) == "session_inactive"
    assert _code(refresh.json()) == "invalid_refresh_token"


def test_a_deleted_account_fails_closed(auth_world: AuthWorld) -> None:
    """Isolation case "deleted account" (Section 11 item 10; Step 0.13)."""
    phone = new_phone()
    tokens = _otp_sign_in(auth_world, phone)
    auth_world.owner_sql(
        "UPDATE users SET status = 'deidentified', phone_e164 = NULL WHERE phone_e164 = :phone",
        phone=phone,
    )

    me = auth_world.client.get(f"{API}/me", headers=_bearer(tokens))
    refresh = auth_world.client.post(
        f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )

    assert _code(me.json()) == "session_inactive"
    assert _code(refresh.json()) == "invalid_refresh_token"


@pytest.mark.safety_case("S23")
def test_sign_up_under_18_is_refused_with_an_explanation_and_nothing_is_stored(
    auth_world: AuthWorld,
) -> None:
    client = auth_world.client
    year = datetime.now(UTC).year
    phone, email = new_phone(), new_email()
    assert client.post(f"{API}/auth/otp/request", json={"phone": phone}).status_code == 202
    code = auth_world.sms.sent[phone]

    child = client.post(
        f"{API}/auth/otp/verify",
        json={"phone": phone, "code": code, "device": DEVICE, "birth_year": year - 15},
    )
    registered = client.post(
        f"{API}/auth/register",
        json={
            "email": email,
            "password": "long enough password",
            "device": DEVICE,
            "birth_year": year - 17,
            "confirms_adult": True,
        },
    )

    for response in (child, registered):
        assert (response.status_code, _code(response.json())) == (403, "under_18")
        assert "18" in response.json()["message"]
    stored = auth_world.owner_scalar(
        "SELECT count(*) FROM users WHERE phone_e164 = :phone OR email = :email",
        phone=phone,
        email=email,
    )
    assert stored == 0
    # The refusal did not use up the code: an adult entering a birth year can still sign up.
    adult = client.post(
        f"{API}/auth/otp/verify", json={"phone": phone, "code": code, "device": DEVICE, **ADULT}
    )
    assert adult.status_code == 200


@pytest.mark.safety_case("S23")
def test_sign_up_needs_a_birth_year_and_the_boundary_year_needs_confirmation(
    auth_world: AuthWorld,
) -> None:
    client = auth_world.client
    year = datetime.now(UTC).year
    phone = new_phone()
    assert client.post(f"{API}/auth/otp/request", json={"phone": phone}).status_code == 202

    no_year = client.post(
        f"{API}/auth/otp/verify",
        json={"phone": phone, "code": auth_world.sms.sent[phone], "device": DEVICE},
    )
    boundary = client.post(
        f"{API}/auth/register",
        json={
            "email": new_email(),
            "password": "long enough password",
            "device": DEVICE,
            "birth_year": year - 18,
        },
    )
    confirmed = client.post(
        f"{API}/auth/register",
        json={
            "email": new_email(),
            "password": "long enough password",
            "device": DEVICE,
            "birth_year": year - 18,
            "confirms_adult": True,
        },
    )

    no_year_email = client.post(
        f"{API}/auth/register",
        json={"email": new_email(), "password": "long enough password", "device": DEVICE},
    )
    assert (no_year.status_code, _code(no_year.json())) == (422, "birth_year_required")
    assert (no_year_email.status_code, _code(no_year_email.json())) == (422, "birth_year_required")
    assert (boundary.status_code, _code(boundary.json())) == (422, "adult_confirmation_needed")
    assert confirmed.status_code == 201


def test_a_returning_phone_user_signs_in_without_the_birth_year(auth_world: AuthWorld) -> None:
    client = auth_world.client
    phone = new_phone()
    _otp_sign_in(auth_world, phone)
    assert client.post(f"{API}/auth/otp/request", json={"phone": phone}).status_code == 202

    again = client.post(
        f"{API}/auth/otp/verify",
        json={"phone": phone, "code": auth_world.sms.sent[phone], "device": DEVICE},
    )

    assert again.status_code == 200
    stored = auth_world.owner_scalar(
        "SELECT birth_year FROM users WHERE phone_e164 = :phone", phone=phone
    )
    assert stored == ADULT["birth_year"]
