"""Row-level security on health tables, checked as the real runtime role (``-m integration``).

Each test runs in one transaction that is rolled back: fixtures are inserted as the owner, then
every check switches to ``lungguard_api`` with ``SET LOCAL ROLE`` and sets ``app.user_id`` for the
acting user, so the real RLS policies apply. Nothing is left in the database.
"""

from dataclasses import dataclass

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from tests.db import act_as, act_as_owner, expect_error, new_user, run_rolled_back, scalar

pytestmark = pytest.mark.integration

HEALTH_TABLES = (
    "respiratory_profiles",
    "action_plans",
    "symptom_logs",
    "peak_flow_logs",
    "exacerbation_events",
    "lung_profiles",
    "vulnerability_assessments",
)


@dataclass(frozen=True)
class World:
    patient: str
    other_patient: str
    clinician: str  # active clinician at clinic X; the patient shares with X
    other_clinic_clinician: str  # active clinician at clinic Y; no share with Y
    revoked_clinician: str  # clinician at clinic X whose membership was revoked
    caregiver: str  # linked to the patient
    share_id: str


async def _build_world(connection: AsyncConnection) -> World:
    patient = await new_user(connection)
    other_patient = await new_user(connection)
    clinician = await new_user(connection)
    other_clinic_clinician = await new_user(connection)
    revoked_clinician = await new_user(connection)
    caregiver = await new_user(connection)
    clinic_x = str(await scalar(connection, "INSERT INTO clinics (name) VALUES ('X') RETURNING id"))
    clinic_y = str(await scalar(connection, "INSERT INTO clinics (name) VALUES ('Y') RETURNING id"))

    membership = (
        "INSERT INTO clinic_memberships (clinic_id, user_id, role, status, revoked_at) "
        "VALUES (:clinic, :user, 'clinician', :status, :revoked_at)"
    )
    await connection.execute(
        text(membership),
        {"clinic": clinic_x, "user": clinician, "status": "active", "revoked_at": None},
    )
    await connection.execute(
        text(membership),
        {
            "clinic": clinic_y,
            "user": other_clinic_clinician,
            "status": "active",
            "revoked_at": None,
        },
    )
    await connection.execute(
        text(membership.replace(":revoked_at", "NOW()")),
        {"clinic": clinic_x, "user": revoked_clinician, "status": "revoked"},
    )

    async def consent(user: str, kind: str) -> str:
        return str(
            await scalar(
                connection,
                "INSERT INTO consents (user_id, consent_type, document_version, granted) "
                "VALUES (:u, :k, 'v1', true) RETURNING id",
                u=user,
                k=kind,
            )
        )

    share_id = str(
        await scalar(
            connection,
            "INSERT INTO patient_clinic_shares (patient_id, clinic_id, permissions, consent_id) "
            "VALUES (:p, :c, ARRAY['view_reports', 'set_action_plan'], :consent) RETURNING id",
            p=patient,
            c=clinic_x,
            consent=await consent(patient, "clinic_share"),
        )
    )
    await connection.execute(
        text(
            "INSERT INTO caregiver_links (patient_id, caregiver_id, permissions, consent_id) "
            "VALUES (:p, :g, ARRAY['view_alerts', 'view_status'], :consent)"
        ),
        {"p": patient, "g": caregiver, "consent": await consent(patient, "caregiver_share")},
    )
    for user in (patient, other_patient):
        await connection.execute(
            text(
                "INSERT INTO symptom_logs (user_id, client_event_id, logged_at, cough) "
                "VALUES (:u, gen_random_uuid(), NOW(), 2)"
            ),
            {"u": user},
        )
    return World(
        patient,
        other_patient,
        clinician,
        other_clinic_clinician,
        revoked_clinician,
        caregiver,
        share_id,
    )


async def _visible_log_owners(connection: AsyncConnection) -> set[str]:
    rows = (await connection.execute(text("SELECT user_id FROM symptom_logs"))).all()
    return {str(row.user_id) for row in rows}


def test_every_health_table_has_forced_rls() -> None:
    async def body(connection: AsyncConnection) -> None:
        rows = (
            await connection.execute(
                text(
                    "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class "
                    "WHERE relname = ANY(:tables)"
                ),
                {"tables": list(HEALTH_TABLES)},
            )
        ).all()
        assert {row.relname for row in rows} == set(HEALTH_TABLES)
        assert all(row.relrowsecurity and row.relforcerowsecurity for row in rows)

    run_rolled_back(body)


def test_without_a_user_in_the_session_nothing_is_readable() -> None:
    async def body(connection: AsyncConnection) -> None:
        await _build_world(connection)
        await connection.execute(text("SET LOCAL ROLE lungguard_api"))
        await expect_error(connection, "SELECT * FROM symptom_logs", "app.user_id")

    run_rolled_back(body)


def test_a_patient_sees_only_their_own_logs() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)

        await act_as(connection, world.patient)
        assert await _visible_log_owners(connection) == {world.patient}

        await act_as(connection, world.other_patient)
        assert await _visible_log_owners(connection) == {world.other_patient}

    run_rolled_back(body)


def test_a_patient_cannot_write_a_row_for_someone_else() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)
        await act_as(connection, world.other_patient)

        await expect_error(
            connection,
            "INSERT INTO symptom_logs (user_id, client_event_id, logged_at) "
            f"VALUES ('{world.patient}', gen_random_uuid(), NOW())",
            "row-level security",
        )

    run_rolled_back(body)


def test_a_clinician_with_an_active_share_reads_only_that_patient() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)
        await act_as(connection, world.clinician)

        assert await _visible_log_owners(connection) == {world.patient}

    run_rolled_back(body)


@pytest.mark.parametrize("who", ["other_clinic_clinician", "revoked_clinician", "caregiver"])
def test_wrong_clinic_revoked_membership_and_caregiver_see_no_logs(who: str) -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)
        await act_as(connection, getattr(world, who))

        assert await _visible_log_owners(connection) == set()

    run_rolled_back(body)


def test_revoking_the_share_removes_clinician_access_immediately() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)
        await connection.execute(
            text(
                "UPDATE patient_clinic_shares SET status = 'revoked', revoked_at = NOW() "
                "WHERE id = :id"
            ),
            {"id": world.share_id},
        )
        await act_as(connection, world.clinician)

        assert await _visible_log_owners(connection) == set()

    run_rolled_back(body)


def test_clinician_writes_follow_the_share_permissions() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)
        await act_as(connection, world.clinician)
        plan = (
            "INSERT INTO action_plans (user_id, green_text, yellow_text, red_text) "
            "VALUES ('{user}', 'fixture', 'fixture', 'fixture')"
        )

        # The share grants set_action_plan for this patient only.
        await connection.execute(text(plan.format(user=world.patient)))
        await expect_error(connection, plan.format(user=world.other_patient), "row-level security")
        # The share does not grant set_personal_best.
        await act_as_owner(connection)
        await connection.execute(
            text("INSERT INTO respiratory_profiles (user_id) VALUES (:u)"), {"u": world.patient}
        )
        await act_as(connection, world.clinician)
        updated = await connection.execute(
            text("UPDATE respiratory_profiles SET personal_best_pef = 400 WHERE user_id = :u"),
            {"u": world.patient},
        )
        assert updated.rowcount == 0

    run_rolled_back(body)


def test_runtime_role_cannot_delete_health_rows() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)
        await act_as(connection, world.patient)

        for table in HEALTH_TABLES:
            await expect_error(connection, f"DELETE FROM {table}", "permission denied")

    run_rolled_back(body)


def test_x_ray_derived_inputs_are_impossible_outside_sandbox() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)

        await expect_error(
            connection,
            "INSERT INTO lung_profiles (user_id, zones_involved, zones_source, sandbox) "
            f"VALUES ('{world.patient}', 3, 'research_model', false)",
            "check constraint",
        )
        await expect_error(
            connection,
            "INSERT INTO vulnerability_assessments "
            "(user_id, tier, reasons, reliability, rule_table_version, inputs_minimal, "
            "used_xray_input, sandbox) "
            f"VALUES ('{world.patient}', 2, ARRAY['zones'], 'limited', 'v0', '{{}}', true, false)",
            "check constraint",
        )
        await connection.execute(
            text(
                "INSERT INTO lung_profiles (user_id, zones_involved, zones_source, sandbox) "
                "VALUES (:u, 3, 'research_model', true)"
            ),
            {"u": world.patient},
        )

    run_rolled_back(body)
