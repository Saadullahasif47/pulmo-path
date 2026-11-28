"""Consent API and data-subject requests over HTTP as the runtime role (Section 11 items 16-17;
DEC-05, DEC-09; ``-m integration``)."""

import hashlib
import secrets
from datetime import UTC, datetime

import pytest

from tests.auth.conftest import ADULT, DEVICE, AuthWorld, new_phone
from tests.auth.test_authorization import Account, _consent, _sign_in

pytestmark = pytest.mark.integration

API = "/api/v1"


def _publish(world: AuthWorld, status: str = "published") -> str:
    version = f"t-{secrets.token_hex(4)}"
    body = "Fixture terms (not a real consent text)."
    world.owner_sql(
        "INSERT INTO consent_documents (consent_type, version, language, title, body, "
        "body_sha256, status, published_at) VALUES ('app_terms', :version, 'en-PK', 'Terms', "
        ":body, :sha, :status, :published_at)",
        version=version,
        body=body,
        sha=hashlib.sha256(body.encode()).hexdigest(),
        status=status,
        published_at=None if status == "draft" else datetime.now(UTC),
    )
    return version


def _decide(world: AuthWorld, account: Account, version: str) -> dict[str, object]:
    response = world.client.post(
        f"{API}/me/consents",
        headers=account.headers,
        json={
            "consent_type": "app_terms",
            "document_version": version,
            "language": "en-PK",
            "granted": True,
        },
    )
    body: dict[str, object] = response.json()
    body["_status"] = response.status_code
    return body


def test_only_published_documents_are_listed_and_can_be_consented_to(
    auth_world: AuthWorld,
) -> None:
    client = auth_world.client
    account = _sign_in(auth_world)
    draft = _publish(auth_world, status="draft")
    published = _publish(auth_world)

    listed = client.get(f"{API}/consents/documents", params={"language": "en-PK"}).json()
    terms = [doc for doc in listed if doc["consent_type"] == "app_terms"]
    assert [doc["version"] for doc in terms] == [published]

    granted = _decide(auth_world, account, published)
    assert (granted["_status"], granted["consent_type"], granted["granted"]) == (
        201,
        "app_terms",
        True,
    )
    refused = _decide(auth_world, account, draft)
    assert (refused["_status"], refused["code"]) == (409, "document_not_published")


def test_consents_are_withdrawn_not_deleted_and_shares_go_through_revocation(
    auth_world: AuthWorld,
) -> None:
    client = auth_world.client
    account, other = _sign_in(auth_world), _sign_in(auth_world)
    consent = str(_decide(auth_world, account, _publish(auth_world))["id"])
    share_consent = _consent(auth_world, account, "clinic_share")
    others = _consent(auth_world, other, "research")

    withdraw = f"{API}/me/consents/{{}}/withdraw"
    assert client.post(withdraw.format(consent), headers=account.headers).status_code == 204
    assert client.post(withdraw.format(consent), headers=account.headers).status_code == 404
    assert client.post(withdraw.format(others), headers=account.headers).status_code == 404
    through_share = client.post(withdraw.format(share_consent), headers=account.headers)
    assert (through_share.status_code, through_share.json()["code"]) == (
        409,
        "withdraw_through_share",
    )

    history = client.get(f"{API}/me/consents", headers=account.headers).json()
    mine = {row["id"]: row for row in history}
    assert mine[consent]["withdrawn_at"] is not None  # kept, with its withdrawal time
    assert mine[share_consent]["withdrawn_at"] is None


def test_data_requests_are_recorded_and_correction_needs_details(auth_world: AuthWorld) -> None:
    client = auth_world.client
    account = _sign_in(auth_world)
    url = f"{API}/me/data-requests"

    vague = client.post(url, headers=account.headers, json={"request_type": "correct"})
    export = client.post(url, headers=account.headers, json={"request_type": "export"})
    correct = client.post(
        url,
        headers=account.headers,
        json={"request_type": "correct", "notes": "My birth year is wrong."},
    )

    assert (vague.status_code, vague.json()["code"]) == (422, "notes_required")
    assert (export.status_code, export.json()["status"]) == (202, "received")
    assert correct.status_code == 202
    listed = client.get(url, headers=account.headers).json()
    assert {row["request_type"] for row in listed} == {"export", "correct"}


def test_a_deletion_request_ends_every_session_and_blocks_sign_in(auth_world: AuthWorld) -> None:
    client = auth_world.client
    phone = new_phone()
    client.post(f"{API}/auth/otp/request", json={"phone": phone})
    tokens = client.post(
        f"{API}/auth/otp/verify",
        json={"phone": phone, "code": auth_world.sms.sent[phone], "device": DEVICE, **ADULT},
    ).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    user_id = client.get(f"{API}/me", headers=headers).json()["id"]

    deletion = client.post(
        f"{API}/me/data-requests", headers=headers, json={"request_type": "delete"}
    )
    assert deletion.status_code == 202

    me = client.get(f"{API}/me", headers=headers)
    assert me.json()["code"] == "session_inactive"
    refresh = client.post(f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refresh.json()["code"] == "invalid_refresh_token"
    client.post(f"{API}/auth/otp/request", json={"phone": phone})
    again = client.post(
        f"{API}/auth/otp/verify",
        json={"phone": phone, "code": auth_world.sms.sent[phone], "device": DEVICE, **ADULT},
    )
    assert (again.status_code, again.json()["code"]) == (403, "account_unavailable")
    status = auth_world.owner_scalar("SELECT status FROM users WHERE id = :u", u=user_id)
    revoked = auth_world.owner_scalar(
        "SELECT count(*) FROM device_sessions WHERE user_id = :u "
        "AND revoked_reason = 'deletion_requested'",
        u=user_id,
    )
    assert (status, revoked) == ("deletion_requested", 1)
