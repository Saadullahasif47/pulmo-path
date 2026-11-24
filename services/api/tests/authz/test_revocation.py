"""Revocation (Master Plan Section 7; schema design F2-F4; S16, S36, S40), run with
``-m integration`` as the real runtime role."""

from dataclasses import dataclass

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from tests.db import (
    act_as,
    act_as_owner,
    expect_error,
    new_consent,
    new_user,
    run_rolled_back,
    scalar,
)

pytestmark = pytest.mark.integration


@dataclass(frozen=True)
class CaregiverWorld:
    patient: str
    caregiver: str
    stranger: str
    link: str
    consent: str


async def _caregiver_world(connection: AsyncConnection) -> CaregiverWorld:
    patient = await new_user(connection)
    caregiver = await new_user(connection)
    stranger = await new_user(connection)
    consent = await new_consent(connection, patient, "caregiver_share")
    link = str(
        await scalar(
            connection,
            "INSERT INTO caregiver_links (patient_id, caregiver_id, permissions, consent_id) "
            "VALUES (:p, :g, ARRAY['view_alerts'], :c) RETURNING id",
            p=patient,
            g=caregiver,
            c=consent,
        )
    )
    alert = (
        "INSERT INTO alerts (user_id, recipient_id, caregiver_link_id, channel, "
        "delivery_status, expires_at) VALUES (:p, :g, :l, 'push', :status, NOW() + interval '1 h')"
    )
    for status in ("queued", "queued", "sent"):
        await connection.execute(
            text(alert), {"p": patient, "g": caregiver, "l": link, "status": status}
        )
    return CaregiverWorld(patient, caregiver, stranger, link, consent)


async def _status_counts(connection: AsyncConnection, link: str) -> dict[str, int]:
    rows = (
        await connection.execute(
            text(
                "SELECT delivery_status, count(*) AS n FROM alerts "
                "WHERE caregiver_link_id = :l GROUP BY delivery_status"
            ),
            {"l": link},
        )
    ).all()
    return {row.delivery_status: row.n for row in rows}


@pytest.mark.safety_case("S40")
def test_revoking_a_caregiver_link_cancels_its_queued_alerts_in_one_transaction() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _caregiver_world(connection)

        await act_as(connection, world.patient)
        await connection.execute(
            text("SELECT revoke_caregiver_link(:l, :p)"), {"l": world.link, "p": world.patient}
        )

        await act_as_owner(connection)
        # F2: the two queued alerts are cancelled (row count, not just "no error"); the one
        # already sent is a past fact and stays as it is.
        assert await _status_counts(connection, world.link) == {"cancelled": 2, "sent": 1}
        link = (
            await connection.execute(
                text("SELECT status, revoked_at FROM caregiver_links WHERE id = :l"),
                {"l": world.link},
            )
        ).one()
        assert link.status == "revoked"
        assert link.revoked_at is not None
        withdrawn = await scalar(
            connection, "SELECT withdrawn_at FROM consents WHERE id = :c", c=world.consent
        )
        assert withdrawn is not None
        audited = await scalar(
            connection,
            "SELECT count(*) FROM audit_logs WHERE action = 'caregiver_link_revoked' "
            "AND target_id = :l AND actor_id = :p",
            l=world.link,
            p=world.patient,
        )
        assert audited == 1

    run_rolled_back(body)


def test_after_revocation_the_caregiver_sees_no_alerts() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _caregiver_world(connection)

        await act_as(connection, world.caregiver)
        assert await scalar(connection, "SELECT count(*) FROM alerts") == 3

        await act_as(connection, world.patient)
        await connection.execute(
            text("SELECT revoke_caregiver_link(:l, :p)"), {"l": world.link, "p": world.patient}
        )

        await act_as(connection, world.caregiver)
        assert await scalar(connection, "SELECT count(*) FROM alerts") == 0

    run_rolled_back(body)


REQUEST_DELETION = "UPDATE users SET status = 'deletion_requested' WHERE id = '{user}'"


def test_a_deletion_request_ends_caregiver_access_and_cancels_queued_alerts() -> None:
    """Decision DEC-09 (2026-11-24): caregivers lose access at once, like clinicians (DEC-05)."""

    async def body(connection: AsyncConnection) -> None:
        world = await _caregiver_world(connection)

        await act_as(connection, world.patient)
        await connection.execute(text(REQUEST_DELETION.format(user=world.patient)))

        await act_as_owner(connection)
        # Queued alerts are cancelled in the same transaction; the sent one stays as history.
        assert await _status_counts(connection, world.link) == {"cancelled": 2, "sent": 1}
        audited = await scalar(
            connection,
            "SELECT count(*) FROM audit_logs "
            "WHERE action = 'deletion_requested_caregiver_alerts_cancelled' "
            "AND target_id = :p AND actor_id = :p",
            p=world.patient,
        )
        assert audited == 1

        await act_as(connection, world.caregiver)
        assert await scalar(connection, "SELECT count(*) FROM alerts") == 0

        await act_as(connection, world.patient)
        await expect_error(
            connection,
            "INSERT INTO alerts (user_id, recipient_id, caregiver_link_id, channel, expires_at) "
            f"VALUES ('{world.patient}', '{world.caregiver}', '{world.link}', 'push', "
            "NOW() + interval '1 h')",
            "row-level security",
        )

    run_rolled_back(body)


def test_only_the_patient_in_the_session_can_request_their_deletion() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _caregiver_world(connection)

        for actor in (world.stranger, world.caregiver):
            await act_as(connection, actor)
            await expect_error(
                connection,
                REQUEST_DELETION.format(user=world.patient),
                "only the patient in the session can request deletion",
            )

        await act_as_owner(connection)
        assert await _status_counts(connection, world.link) == {"queued": 2, "sent": 1}

    run_rolled_back(body)


def test_only_the_patient_in_the_session_can_revoke() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _caregiver_world(connection)

        # F3: a caller cannot pass someone else's ID as the actor.
        await act_as(connection, world.caregiver)
        await expect_error(
            connection,
            f"SELECT revoke_caregiver_link('{world.link}', '{world.patient}')",
            "actor_is_not_session_user",
        )
        # A different patient acting as themself does not own the link.
        await act_as(connection, world.stranger)
        await expect_error(
            connection,
            f"SELECT revoke_caregiver_link('{world.link}', '{world.stranger}')",
            "not_found_or_not_owner",
        )

        await act_as_owner(connection)
        assert await _status_counts(connection, world.link) == {"queued": 2, "sent": 1}

    run_rolled_back(body)


def test_the_patient_can_only_cancel_alerts_not_change_them() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _caregiver_world(connection)
        await act_as(connection, world.patient)

        await expect_error(
            connection,
            f"UPDATE alerts SET delivery_status = 'sent' WHERE caregiver_link_id = '{world.link}'",
            "row-level security",
        )

    run_rolled_back(body)


def test_alerts_can_only_go_to_the_patient_or_an_active_linked_caregiver() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _caregiver_world(connection)
        await act_as(connection, world.patient)
        insert = (
            "INSERT INTO alerts (user_id, recipient_id, caregiver_link_id, channel, expires_at) "
            "VALUES ('{p}', '{r}', {link}, 'push', NOW() + interval '1 h')"
        )

        # To the patient themself: allowed.
        await connection.execute(text(insert.format(p=world.patient, r=world.patient, link="NULL")))
        # To the linked caregiver through the link: allowed.
        await connection.execute(
            text(insert.format(p=world.patient, r=world.caregiver, link=f"'{world.link}'"))
        )
        # To someone else through that link: refused.
        await expect_error(
            connection,
            insert.format(p=world.patient, r=world.stranger, link=f"'{world.link}'"),
            "row-level security",
        )

    run_rolled_back(body)


@pytest.mark.safety_case("S36")
def test_revoking_a_clinic_share_removes_clinician_access() -> None:
    async def body(connection: AsyncConnection) -> None:
        patient = await new_user(connection)
        clinician = await new_user(connection)
        clinic = str(
            await scalar(connection, "INSERT INTO clinics (name) VALUES ('X') RETURNING id")
        )
        await connection.execute(
            text(
                "INSERT INTO clinic_memberships (clinic_id, user_id, role) "
                "VALUES (:c, :u, 'clinician')"
            ),
            {"c": clinic, "u": clinician},
        )
        consent = await new_consent(connection, patient, "clinic_share")
        share = str(
            await scalar(
                connection,
                "INSERT INTO patient_clinic_shares (patient_id, clinic_id, permissions, "
                "consent_id) VALUES (:p, :c, ARRAY['view_reports'], :k) RETURNING id",
                p=patient,
                c=clinic,
                k=consent,
            )
        )
        await connection.execute(
            text(
                "INSERT INTO outdoor_plans (user_id, planned_start, duration_min, "
                "activity_category) VALUES (:p, NOW(), 30, 'light')"
            ),
            {"p": patient},
        )

        await act_as(connection, clinician)
        assert await scalar(connection, "SELECT count(*) FROM outdoor_plans") == 1

        await act_as(connection, patient)
        await connection.execute(
            text("SELECT revoke_clinic_share(:s, :p)"), {"s": share, "p": patient}
        )

        await act_as(connection, clinician)
        assert await scalar(connection, "SELECT count(*) FROM outdoor_plans") == 0
        await act_as_owner(connection)
        assert (
            await scalar(connection, "SELECT withdrawn_at FROM consents WHERE id = :k", k=consent)
            is not None
        )

    run_rolled_back(body)


def test_personal_tables_have_forced_rls() -> None:
    async def body(connection: AsyncConnection) -> None:
        tables = ["outdoor_plans", "outdoor_sessions", "recommendations", "alerts"]
        rows = (
            await connection.execute(
                text(
                    "SELECT relname FROM pg_class WHERE relname = ANY(:t) "
                    "AND relrowsecurity AND relforcerowsecurity"
                ),
                {"t": tables},
            )
        ).all()
        assert sorted(row.relname for row in rows) == sorted(tables)

    run_rolled_back(body)
