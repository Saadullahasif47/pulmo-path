"""Lung profile and peak-flow log over HTTP as the runtime role (``-m integration``).

Readings are labelled fixtures, not real measurements.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from tests.auth.conftest import AuthWorld
from tests.auth.test_authorization import Account, _sign_in

pytestmark = pytest.mark.integration

API = "/api/v1"


def _reading(minutes_ago: int, pef: int = 400, event: uuid.UUID | None = None) -> dict[str, object]:
    measured = datetime.now(UTC) - timedelta(minutes=minutes_ago)
    return {
        "client_event_id": str(event or uuid.uuid4()),
        "measured_at": measured.isoformat(),
        "pef_l_min": pef,
    }


def test_tb_history_is_a_self_report_and_treatment_puts_referral_first(
    auth_world: AuthWorld,
) -> None:
    client = auth_world.client
    account = _sign_in(auth_world)

    before = client.get(f"{API}/me/lung-profile", headers=account.headers).json()
    on_treatment = client.put(
        f"{API}/me/lung-profile", headers=account.headers, json={"tb_history": "on_treatment"}
    )
    treated = client.put(
        f"{API}/me/lung-profile", headers=account.headers, json={"tb_history": "treated_ge_2y"}
    )
    invalid = client.put(
        f"{API}/me/lung-profile", headers=account.headers, json={"tb_history": "cured"}
    )
    sneaky = client.put(
        f"{API}/me/lung-profile",
        headers=account.headers,
        json={"tb_history": "never", "tb_history_source": "clinician_confirmed"},
    )

    assert before["tb_history"] == "unknown" and before["care_referral_first"] is False
    assert on_treatment.status_code == 200
    assert on_treatment.json()["care_referral_first"] is True
    assert on_treatment.json()["tb_history_source"] == "self_report"
    assert treated.json()["care_referral_first"] is False
    assert invalid.status_code == 422
    assert sneaky.status_code == 422  # the source cannot be set by the patient


def test_profiles_are_private_to_each_account(auth_world: AuthWorld) -> None:
    client = auth_world.client
    alice, bob = _sign_in(auth_world), _sign_in(auth_world)
    client.put(f"{API}/me/lung-profile", headers=alice.headers, json={"tb_history": "on_treatment"})
    client.post(f"{API}/me/peak-flow", headers=alice.headers, json=_reading(5))

    assert client.get(f"{API}/me/lung-profile", headers=bob.headers).json()["tb_history"] == (
        "unknown"
    )
    assert client.get(f"{API}/me/peak-flow", headers=bob.headers).json() == []
    assert client.get(f"{API}/me/lung-profile").status_code == 401


@pytest.mark.safety_case("S24")
def test_a_retried_upload_is_stored_once_and_readings_are_ordered_by_measurement(
    auth_world: AuthWorld,
) -> None:
    client = auth_world.client
    account = _sign_in(auth_world)
    event = uuid.uuid4()
    older = _reading(120, pef=380, event=event)

    first = client.post(f"{API}/me/peak-flow", headers=account.headers, json=older)
    retried = client.post(f"{API}/me/peak-flow", headers=account.headers, json=older)
    newer = client.post(f"{API}/me/peak-flow", headers=account.headers, json=_reading(10, 410))
    # Sent last, measured in between: an offline phone syncing out of order.
    late = client.post(f"{API}/me/peak-flow", headers=account.headers, json=_reading(60, 395))

    assert (first.status_code, first.json()["status"]) == (201, "stored")
    assert (retried.status_code, retried.json()["status"]) == (200, "already_stored")
    assert retried.json()["reading"]["id"] == first.json()["reading"]["id"]
    assert newer.status_code == late.status_code == 201
    listed = client.get(f"{API}/me/peak-flow", headers=account.headers).json()
    assert [r["pef_l_min"] for r in listed] == [410, 395, 380]


@pytest.mark.safety_case("S26")
def test_readings_outside_the_physical_range_or_from_the_future_are_refused(
    auth_world: AuthWorld,
) -> None:
    client = auth_world.client
    account = _sign_in(auth_world)
    future = _reading(-30)

    responses = [
        client.post(f"{API}/me/peak-flow", headers=account.headers, json=_reading(5, pef=49)),
        client.post(f"{API}/me/peak-flow", headers=account.headers, json=_reading(5, pef=901)),
        client.post(f"{API}/me/peak-flow", headers=account.headers, json=future),
        client.post(
            f"{API}/me/peak-flow",
            headers=account.headers,
            json={**_reading(5), "measured_at": "2026-11-28T09:00:00"},  # no time zone
        ),
    ]

    assert [r.status_code for r in responses] == [422, 422, 422, 422]
    assert responses[2].json()["code"] == "measured_in_future"
    assert client.get(f"{API}/me/peak-flow", headers=account.headers).json() == []


def test_percent_of_personal_best_uses_the_stored_personal_best(auth_world: AuthWorld) -> None:
    client = auth_world.client
    account: Account = _sign_in(auth_world)
    auth_world.owner_sql(
        "INSERT INTO respiratory_profiles (user_id, personal_best_pef) VALUES (:uid, 500)",
        uid=account.id,
    )

    saved = client.post(f"{API}/me/peak-flow", headers=account.headers, json=_reading(5, 400))

    assert saved.json()["reading"]["pct_personal_best"] == 80


def test_the_respiratory_profile_is_the_patients_own_and_flags_follow_the_answers(
    auth_world: AuthWorld,
) -> None:
    client = auth_world.client
    account, other = _sign_in(auth_world), _sign_in(auth_world)
    url = f"{API}/me/respiratory-profile"

    empty = client.get(url, headers=account.headers).json()
    saved = client.put(
        url,
        headers=account.headers,
        json={
            "conditions": ["asthma", "post_tb_lung_disease", "asthma"],
            "smoking": "former",
            "smoke_exposure": ["biomass_cooking"],
            "triggers": ["smoke", "cold_air"],
            "inhalers": ["reliever"],
            "symptoms": ["cough", "night_sweats"],
        },
    )
    cleared = client.put(url, headers=account.headers, json={"conditions": ["diabetes"]})

    assert empty["conditions"] == [] and empty["smoking"] == "unknown"
    assert empty["sensitive_group"] is False and empty["tb_test_advised"] is False
    assert saved.status_code == 200
    body = saved.json()
    assert body["conditions"] == ["asthma", "post_tb_lung_disease"]  # repeated codes kept once
    assert body["sensitive_group"] is True  # lung disease (EPA sensitive group)
    assert body["tb_test_advised"] is True  # night sweats (WHO symptom screen)
    assert body["symptoms_reported_at"] is not None
    assert cleared.json()["sensitive_group"] is False and cleared.json()["symptoms"] == []
    assert cleared.json()["symptoms_reported_at"] is None
    assert client.get(url, headers=other.headers).json()["conditions"] == []
    assert client.get(url).status_code == 401
    for bad in ({"conditions": ["cancer"]}, {"inhalers": ["salbutamol 100 mcg"]}, {"dose": 2}):
        assert client.put(url, headers=account.headers, json=bad).status_code == 422


def _check_in(
    minutes_ago: int, level: int = 1, event: uuid.UUID | None = None
) -> dict[str, object]:
    logged = datetime.now(UTC) - timedelta(minutes=minutes_ago)
    return {
        "client_event_id": str(event or uuid.uuid4()),
        "logged_at": logged.isoformat(),
        "wheeze": level,
        "cough": level,
        "breathlessness": 0,
        "chest_tightness": 0,
        "night_waking": False,
        "activity_limited": False,
        "reliever_uses": 1,
    }


@pytest.mark.safety_case("S24")
def test_daily_health_checks_are_private_stored_once_and_summarised(
    auth_world: AuthWorld,
) -> None:
    client = auth_world.client
    account, other = _sign_in(auth_world), _sign_in(auth_world)
    url = f"{API}/me/symptoms"
    event = uuid.uuid4()

    first = client.post(url, headers=account.headers, json=_check_in(5, 2, event))
    again = client.post(url, headers=account.headers, json=_check_in(5, 2, event))
    out_of_range = client.post(url, headers=account.headers, json=_check_in(5, 4))
    future = client.post(url, headers=account.headers, json=_check_in(-60))
    client.put(
        f"{API}/me/respiratory-profile", headers=account.headers, json={"conditions": ["asthma"]}
    )
    history = client.get(url, headers=account.headers).json()

    assert first.status_code == 201 and first.json()["entry"]["score"] == 4
    assert again.status_code == 200 and again.json()["status"] == "already_stored"
    assert out_of_range.status_code == 422 and future.status_code == 422
    assert len(history["entries"]) == 1
    assert history["trend"]["direction"] == "not_enough_data"
    assert history["asthma_control"] is None  # fewer than 14 logged days
    assert client.get(url, headers=other.headers).json()["entries"] == []
    assert client.get(url).status_code == 401
