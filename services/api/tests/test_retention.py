"""Retention job skeleton (Section 11 item 16): every class is held while its policy is pending,
and a policy with real values is refused until deletion is implemented."""

import asyncio

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.retention import Policy, build_plan, decide
from app.workers.retention import run
from tests.db import database_url, run_rolled_back


def test_pending_policies_are_held_and_real_ones_are_not_silently_applied() -> None:
    assert decide(Policy("health_log", None, "review", "PENDING")) == "hold_pending_review"
    assert decide(Policy("health_log", 365, "review", "set")) == "hold_pending_review"
    assert decide(Policy("health_log", 365, "delete", "set")) == "action_not_implemented"


@pytest.mark.integration
def test_the_plan_covers_every_table_and_holds_every_seeded_class() -> None:
    async def body(connection: AsyncConnection) -> None:
        plan = await build_plan(connection)
        by_class = {item.policy.retention_class: item for item in plan}

        assert {item.decision for item in plan} == {"hold_pending_review"}
        # A new table with a retention class must be added here on purpose (review its class).
        assert {name: item.tables for name, item in by_class.items() if item.tables} == {
            "audit": ("audit_logs", "consents", "refresh_token_uses"),
            "clinical_plan": ("action_plans",),
            "health_log": ("alerts", "exacerbation_events", "peak_flow_logs", "symptom_logs"),
            "health_profile": (
                "lung_profiles",
                "respiratory_profiles",
                "vulnerability_assessments",
            ),
            "location": ("outdoor_plans", "outdoor_sessions"),
            "recommendation": ("recommendations",),
            "research": ("research_xray_uploads",),
        }

    run_rolled_back(body)


@pytest.mark.integration
def test_a_policy_with_real_values_is_reported_not_applied() -> None:
    async def body(connection: AsyncConnection) -> None:
        await connection.execute(
            text(
                "UPDATE retention_policies SET keep_for_days = 30, action_after = 'delete' "
                "WHERE retention_class = 'location'"
            )
        )
        plan = {item.policy.retention_class: item for item in await build_plan(connection)}

        assert plan["location"].decision == "action_not_implemented"
        assert plan["health_log"].decision == "hold_pending_review"

    run_rolled_back(body)


@pytest.mark.integration
def test_the_worker_exits_cleanly_while_everything_is_held(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert asyncio.run(run(database_url("MIGRATION_DATABASE_URL"))) == 0
    assert '"decision": "hold_pending_review"' in capsys.readouterr().out
