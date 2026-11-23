"""Research database rules, checked on the real database (run with ``-m integration``).

Needs RESEARCH_MIGRATION_DATABASE_URL (research owner role). Locally the tests skip without it;
CI sets REQUIRE_INTEGRATION=1 so a missing URL fails instead. Every test runs in a transaction
that is rolled back. Helpers are local on purpose: the TB service shares no code with the main
API (ADR-002).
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

SHA = "a" * 64


def _run_rolled_back(body: Callable[[AsyncConnection], Awaitable[None]]) -> None:
    url = os.environ.get("RESEARCH_MIGRATION_DATABASE_URL")
    if not url:
        if os.environ.get("REQUIRE_INTEGRATION") == "1":
            pytest.fail("RESEARCH_MIGRATION_DATABASE_URL must be set when REQUIRE_INTEGRATION=1")
        pytest.skip("RESEARCH_MIGRATION_DATABASE_URL is not set")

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


async def _expect_error(connection: AsyncConnection, sql: str, fragment: str) -> None:
    savepoint = await connection.begin_nested()
    with pytest.raises(DBAPIError) as caught:
        await connection.execute(text(sql))
    await savepoint.rollback()
    assert fragment in str(caught.value)


async def _model(connection: AsyncConnection, status: str = "research") -> str:
    model_id = f"tb-test-{uuid.uuid4().hex[:8]}"
    # Each bound parameter is used once, so asyncpg infers a single type for it.
    retired_at = "NOW()" if status == "retired" else "NULL"
    await connection.execute(
        text(
            "INSERT INTO research.model_versions (id, model_name, engine, artifact_sha256, "
            "git_commit, dataset_hash, manifest, metrics, clinical_status, retired_at) "
            "VALUES (:id, 'fixture', 'tb', :sha, 'abc1234', 'h', '{}', '{}', :status, "
            f"{retired_at})"
        ),
        {"id": model_id, "sha": SHA, "status": status},
    )
    return model_id


async def _image(connection: AsyncConnection, *, phi_scan_passed: bool) -> str:
    subject = (
        await connection.execute(
            text("INSERT INTO tb.subjects (study_id) VALUES ('fixture') RETURNING id")
        )
    ).scalar_one()
    image = (
        await connection.execute(
            text(
                "INSERT INTO tb.images (subject_id, object_key, input_type, dicom_tags_stripped, "
                "phi_scan_passed) VALUES (:s, 'r2://fixture', 'png', true, :p) RETURNING id"
            ),
            {"s": subject, "p": phi_scan_passed},
        )
    ).scalar_one()
    return str(image)


def _result_sql(image: str, model: str) -> str:
    return (
        "INSERT INTO tb.results (image_id, quality_pass, model_score, calibrated_score, "
        f"model_version, decision_state) VALUES ('{image}', true, 0.7, 0.6, '{model}', "
        "'screen_pos_research')"
    )


def test_research_runtime_role_is_restricted_and_the_api_role_does_not_exist_here() -> None:
    async def body(connection: AsyncConnection) -> None:
        role = (
            await connection.execute(
                text(
                    "SELECT rolsuper, rolbypassrls, rolcanlogin FROM pg_roles "
                    "WHERE rolname = 'lungguard_tb'"
                )
            )
        ).one()
        assert tuple(role) == (False, False, True)
        owned = await connection.execute(
            text("SELECT count(*) FROM pg_tables WHERE tableowner = 'lungguard_tb'")
        )
        assert owned.scalar_one() == 0
        # Physically separate store (SD-1): the main API's role is unknown on this server.
        api_role = await connection.execute(
            text("SELECT count(*) FROM pg_roles WHERE rolname = 'lungguard_api'")
        )
        assert api_role.scalar_one() == 0

    _run_rolled_back(body)


def test_no_foreign_key_cascades_on_delete() -> None:
    async def body(connection: AsyncConnection) -> None:
        cascades = await connection.execute(
            text("SELECT conname FROM pg_constraint WHERE contype = 'f' AND confdeltype = 'c'")
        )
        assert cascades.all() == []

    _run_rolled_back(body)


@pytest.mark.safety_case("S39")
def test_results_only_for_deidentified_images() -> None:
    async def body(connection: AsyncConnection) -> None:
        model = await _model(connection)
        quarantined = await _image(connection, phi_scan_passed=False)

        await _expect_error(connection, _result_sql(quarantined, model), "image_quarantined")

        await connection.execute(
            text("UPDATE tb.images SET phi_scan_passed = true WHERE id = :i"), {"i": quarantined}
        )
        await connection.execute(text(_result_sql(quarantined, model)))

    _run_rolled_back(body)


@pytest.mark.safety_case("S37")
def test_a_retired_model_gives_no_result_and_holds_no_alias() -> None:
    async def body(connection: AsyncConnection) -> None:
        retired = await _model(connection, status="retired")
        current = await _model(connection)
        image = await _image(connection, phi_scan_passed=True)

        await _expect_error(connection, _result_sql(image, retired), "model_version_retired")
        await _expect_error(
            connection,
            "INSERT INTO research.model_aliases (alias, engine, model_version_id) "
            f"VALUES ('research-current', 'tb', '{retired}')",
            "model_version_retired",
        )
        await connection.execute(
            text(
                "INSERT INTO research.model_aliases (alias, engine, model_version_id) "
                "VALUES ('research-current', 'tb', :m)"
            ),
            {"m": current},
        )
        await _expect_error(
            connection,
            "UPDATE research.model_versions SET clinical_status = 'retired', retired_at = NOW() "
            f"WHERE id = '{current}'",
            "model_version_still_aliased",
        )

    _run_rolled_back(body)


@pytest.mark.safety_case("S38")
def test_quality_rejections_carry_a_reason_and_no_score() -> None:
    async def body(connection: AsyncConnection) -> None:
        model = await _model(connection)
        image = await _image(connection, phi_scan_passed=True)

        await _expect_error(
            connection,
            "INSERT INTO tb.results (image_id, quality_pass, rejection_reason, model_score, "
            f"model_version, decision_state) VALUES ('{image}', false, 'glare', 0.4, '{model}', "
            "'rejected_quality')",
            "check constraint",
        )
        await connection.execute(
            text(
                "INSERT INTO tb.results (image_id, quality_pass, rejection_reason, model_version, "
                "decision_state) VALUES (:i, false, 'glare', :m, 'rejected_quality')"
            ),
            {"i": image, "m": model},
        )

    _run_rolled_back(body)


def test_no_lung_cancer_score_when_the_model_does_not_apply() -> None:
    async def body(connection: AsyncConnection) -> None:
        await _expect_error(
            connection,
            "INSERT INTO research.risk_estimates (subject_ref, model_id, model_version, "
            "applicability, raw_score, display_band, inputs_hash) VALUES (gen_random_uuid(), "
            "'plcom2012_norace', 'v1', 'not_applicable_never_smoker', 0.02, 'higher', 'h')",
            "check constraint",
        )

    _run_rolled_back(body)


def test_research_runtime_role_cannot_delete_or_rewrite_results() -> None:
    async def body(connection: AsyncConnection) -> None:
        await connection.execute(text("SET LOCAL ROLE lungguard_tb"))
        for table in ("tb.results", "tb.images", "research.model_versions"):
            await _expect_error(connection, f"DELETE FROM {table}", "permission denied")
        await _expect_error(
            connection, "UPDATE tb.results SET model_score = 0.1", "permission denied"
        )

    _run_rolled_back(body)
