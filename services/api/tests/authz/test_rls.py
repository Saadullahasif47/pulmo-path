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
            "INSERT INTO action_plans (user_id, green_text, yellow_text, red_text, "
            "set_by_clinician) VALUES ('{user}', 'fixture', 'fixture', 'fixture', '{clinician}')"
        )

        # The share grants set_action_plan for this patient only.
        await connection.execute(text(plan.format(user=world.patient, clinician=world.clinician)))
        await expect_error(
            connection,
            plan.format(user=world.other_patient, clinician=world.clinician),
            "row-level security",
        )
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


def test_a_deletion_request_ends_clinician_access_at_once() -> None:
    """Decision DEC-05 (2026-11-24): no reading or writing once deletion is requested."""

    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)
        await connection.execute(
            text("UPDATE users SET status = 'deletion_requested' WHERE id = :u"),
            {"u": world.patient},
        )
        await act_as(connection, world.clinician)

        assert await _visible_log_owners(connection) == set()
        await expect_error(
            connection,
            "INSERT INTO action_plans (user_id, green_text, yellow_text, red_text, "
            f"set_by_clinician) VALUES ('{world.patient}', 'x', 'x', 'x', '{world.clinician}')",
            "row-level security",
        )

    run_rolled_back(body)


ACTION_PLAN = (
    "INSERT INTO action_plans (user_id, green_text, yellow_text, red_text, set_by_clinician) "
    "VALUES ('{user}', 'fixture', 'fixture', 'fixture', {set_by})"
)


def test_a_patient_entered_action_plan_cannot_claim_a_clinician() -> None:
    """Decision DEC-08: patient-entered plans stay visibly patient-entered."""

    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)
        await act_as(connection, world.patient)

        await expect_error(
            connection,
            ACTION_PLAN.format(user=world.patient, set_by=f"'{world.clinician}'"),
            "cannot name a clinician",
        )
        await connection.execute(text(ACTION_PLAN.format(user=world.patient, set_by="NULL")))

    run_rolled_back(body)


def test_a_clinician_plan_records_the_clinician_who_wrote_it() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)
        await act_as(connection, world.clinician)

        for set_by in ("NULL", f"'{world.other_clinic_clinician}'"):
            await expect_error(
                connection,
                ACTION_PLAN.format(user=world.patient, set_by=set_by),
                "must be the clinician writing the plan",
            )
        await connection.execute(
            text(ACTION_PLAN.format(user=world.patient, set_by=f"'{world.clinician}'"))
        )

    run_rolled_back(body)


def test_personal_best_confirmation_belongs_to_the_confirming_clinician() -> None:
    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)
        await connection.execute(
            text(
                "UPDATE patient_clinic_shares SET permissions = permissions || "
                "ARRAY['set_personal_best'] WHERE id = :id"
            ),
            {"id": world.share_id},
        )
        await connection.execute(
            text("INSERT INTO respiratory_profiles (user_id) VALUES (:u)"), {"u": world.patient}
        )
        patient_set = (
            "UPDATE respiratory_profiles SET personal_best_pef = {pef}, "
            "clinician_confirmed_by = {by}, clinician_confirmed_at = {at} "
            f"WHERE user_id = '{world.patient}'"
        )

        await act_as(connection, world.patient)
        await expect_error(
            connection,
            patient_set.format(pef=400, by=f"'{world.clinician}'", at="NOW()"),
            "cannot be clinician-confirmed",
        )
        await connection.execute(text(patient_set.format(pef=400, by="NULL", at="NULL")))

        await act_as(connection, world.clinician)
        await expect_error(
            connection,
            patient_set.format(pef=420, by="NULL", at="NULL"),
            "must record that clinician as confirming",
        )
        confirmed = await connection.execute(
            text(patient_set.format(pef=420, by=f"'{world.clinician}'", at="NOW()"))
        )
        assert confirmed.rowcount == 1

        # The patient may edit other fields but not the clinician's confirmation.
        await act_as(connection, world.patient)
        await connection.execute(
            text("UPDATE respiratory_profiles SET smoking_status = 'never' WHERE user_id = :u"),
            {"u": world.patient},
        )
        await expect_error(
            connection,
            "UPDATE respiratory_profiles SET clinician_confirmed_by = NULL "
            f"WHERE user_id = '{world.patient}'",
            "cannot change the clinician confirmation",
        )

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


def test_xray_uploads_are_owner_only_sandbox_and_never_deleted_by_the_app() -> None:
    """Migration 0009: who uploaded which Lung Check image (research data; no clinician read)."""

    async def body(connection: AsyncConnection) -> None:
        world = await _build_world(connection)
        forced = await scalar(
            connection,
            "SELECT relrowsecurity AND relforcerowsecurity FROM pg_class "
            "WHERE relname = 'research_xray_uploads'",
        )
        assert forced is True
        await act_as(connection, world.patient)
        await connection.execute(
            text(
                "INSERT INTO research_xray_uploads (upload_id, user_id, sha256, width, height) "
                "VALUES (gen_random_uuid(), :uid, :sha, 300, 400)"
            ),
            {"uid": world.patient, "sha": "a" * 64},
        )
        assert await scalar(connection, "SELECT count(*) FROM research_xray_uploads") == 1
        await expect_error(connection, "DELETE FROM research_xray_uploads", "permission denied")

        await act_as(connection, world.other_patient)
        assert await scalar(connection, "SELECT count(*) FROM research_xray_uploads") == 0
        await act_as(connection, world.clinician)
        assert await scalar(connection, "SELECT count(*) FROM research_xray_uploads") == 0
        await act_as(connection, world.patient)
        await expect_error(
            connection,
            "INSERT INTO research_xray_uploads (upload_id, user_id, sha256, width, height, "
            "sandbox) VALUES (gen_random_uuid(), app_current_user_id(), repeat('b', 64), 1, 1, "
            "false)",
            "violates check constraint",
        )

    run_rolled_back(body)
