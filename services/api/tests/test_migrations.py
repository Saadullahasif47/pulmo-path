"""Schema rules from migration 0001, checked on the real database (run with ``-m integration``).

Needs MIGRATION_DATABASE_URL (owner role) and API_ROLE_DATABASE_URL (lungguard_api). Locally the
tests skip without them; CI sets REQUIRE_INTEGRATION=1 so a missing URL fails instead. Every test
works inside a transaction that is rolled back, so nothing is left behind.
"""

import asyncio
import os
import uuid
from collections.abc import Awaitable, Callable

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

Body = Callable[[AsyncConnection], Awaitable[None]]


def _url(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        if os.environ.get("REQUIRE_INTEGRATION") == "1":
            pytest.fail(f"{name} must be set when REQUIRE_INTEGRATION=1")
        pytest.skip(f"{name} is not set")
    return value


def _run_rolled_back(url: str, body: Body) -> None:
    async def run() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                transaction = await connection.begin()
                try:
                    await body(connection)
                finally:
                    await transaction.rollback()
        finally:
            await engine.dispose()

    asyncio.run(run())


def _as_owner(body: Body) -> None:
    _run_rolled_back(_url("MIGRATION_DATABASE_URL"), body)


def _as_api_role(body: Body) -> None:
    _run_rolled_back(_url("API_ROLE_DATABASE_URL"), body)


async def _expect_error(connection: AsyncConnection, sql: str, fragment: str) -> None:
    """Run ``sql`` in a savepoint and assert that it fails with ``fragment`` in the message."""
    savepoint = await connection.begin_nested()
    with pytest.raises(DBAPIError) as caught:
        await connection.execute(text(sql))
    await savepoint.rollback()
    assert fragment in str(caught.value)


async def _new_user(connection: AsyncConnection) -> str:
    result = await connection.execute(
        text("INSERT INTO users (email) VALUES (:email) RETURNING id"),
        {"email": f"{uuid.uuid4()}@fixture.invalid"},
    )
    return str(result.scalar_one())


async def _new_consent(connection: AsyncConnection, user_id: str, consent_type: str) -> str:
    result = await connection.execute(
        text(
            "INSERT INTO consents (user_id, consent_type, document_version, granted) "
            "VALUES (:user_id, :consent_type, 'v1', true) RETURNING id"
        ),
        {"user_id": user_id, "consent_type": consent_type},
    )
    return str(result.scalar_one())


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

    _as_owner(body)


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

    _as_owner(body)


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

    _as_owner(body)


def test_a_share_can_only_use_the_patients_own_clinic_share_consent() -> None:
    async def body(connection: AsyncConnection) -> None:
        patient = await _new_user(connection)
        other = await _new_user(connection)
        clinic = (
            await connection.execute(
                text("INSERT INTO clinics (name) VALUES ('Fixture clinic') RETURNING id")
            )
        ).scalar_one()
        own_consent = await _new_consent(connection, patient, "clinic_share")
        research_consent = await _new_consent(connection, patient, "research")
        insert = (
            "INSERT INTO patient_clinic_shares (patient_id, clinic_id, permissions, consent_id) "
            "VALUES ('{patient}', '{clinic}', ARRAY['view_reports'], '{consent}')"
        )

        # Another person's consent cannot back this patient's share.
        await _expect_error(
            connection,
            insert.format(patient=other, clinic=clinic, consent=own_consent),
            "foreign key",
        )
        # A consent of the wrong type cannot back a share.
        await _expect_error(
            connection,
            insert.format(patient=patient, clinic=clinic, consent=research_consent),
            "foreign key",
        )
        # The patient's own clinic_share consent works.
        await connection.execute(
            text(insert.format(patient=patient, clinic=clinic, consent=own_consent))
        )

    _as_owner(body)


def test_check_constraints_reject_invalid_values() -> None:
    async def body(connection: AsyncConnection) -> None:
        patient = await _new_user(connection)
        consent = await _new_consent(connection, patient, "caregiver_share")
        link = (
            "INSERT INTO caregiver_links (patient_id, caregiver_id, permissions, consent_id) "
            "VALUES ('{patient}', '{caregiver}', {permissions}, '{consent}')"
        )

        await _expect_error(
            connection,
            "INSERT INTO users (email, preferred_language) VALUES ('x@fixture.invalid', 'fr-FR')",
            "check constraint",
        )
        await _expect_error(
            connection,
            "INSERT INTO users (city) VALUES ('Lahore')",
            "check constraint",
        )
        # A patient cannot be their own caregiver.
        await _expect_error(
            connection,
            link.format(
                patient=patient,
                caregiver=patient,
                permissions="ARRAY['view_alerts']",
                consent=consent,
            ),
            "check constraint",
        )
        caregiver = await _new_user(connection)
        for permissions in ("ARRAY['read_raw_logs']", "ARRAY[]::TEXT[]"):
            await _expect_error(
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
        await _expect_error(
            connection,
            "INSERT INTO caregiver_links "
            "(patient_id, caregiver_id, permissions, consent_id, status) VALUES "
            f"('{patient}', '{caregiver}', ARRAY['view_alerts'], '{consent}', 'revoked')",
            "check constraint",
        )

    _as_owner(body)


def test_audit_log_is_append_only_for_the_runtime_role() -> None:
    async def body(connection: AsyncConnection) -> None:
        await connection.execute(text("INSERT INTO audit_logs (action) VALUES ('fixture_event')"))
        await _expect_error(
            connection, "UPDATE audit_logs SET action = 'changed'", "permission denied"
        )
        await _expect_error(connection, "DELETE FROM audit_logs", "permission denied")

    _as_api_role(body)


def test_runtime_role_cannot_delete_identity_or_consent_rows() -> None:
    async def body(connection: AsyncConnection) -> None:
        for table in ("users", "consents", "caregiver_links", "patient_clinic_shares"):
            await _expect_error(connection, f"DELETE FROM {table}", "permission denied")

    _as_api_role(body)
