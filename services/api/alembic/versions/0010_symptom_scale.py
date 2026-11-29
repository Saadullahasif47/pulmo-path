"""The daily health check's answer ranges (decision log, 2026-11-30).

``symptom_logs`` (0002) has wheeze, cough, breathlessness and chest tightness as small integers
without a range. The app asks each as none, mild, moderate or severe (0-3), and reliever use as a
count of times; these checks keep stored values inside those ranges.

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = (
    """
    ALTER TABLE symptom_logs
        ADD CONSTRAINT ck_symptom_logs_wheeze_scale CHECK (wheeze BETWEEN 0 AND 3),
        ADD CONSTRAINT ck_symptom_logs_cough_scale CHECK (cough BETWEEN 0 AND 3),
        ADD CONSTRAINT ck_symptom_logs_breathlessness_scale
            CHECK (breathlessness BETWEEN 0 AND 3),
        ADD CONSTRAINT ck_symptom_logs_chest_tightness_scale
            CHECK (chest_tightness BETWEEN 0 AND 3),
        ADD CONSTRAINT ck_symptom_logs_reliever_count CHECK (reliever_doses <= 50)
    """,
)

DOWNGRADE = (
    "ALTER TABLE symptom_logs DROP CONSTRAINT ck_symptom_logs_reliever_count",
    "ALTER TABLE symptom_logs DROP CONSTRAINT ck_symptom_logs_wheeze_scale",
    "ALTER TABLE symptom_logs DROP CONSTRAINT ck_symptom_logs_cough_scale",
    "ALTER TABLE symptom_logs DROP CONSTRAINT ck_symptom_logs_breathlessness_scale",
    "ALTER TABLE symptom_logs DROP CONSTRAINT ck_symptom_logs_chest_tightness_scale",
)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
