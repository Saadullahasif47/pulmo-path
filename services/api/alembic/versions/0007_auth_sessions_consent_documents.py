"""Authentication, sessions, MFA and versioned consent documents (Stage 1, ADR-003).

- users: verification times and the encrypted TOTP secret with its key ID and last used step.
- device_sessions: absolute expiry, MFA proof, revocation reason, unique refresh-token hash.
- refresh_token_uses: every rotated-out refresh-token hash, so reuse can be detected.
- consent_documents: versioned consent texts per type and language; only published versions can
  be consented to.

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-24
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = (
    """
    ALTER TABLE users
        ADD COLUMN phone_verified_at TIMESTAMPTZ,
        ADD COLUMN email_verified_at TIMESTAMPTZ,
        ADD COLUMN totp_secret_encrypted BYTEA,
        ADD COLUMN totp_key_id VARCHAR(40),
        ADD COLUMN totp_last_step BIGINT,
        ADD CONSTRAINT ck_users_totp_key
            CHECK ((totp_secret_encrypted IS NULL) = (totp_key_id IS NULL)),
        ADD CONSTRAINT ck_users_mfa_needs_secret
            CHECK (NOT mfa_enabled OR totp_secret_encrypted IS NOT NULL)
    """,
    """
    ALTER TABLE device_sessions
        ADD COLUMN expires_at TIMESTAMPTZ NOT NULL DEFAULT NOW() + INTERVAL '30 days',
        ADD COLUMN mfa_verified_at TIMESTAMPTZ,
        ADD COLUMN revoked_reason VARCHAR(30) CHECK (revoked_reason IN (
            'logout', 'user_revoked', 'refresh_reuse', 'deletion_requested', 'expired', 'admin'
        )),
        ADD CONSTRAINT ck_device_sessions_revocation
            CHECK ((revoked_at IS NULL) = (revoked_reason IS NULL)),
        ADD CONSTRAINT ck_device_sessions_expiry CHECK (expires_at > created_at),
        ADD CONSTRAINT uq_device_sessions_refresh_token_hash UNIQUE (refresh_token_hash)
    """,
    """
    CREATE TABLE refresh_token_uses (
        token_hash TEXT PRIMARY KEY,
        session_id UUID NOT NULL REFERENCES device_sessions (id),
        used_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        retention_class VARCHAR(20) NOT NULL DEFAULT 'audit'
            REFERENCES retention_policies (retention_class)
    )
    """,
    "CREATE INDEX ix_refresh_token_uses_session ON refresh_token_uses (session_id)",
    """
    CREATE TABLE consent_documents (
        consent_type VARCHAR(30) NOT NULL CHECK (consent_type IN (
            'app_terms', 'research', 'xray_processing', 'session_location',
            'caregiver_share', 'clinic_share'
        )),
        version VARCHAR(20) NOT NULL,
        language VARCHAR(10) NOT NULL CHECK (language IN ('ur-PK', 'ur-Latn-PK', 'en-PK')),
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        body_sha256 CHAR(64) NOT NULL CHECK (body_sha256 ~ '^[0-9a-f]{64}$'),
        status VARCHAR(20) NOT NULL DEFAULT 'draft'
            CHECK (status IN ('draft', 'published', 'retired')),
        published_at TIMESTAMPTZ,
        PRIMARY KEY (consent_type, version, language),
        CHECK ((status = 'draft') = (published_at IS NULL))
    )
    """,
    "GRANT SELECT, INSERT ON refresh_token_uses TO lungguard_api",
    "GRANT SELECT ON consent_documents TO lungguard_api",
)

DOWNGRADE = (
    "DROP TABLE consent_documents",
    "DROP TABLE refresh_token_uses",
    """
    ALTER TABLE device_sessions
        DROP CONSTRAINT uq_device_sessions_refresh_token_hash,
        DROP CONSTRAINT ck_device_sessions_expiry,
        DROP CONSTRAINT ck_device_sessions_revocation,
        DROP COLUMN revoked_reason,
        DROP COLUMN mfa_verified_at,
        DROP COLUMN expires_at
    """,
    """
    ALTER TABLE users
        DROP CONSTRAINT ck_users_mfa_needs_secret,
        DROP CONSTRAINT ck_users_totp_key,
        DROP COLUMN totp_last_step,
        DROP COLUMN totp_key_id,
        DROP COLUMN totp_secret_encrypted,
        DROP COLUMN email_verified_at,
        DROP COLUMN phone_verified_at
    """,
)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
