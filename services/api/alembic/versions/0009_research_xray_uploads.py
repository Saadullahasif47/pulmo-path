"""Which person uploaded which Lung Check image (sandbox only; decision log 2026-11-29).

The image itself stays in the encrypted research store under its random ID (ADR-002, Law 5); this
table only links the ID to its owner so the app can list "My X-rays" and, once the research model
is released, show each result. Owner-only RLS (no clinician read: research data), no DELETE for
the runtime role, sandbox rows only, research retention class.

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-29
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RUNTIME_ROLE = "lungguard_api"

UPGRADE = (
    """
    CREATE TABLE research_xray_uploads (
        upload_id UUID PRIMARY KEY,
        user_id UUID NOT NULL REFERENCES users (id),
        sha256 CHAR(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
        width INTEGER NOT NULL CHECK (width > 0),
        height INTEGER NOT NULL CHECK (height > 0),
        received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        sandbox BOOLEAN NOT NULL DEFAULT true CHECK (sandbox),
        retention_class VARCHAR(20) NOT NULL DEFAULT 'research'
            REFERENCES retention_policies (retention_class)
    )
    """,
    "CREATE INDEX ix_research_xray_uploads_user ON research_xray_uploads (user_id, received_at)",
    "ALTER TABLE research_xray_uploads ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE research_xray_uploads FORCE ROW LEVEL SECURITY",
    "CREATE POLICY research_xray_uploads_owner ON research_xray_uploads "
    "USING (user_id = app_current_user_id()) WITH CHECK (user_id = app_current_user_id())",
    f"GRANT SELECT, INSERT ON research_xray_uploads TO {RUNTIME_ROLE}",
)

DOWNGRADE = ("DROP TABLE research_xray_uploads",)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
