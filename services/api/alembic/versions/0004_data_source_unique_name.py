"""One data_sources row per provider name.

Lets the air repository record a source with INSERT ... ON CONFLICT DO NOTHING, which needs no
UPDATE privilege (the runtime role may update only suspect_since).

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-23
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE data_sources ADD CONSTRAINT uq_data_sources_name UNIQUE (name)")


def downgrade() -> None:
    op.execute("ALTER TABLE data_sources DROP CONSTRAINT uq_data_sources_name")
