"""Schema rules from migration 0001, checked on the real database (run with ``-m integration``).

Needs MIGRATION_DATABASE_URL (owner role) and API_ROLE_DATABASE_URL (lungguard_api). Locally the
tests skip without them; CI sets REQUIRE_INTEGRATION=1 so a missing URL fails instead. Every test
works inside a transaction that is rolled back, so nothing is left behind.
"""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from tests.db import expect_error, new_consent, new_user, run_rolled_back

pytestmark = pytest.mark.integration


def test_runtime_role_cannot_bypass_rls_and_owns_no_tables() -> None:
    async def body(connection: AsyncConnection) -> None:
        role = (
            await connection.execute(
                text(
                    "SELECT rolsuper, rolbypassrls, rolcanlogin, rolcreaterole, rolcreatedb "
                    "FROM pg_roles WHERE rolname = 'lungguard_api'"
                )
            )
        ).one()
        assert tuple(role) == (False, False, True, False, False)
        owned = (
            await connection.execute(
                text("SELECT count(*) FROM pg_tables WHERE tableowner = 'lungguard_api'")
            )
        ).scalar_one()
        assert owned == 0

    run_rolled_back(body)


def test_no_foreign_key_cascades_on_delete() -> None:
    async def body(connection: AsyncConnection) -> None:
        cascades = (
            await connection.execute(
                text(
                    "SELECT conrelid::regclass::text, conname FROM pg_constraint "
                    "WHERE contype = 'f' AND confdeltype = 'c'"
                )
            )
        ).all()
        assert cascades == []

    run_rolled_back(body)


def test_retention_classes_are_seeded_as_pending_review() -> None:
    async def body(connection: AsyncConnection) -> None:
        query = "SELECT retention_class, keep_for_days, action_after, basis FROM retention_policies"
        rows = (await connection.execute(text(query))).all()
        assert {row.retention_class for row in rows} == {
            "health_profile",
            "clinical_plan",
            "health_log",
            "location",
            "recommendation",
            "financial",
            "audit",
            "research",
        }
        for row in rows:
            assert row.keep_for_days is None
            assert row.action_after == "review"
            assert row.basis.startswith("PENDING")

    run_rolled_back(body)


def test_a_share_can_only_use_the_patients_own_clinic_share_consent() -> None:
    async def body(connection: AsyncConnection) -> None:
        patient = await new_user(connection)
        other = await new_user(connection)
        clinic = (
            await connection.execute(
                text("INSERT INTO clinics (name) VALUES ('Fixture clinic') RETURNING id")
            )
        ).scalar_one()
        own_consent = await new_consent(connection, patient, "clinic_share")
        research_consent = await new_consent(connection, patient, "research")
        insert = (
            "INSERT INTO patient_clinic_shares (patient_id, clinic_id, permissions, consent_id) "
            "VALUES ('{patient}', '{clinic}', ARRAY['view_reports'], '{consent}')"
        )

        # Another person's consent cannot back this patient's share.
        await expect_error(
            connection,
            insert.format(patient=other, clinic=clinic, consent=own_consent),
            "foreign key",
        )
        # A consent of the wrong type cannot back a share.
        await expect_error(
            connection,
            insert.format(patient=patient, clinic=clinic, consent=research_consent),
            "foreign key",
        )
        # The patient's own clinic_share consent works.
        await connection.execute(
            text(insert.format(patient=patient, clinic=clinic, consent=own_consent))
        )

    run_rolled_back(body)


def test_check_constraints_reject_invalid_values() -> None:
    async def body(connection: AsyncConnection) -> None:
        patient = await new_user(connection)
        consent = await new_consent(connection, patient, "caregiver_share")
        link = (
            "INSERT INTO caregiver_links (patient_id, caregiver_id, permissions, consent_id) "
            "VALUES ('{patient}', '{caregiver}', {permissions}, '{consent}')"
        )

        await expect_error(
            connection,
            "INSERT INTO users (email, preferred_language) VALUES ('x@fixture.invalid', 'fr-FR')",
            "check constraint",
        )
        await expect_error(
            connection,
            "INSERT INTO users (city) VALUES ('Lahore')",
            "check constraint",
        )
        # A patient cannot be their own caregiver.
        await expect_error(
            connection,
            link.format(
                patient=patient,
                caregiver=patient,
                permissions="ARRAY['view_alerts']",
                consent=consent,
            ),
            "check constraint",
        )
        caregiver = await new_user(connection)
        for permissions in ("ARRAY['read_raw_logs']", "ARRAY[]::TEXT[]"):
            await expect_error(
                connection,
                link.format(
                    patient=patient,
                    caregiver=caregiver,
                    permissions=permissions,
                    consent=consent,
                ),
                "check constraint",
            )
        # Revoked status without a revocation time is inconsistent.
        await expect_error(
            connection,
            "INSERT INTO caregiver_links "
            "(patient_id, caregiver_id, permissions, consent_id, status) VALUES "
            f"('{patient}', '{caregiver}', ARRAY['view_alerts'], '{consent}', 'revoked')",
            "check constraint",
        )

    run_rolled_back(body)


def test_audit_log_is_append_only_for_the_runtime_role() -> None:
    async def body(connection: AsyncConnection) -> None:
        await connection.execute(text("INSERT INTO audit_logs (action) VALUES ('fixture_event')"))
        await expect_error(
            connection, "UPDATE audit_logs SET action = 'changed'", "permission denied"
        )
        await expect_error(connection, "DELETE FROM audit_logs", "permission denied")

    run_rolled_back(body, "API_ROLE_DATABASE_URL")


def test_runtime_role_cannot_delete_identity_or_consent_rows() -> None:
    async def body(connection: AsyncConnection) -> None:
        for table in ("users", "consents", "caregiver_links", "patient_clinic_shares"):
            await expect_error(connection, f"DELETE FROM {table}", "permission denied")

    run_rolled_back(body, "API_ROLE_DATABASE_URL")


def test_auth_tables_are_append_only_or_read_only_for_the_runtime_role() -> None:
    """Migration 0007: rotated refresh tokens are never erased; consent texts are not editable."""

    async def body(connection: AsyncConnection) -> None:
        for sql in (
            "UPDATE refresh_token_uses SET used_at = NOW()",
            "DELETE FROM refresh_token_uses",
            "DELETE FROM device_sessions",
            "INSERT INTO consent_documents (consent_type, version, language, title, body, "
            "body_sha256) VALUES ('app_terms', 'v1', 'en-PK', 't', 'b', repeat('a', 64))",
            "UPDATE consent_documents SET body = 'changed'",
        ):
            await expect_error(connection, sql, "permission denied")

    run_rolled_back(body, "API_ROLE_DATABASE_URL")


def test_auth_check_constraints_reject_inconsistent_rows() -> None:
    async def body(connection: AsyncConnection) -> None:
        user = await new_user(connection)
        session = (
            "INSERT INTO device_sessions (user_id, refresh_token_hash, revoked_at, revoked_reason) "
            f"VALUES ('{user}', md5(random()::text), {{at}}, {{reason}})"
        )
        await expect_error(
            connection, session.format(at="NOW()", reason="NULL"), "ck_device_sessions_revocation"
        )
        await expect_error(
            connection,
            session.format(at="NULL", reason="'logout'"),
            "ck_device_sessions_revocation",
        )
        await expect_error(
            connection,
            f"UPDATE users SET mfa_enabled = true WHERE id = '{user}'",
            "ck_users_mfa_needs_secret",
        )
        await expect_error(
            connection,
            "INSERT INTO consent_documents (consent_type, version, language, title, body, "
            "body_sha256, status) VALUES ('app_terms', 'v1', 'en-PK', 't', 'b', repeat('a', 64), "
            "'published')",
            "check constraint",
        )

    run_rolled_back(body)
