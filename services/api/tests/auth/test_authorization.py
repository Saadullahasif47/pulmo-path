"""Shares, caregiver links and clinician access over HTTP as the runtime role (Section 7;
Section 11 items 6, 9 and 12; ``-m integration``)."""

import base64
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest

from app.core.security import totp
from tests.auth.conftest import ADULT, DEVICE, AuthWorld, new_phone

pytestmark = pytest.mark.integration

API = "/api/v1"


@dataclass(frozen=True)
class Account:
    id: str
    headers: dict[str, str]


def _sign_in(world: AuthWorld) -> Account:
    phone = new_phone()
    world.client.post(f"{API}/auth/otp/request", json={"phone": phone})
    tokens = world.client.post(
        f"{API}/auth/otp/verify",
        json={"phone": phone, "code": world.sms.sent[phone], "device": DEVICE, **ADULT},
    ).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    user_id = world.client.get(f"{API}/me", headers=headers).json()["id"]
    return Account(str(user_id), headers)


def _prove_mfa(world: AuthWorld, account: Account) -> None:
    setup = world.client.post(f"{API}/auth/mfa/totp/setup", headers=account.headers).json()
    secret_b32 = str(setup["secret"])
    secret = base64.b32decode(secret_b32 + "=" * (-len(secret_b32) % 8))
    code = totp.code_at_step(secret, totp.step_at(datetime.now(UTC)))
    response = world.client.post(
        f"{API}/auth/mfa/totp/verify", headers=account.headers, json={"code": code}
    )
    assert response.status_code == 204


def _clinic(world: AuthWorld, clinician: Account) -> str:
    clinic = str(
        world.owner_scalar("INSERT INTO clinics (name) VALUES ('Fixture clinic') RETURNING id")
    )
    world.owner_sql(
        "INSERT INTO clinic_memberships (clinic_id, user_id, role) VALUES (:c, :u, 'clinician')",
        c=clinic,
        u=clinician.id,
    )
    return clinic


def _consent(world: AuthWorld, patient: Account, kind: str) -> str:
    return str(
        world.owner_scalar(
            "INSERT INTO consents (user_id, consent_type, document_version, granted) "
            "VALUES (:u, :k, 'v1', true) RETURNING id",
            u=patient.id,
            k=kind,
        )
    )


def _share(world: AuthWorld, patient: Account, clinic: str) -> str:
    return str(
        world.owner_scalar(
            "INSERT INTO patient_clinic_shares (patient_id, clinic_id, permissions, consent_id) "
            "VALUES (:p, :c, ARRAY['view_reports'], :consent) RETURNING id",
            p=patient.id,
            c=clinic,
            consent=_consent(world, patient, "clinic_share"),
        )
    )


def _link(world: AuthWorld, patient: Account, caregiver: Account) -> str:
    return str(
        world.owner_scalar(
            "INSERT INTO caregiver_links (patient_id, caregiver_id, permissions, consent_id) "
            "VALUES (:p, :g, ARRAY['view_alerts'], :consent) RETURNING id",
            p=patient.id,
            g=caregiver.id,
            consent=_consent(world, patient, "caregiver_share"),
        )
    )


def test_a_patient_sees_and_revokes_only_their_own_shares(auth_world: AuthWorld) -> None:
    client = auth_world.client
    patient, other, clinician = _sign_in(auth_world), _sign_in(auth_world), _sign_in(auth_world)
    clinic = _clinic(auth_world, clinician)
    share = _share(auth_world, patient, clinic)
    others_share = _share(auth_world, other, clinic)

    listed = client.get(f"{API}/me/shares", headers=patient.headers).json()
    assert [(s["id"], s["clinic_name"], s["permissions"]) for s in listed] == [
        (share, "Fixture clinic", ["view_reports"])
    ]
    # Someone else's share is "not found", and stays active.
    foreign = client.delete(f"{API}/me/shares/{others_share}", headers=patient.headers)
    assert foreign.status_code == 404
    assert len(client.get(f"{API}/me/shares", headers=other.headers).json()) == 1

    assert client.delete(f"{API}/me/shares/{share}", headers=patient.headers).status_code == 204
    assert client.get(f"{API}/me/shares", headers=patient.headers).json() == []
    assert client.delete(f"{API}/me/shares/{share}", headers=patient.headers).status_code == 404
    audited = auth_world.owner_scalar(
        "SELECT count(*) FROM audit_logs WHERE action = 'clinic_share_revoked' "
        "AND target_id = :s AND actor_id = :p",
        s=share,
        p=patient.id,
    )
    assert audited == 1


def test_a_patient_unlinks_a_caregiver(auth_world: AuthWorld) -> None:
    client = auth_world.client
    patient, caregiver = _sign_in(auth_world), _sign_in(auth_world)
    link = _link(auth_world, patient, caregiver)

    listed = client.get(f"{API}/me/caregiver-links", headers=patient.headers).json()
    assert [(item["id"], item["caregiver_id"]) for item in listed] == [(link, caregiver.id)]
    # The caregiver cannot revoke the patient's link.
    revoke = f"{API}/me/caregiver-links/{link}"
    assert client.delete(revoke, headers=caregiver.headers).status_code == 404
    assert client.delete(revoke, headers=patient.headers).status_code == 204
    assert client.get(f"{API}/me/caregiver-links", headers=patient.headers).json() == []


def test_clinicians_need_membership_and_mfa_and_every_list_is_audited(
    auth_world: AuthWorld,
) -> None:
    client = auth_world.client
    patient, clinician, outsider = _sign_in(auth_world), _sign_in(auth_world), _sign_in(auth_world)
    clinic = _clinic(auth_world, clinician)
    share = _share(auth_world, patient, clinic)
    url = f"{API}/clinics/{clinic}/patients"

    without_mfa = client.get(url, headers=clinician.headers)
    assert (without_mfa.status_code, without_mfa.json()["code"]) == (403, "mfa_required")

    _prove_mfa(auth_world, clinician)
    listed = client.get(url, headers=clinician.headers).json()
    assert [(row["patient_id"], row["share_id"]) for row in listed] == [(patient.id, share)]

    _prove_mfa(auth_world, outsider)
    denied = client.get(url, headers=outsider.headers)
    assert (denied.status_code, denied.json()["code"]) == (403, "forbidden")
    unknown_clinic = client.get(f"{API}/clinics/{uuid.uuid4()}/patients", headers=clinician.headers)
    assert unknown_clinic.status_code == 403

    # DEC-05: a patient who asked for deletion drops out of the clinic's list at once.
    auth_world.owner_sql(
        "UPDATE users SET status = 'deletion_requested' WHERE id = :u", u=patient.id
    )
    assert client.get(url, headers=clinician.headers).json() == []
    audited = auth_world.owner_scalar(
        "SELECT count(*) FROM audit_logs WHERE action = 'clinic_patients_listed' "
        "AND target_id = :c AND actor_id = :u",
        c=clinic,
        u=clinician.id,
    )
    assert audited == 2
