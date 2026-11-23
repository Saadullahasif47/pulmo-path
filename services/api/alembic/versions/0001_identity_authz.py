"""Identity, authorization, consent, retention and audit tables; the runtime role.

Master Plan Section 8 and docs/data-governance/schema_design.md (SD-2, F3 preparation, F6).
Rules applied here: UUID keys; timestamptz; CHECK constraints on enum-like columns;
consent-ownership composite foreign keys; no ON DELETE CASCADE; retention classes seeded as
PENDING (no automatic deletion until legal and ethics review sets them).

The runtime role lungguard_api is NOSUPERUSER NOBYPASSRLS, owns no tables and gets no DELETE
privilege: deletion runs only through the retention job, under its own role, later.

Revision ID: 0001
Revises:
Create Date: 2026-11-23
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RUNTIME_ROLE = "lungguard_api"

RETENTION_CLASSES = (
    "health_profile",
    "clinical_plan",
    "health_log",
    "location",
    "recommendation",
    "financial",
    "audit",
    "research",
)

UPGRADE_SQL = """
CREATE TABLE retention_policies (
    retention_class VARCHAR(20) PRIMARY KEY,
    keep_for_days INT CHECK (keep_for_days IS NULL OR keep_for_days > 0),
    action_after VARCHAR(20) NOT NULL CHECK (action_after IN ('delete', 'deidentify', 'review')),
    basis TEXT NOT NULL
);

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    phone_e164 VARCHAR(20) UNIQUE,
    email VARCHAR(255) UNIQUE,
    password_hash TEXT,
    mfa_enabled BOOLEAN NOT NULL DEFAULT false,
    preferred_language VARCHAR(10) NOT NULL DEFAULT 'ur-PK'
        CHECK (preferred_language IN ('ur-PK', 'ur-Latn-PK', 'en-PK')),
    city VARCHAR(80),
    birth_year SMALLINT,
    status VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'deletion_requested', 'deidentified')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (phone_e164 IS NOT NULL OR email IS NOT NULL OR status = 'deidentified')
);

CREATE TABLE device_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    device_label VARCHAR(100),
    platform VARCHAR(20) CHECK (platform IN ('android', 'ios', 'web')),
    refresh_token_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_seen_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ
);
CREATE INDEX ix_device_sessions_user ON device_sessions (user_id) WHERE revoked_at IS NULL;

CREATE TABLE role_grants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    role VARCHAR(30) NOT NULL
        CHECK (role IN ('platform_admin', 'clinical_reviewer', 'researcher')),
    scope VARCHAR(50) NOT NULL DEFAULT 'platform',
    status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked')),
    granted_by UUID REFERENCES users (id),
    granted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMPTZ,
    CHECK ((status = 'revoked') = (revoked_at IS NOT NULL))
);

CREATE TABLE clinics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(200) NOT NULL,
    city VARCHAR(80),
    plan VARCHAR(20) NOT NULL DEFAULT 'clinic',
    patient_limit INT NOT NULL DEFAULT 100 CHECK (patient_limit > 0)
);

CREATE TABLE clinic_memberships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    clinic_id UUID NOT NULL REFERENCES clinics (id),
    user_id UUID NOT NULL REFERENCES users (id),
    role VARCHAR(20) NOT NULL CHECK (role IN ('clinic_admin', 'clinician')),
    status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked')),
    granted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMPTZ,
    UNIQUE (clinic_id, user_id, role),
    CHECK ((status = 'revoked') = (revoked_at IS NOT NULL))
);

CREATE TABLE consents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    consent_type VARCHAR(30) NOT NULL CHECK (consent_type IN (
        'app_terms', 'research', 'xray_processing', 'session_location',
        'caregiver_share', 'clinic_share'
    )),
    document_version VARCHAR(20) NOT NULL,
    granted BOOLEAN NOT NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    withdrawn_at TIMESTAMPTZ,
    retention_class VARCHAR(20) NOT NULL DEFAULT 'audit'
        REFERENCES retention_policies (retention_class),
    -- Target of the consent-ownership foreign keys below.
    UNIQUE (id, user_id, consent_type)
);

-- A share can only point at a clinic_share consent owned by the same patient.
CREATE TABLE patient_clinic_shares (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES users (id),
    clinic_id UUID NOT NULL REFERENCES clinics (id),
    permissions TEXT[] NOT NULL CHECK (
        cardinality(permissions) > 0
        AND permissions <@ ARRAY['view_reports', 'set_action_plan', 'set_personal_best']::TEXT[]
    ),
    consent_id UUID NOT NULL,
    consent_type VARCHAR(30) NOT NULL DEFAULT 'clinic_share'
        CHECK (consent_type = 'clinic_share'),
    status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked')),
    shared_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMPTZ,
    CHECK ((status = 'revoked') = (revoked_at IS NOT NULL)),
    FOREIGN KEY (consent_id, patient_id, consent_type)
        REFERENCES consents (id, user_id, consent_type)
);
CREATE UNIQUE INDEX ux_patient_clinic_shares_active
    ON patient_clinic_shares (patient_id, clinic_id) WHERE status = 'active';

CREATE TABLE caregiver_links (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES users (id),
    caregiver_id UUID NOT NULL REFERENCES users (id),
    permissions TEXT[] NOT NULL CHECK (
        cardinality(permissions) > 0
        AND permissions <@ ARRAY['view_alerts', 'view_status']::TEXT[]
    ),
    consent_id UUID NOT NULL,
    consent_type VARCHAR(30) NOT NULL DEFAULT 'caregiver_share'
        CHECK (consent_type = 'caregiver_share'),
    status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMPTZ,
    CHECK (patient_id <> caregiver_id),
    CHECK ((status = 'revoked') = (revoked_at IS NOT NULL)),
    FOREIGN KEY (consent_id, patient_id, consent_type)
        REFERENCES consents (id, user_id, consent_type)
);
CREATE UNIQUE INDEX ux_caregiver_links_active
    ON caregiver_links (patient_id, caregiver_id) WHERE status = 'active';

CREATE TABLE data_subject_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    request_type VARCHAR(20) NOT NULL
        CHECK (request_type IN ('export', 'delete', 'correct', 'withdraw_research')),
    status VARCHAR(20) NOT NULL DEFAULT 'received'
        CHECK (status IN ('received', 'in_progress', 'completed', 'rejected')),
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    notes TEXT
);

-- Append-only: the runtime role may INSERT only (granted below).
CREATE TABLE audit_logs (
    id BIGSERIAL PRIMARY KEY,
    actor_id UUID,
    grant_id UUID,
    action VARCHAR(80) NOT NULL,
    target_type VARCHAR(50),
    target_id UUID,
    reason TEXT,
    ip INET,
    retention_class VARCHAR(20) NOT NULL DEFAULT 'audit'
        REFERENCES retention_policies (retention_class),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_audit_logs_created_at ON audit_logs USING BRIN (created_at);
"""

GRANTS_SQL = f"""
GRANT USAGE ON SCHEMA public TO {RUNTIME_ROLE};
GRANT SELECT ON retention_policies TO {RUNTIME_ROLE};
GRANT SELECT, INSERT, UPDATE ON
    users, device_sessions, role_grants, clinics, clinic_memberships, consents,
    patient_clinic_shares, caregiver_links, data_subject_requests
    TO {RUNTIME_ROLE};
GRANT INSERT ON audit_logs TO {RUNTIME_ROLE};
GRANT USAGE ON SEQUENCE audit_logs_id_seq TO {RUNTIME_ROLE};
"""

DOWNGRADE_SQL = """
DROP TABLE audit_logs;
DROP TABLE data_subject_requests;
DROP TABLE caregiver_links;
DROP TABLE patient_clinic_shares;
DROP TABLE consents;
DROP TABLE clinic_memberships;
DROP TABLE clinics;
DROP TABLE role_grants;
DROP TABLE device_sessions;
DROP TABLE users;
DROP TABLE retention_policies;
"""


def _execute_each(script: str) -> None:
    """Run a script one statement at a time (asyncpg accepts one statement per call).

    Statements in this file end with a semicolon at the end of a line, and no statement
    contains one inside it, so splitting on that is exact.
    """
    for statement in script.split(";\n"):
        if statement.strip():
            op.execute(statement)


# Semgrep: the f-strings below interpolate module constants only (role, table and function
# names). DDL cannot take bind parameters, and migrations take no runtime input.
def upgrade() -> None:
    # The role is cluster-wide, so it is created only if missing and never dropped here.
    # Its password is set by deployment, outside migrations (no secrets in the repository).
    # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{RUNTIME_ROLE}') THEN
                CREATE ROLE {RUNTIME_ROLE} LOGIN NOSUPERUSER NOBYPASSRLS
                    NOCREATEDB NOCREATEROLE NOREPLICATION;
            END IF;
        END $$;
        """
    )
    _execute_each(UPGRADE_SQL)
    # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
    op.execute(
        "INSERT INTO retention_policies (retention_class, keep_for_days, action_after, basis) "
        "VALUES "
        + ", ".join(
            f"('{name}', NULL, 'review', 'PENDING: set by legal and ethics review before G5')"
            for name in RETENTION_CLASSES
        )
    )
    _execute_each(GRANTS_SQL)


def downgrade() -> None:
    _execute_each(DOWNGRADE_SQL)
    # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {RUNTIME_ROLE}")
