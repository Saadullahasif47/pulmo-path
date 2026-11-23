"""Safety cases the database already enforces (Master Plan Section 12), run with ``-m integration``.

S24: an offline re-send of the same symptom or peak-flow entry cannot be stored twice.
S32: a physically impossible peak-flow value cannot be stored at all.
"""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from tests.db import expect_error, new_user, run_rolled_back

pytestmark = pytest.mark.integration


@pytest.mark.safety_case("S24")
def test_an_offline_resend_of_the_same_entry_is_not_stored_twice() -> None:
    async def body(connection: AsyncConnection) -> None:
        user = await new_user(connection)
        event = "11111111-1111-4111-8111-111111111111"
        symptom = (
            "INSERT INTO symptom_logs (user_id, client_event_id, logged_at, reliever_doses) "
            f"VALUES ('{user}', '{event}', NOW(), 2)"
        )
        peak_flow = (
            "INSERT INTO peak_flow_logs (user_id, client_event_id, measured_at, pef_l_min) "
            f"VALUES ('{user}', '{event}', NOW(), 400)"
        )

        await connection.execute(text(symptom))
        await expect_error(connection, symptom, "duplicate key")
        await connection.execute(text(peak_flow))
        await expect_error(connection, peak_flow, "duplicate key")

        doses = await connection.execute(
            text("SELECT sum(reliever_doses) FROM symptom_logs WHERE user_id = :u"), {"u": user}
        )
        assert doses.scalar_one() == 2  # reliever doses are not double-counted

    run_rolled_back(body)


@pytest.mark.safety_case("S32")
def test_physically_impossible_peak_flow_values_cannot_be_stored() -> None:
    async def body(connection: AsyncConnection) -> None:
        user = await new_user(connection)
        insert = (
            "INSERT INTO peak_flow_logs (user_id, client_event_id, measured_at, pef_l_min, "
            "pct_personal_best) VALUES ('{user}', gen_random_uuid(), NOW(), {pef}, {pct})"
        )

        for pef, pct in ((5000, 50), (10, 50), (400, 250)):
            await expect_error(
                connection,
                insert.format(user=user, pef=pef, pct=pct),
                "check constraint",
            )

    run_rolled_back(body)
