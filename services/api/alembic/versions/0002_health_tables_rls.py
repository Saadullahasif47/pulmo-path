"""Health tables with forced row-level security (deny by default).

Master Plan Section 8 and docs/data-governance/schema_design.md: SD-2 (TB history only in
lung_profiles, the tier only in vulnerability_assessments), F1 (no X-ray-derived input outside
sandbox), and the RLS policy table in section 4. Caregivers get no policy on these tables.

Every policy reads the session's user through app_current_user_id(), which raises when
app.user_id is not set, so a request without an authenticated user sees nothing.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-23
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RUNTIME_ROLE = "lungguard_api"

HEALTH_TABLES = (
    "respiratory_profiles",
    "action_plans",
    "symptom_logs",
    "peak_flow_logs",
    "exacerbation_events",
    "lung_profiles",
    "vulnerability_assessments",
)

TABLES_SQL = """
CREATE TABLE respiratory_profiles (
    user_id UUID PRIMARY KEY REFERENCES users (id),
    asthma_status VARCHAR(30),
    copd_status VARCHAR(30),
    smoking_status VARCHAR(20) CHECK (smoking_status IN ('never', 'former', 'current', 'unknown')),
    comorbidities TEXT[] NOT NULL DEFAULT '{}',
    known_triggers TEXT[] NOT NULL DEFAULT '{}',
    personal_best_pef SMALLINT CHECK (personal_best_pef BETWEEN 50 AND 900),
    clinician_confirmed_by UUID REFERENCES users (id),
    clinician_confirmed_at TIMESTAMPTZ,
    retention_class VARCHAR(20) NOT NULL DEFAULT 'health_profile'
        REFERENCES retention_policies (retention_class),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE action_plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    regimen_type VARCHAR(30)
        CHECK (regimen_type IN ('ics_formoterol_air', 'mart', 'ics_saba', 'saba_only', 'other')),
    green_text TEXT NOT NULL,
    yellow_text TEXT NOT NULL,
    red_text TEXT NOT NULL,
    yellow_pef_pct SMALLINT CHECK (yellow_pef_pct BETWEEN 1 AND 100),
    red_pef_pct SMALLINT CHECK (red_pef_pct BETWEEN 1 AND 100),
    reliever_review_rule JSONB,
    set_by_clinician UUID REFERENCES users (id),
    version INT NOT NULL DEFAULT 1 CHECK (version > 0),
    active BOOLEAN NOT NULL DEFAULT true,
    reviewed_at TIMESTAMPTZ,
    review_due_at TIMESTAMPTZ,
    retention_class VARCHAR(20) NOT NULL DEFAULT 'clinical_plan'
        REFERENCES retention_policies (retention_class),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX ux_action_plans_one_active ON action_plans (user_id) WHERE active;

CREATE TABLE symptom_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    client_event_id UUID NOT NULL,
    logged_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    wheeze SMALLINT,
    cough SMALLINT,
    breathlessness SMALLINT,
    chest_tightness SMALLINT,
    night_waking BOOLEAN,
    activity_limited BOOLEAN,
    reliever_doses SMALLINT NOT NULL DEFAULT 0 CHECK (reliever_doses >= 0),
    emergency_flag BOOLEAN NOT NULL DEFAULT false,
    source VARCHAR(20) NOT NULL DEFAULT 'daily' CHECK (source IN ('daily', 'session', 'manual')),
    retention_class VARCHAR(20) NOT NULL DEFAULT 'health_log'
        REFERENCES retention_policies (retention_class),
    UNIQUE (user_id, client_event_id)
);
CREATE INDEX ix_symptom_logs_user_time ON symptom_logs (user_id, logged_at DESC);

CREATE TABLE peak_flow_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    client_event_id UUID NOT NULL,
    measured_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    pef_l_min SMALLINT NOT NULL CHECK (pef_l_min BETWEEN 50 AND 900),
    pct_personal_best SMALLINT CHECK (pct_personal_best BETWEEN 0 AND 200),
    user_confirmed BOOLEAN NOT NULL DEFAULT true,
    retention_class VARCHAR(20) NOT NULL DEFAULT 'health_log'
        REFERENCES retention_policies (retention_class),
    UNIQUE (user_id, client_event_id)
);
CREATE INDEX ix_peak_flow_logs_user_time ON peak_flow_logs (user_id, measured_at DESC);

CREATE TABLE exacerbation_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    event_date DATE NOT NULL,
    event_type VARCHAR(30) NOT NULL
        CHECK (event_type IN ('oral_steroid', 'er_visit', 'admission')),
    confirmed_by UUID REFERENCES users (id),
    retention_class VARCHAR(20) NOT NULL DEFAULT 'health_log'
        REFERENCES retention_policies (retention_class)
);

CREATE TABLE lung_profiles (
    user_id UUID PRIMARY KEY REFERENCES users (id),
    tb_history VARCHAR(20) NOT NULL DEFAULT 'unknown' CHECK (
        tb_history IN ('never', 'on_treatment', 'treated_lt_2y', 'treated_ge_2y', 'unknown')
    ),
    tb_history_source VARCHAR(20) NOT NULL DEFAULT 'self_report'
        CHECK (tb_history_source IN ('self_report', 'clinician_confirmed')),
    xray_taken_on DATE,
    zones_involved SMALLINT CHECK (zones_involved BETWEEN 0 AND 6),
    zones_source VARCHAR(20) NOT NULL DEFAULT 'none'
        CHECK (zones_source IN ('none', 'research_model', 'radiologist')),
    research_result_ref UUID,
    sandbox BOOLEAN NOT NULL DEFAULT true,
    retention_class VARCHAR(20) NOT NULL DEFAULT 'health_profile'
        REFERENCES retention_policies (retention_class),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (zones_source <> 'none' OR zones_involved IS NULL),
    CHECK (zones_source <> 'research_model' OR sandbox),
    CHECK (research_result_ref IS NULL OR sandbox)
);

CREATE TABLE vulnerability_assessments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    tier SMALLINT NOT NULL CHECK (tier BETWEEN 0 AND 3),
    reasons TEXT[] NOT NULL,
    reliability VARCHAR(20) NOT NULL
        CHECK (reliability IN ('high', 'moderate', 'limited', 'abstain')),
    rule_table_version VARCHAR(20) NOT NULL,
    inputs_minimal JSONB NOT NULL,
    used_xray_input BOOLEAN NOT NULL DEFAULT false,
    sandbox BOOLEAN NOT NULL DEFAULT true,
    retention_class VARCHAR(20) NOT NULL DEFAULT 'health_profile'
        REFERENCES retention_policies (retention_class),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (NOT used_xray_input OR sandbox)
);
CREATE INDEX ix_vulnerability_assessments_user_time
    ON vulnerability_assessments (user_id, created_at DESC);
"""

# The session user; raises when app.user_id is unset, so nothing is visible without one.
CURRENT_USER_FUNCTION = """
CREATE FUNCTION app_current_user_id() RETURNS UUID
    LANGUAGE sql STABLE
    SET search_path = public
    AS $$ SELECT current_setting('app.user_id')::uuid $$
"""

# One definition of "this clinician may act for this patient": an active, unrevoked share with
# the permission, joined to an active clinician membership of the same clinic.
CLINICIAN_FUNCTION = """
CREATE FUNCTION app_clinician_has_share_permission(p_patient UUID, p_permission TEXT)
    RETURNS BOOLEAN
    LANGUAGE sql STABLE
    SET search_path = public
    AS $$
        SELECT EXISTS (
            SELECT 1
            FROM patient_clinic_shares s
            JOIN clinic_memberships m ON m.clinic_id = s.clinic_id
            WHERE s.patient_id = p_patient
              AND s.status = 'active' AND s.revoked_at IS NULL
              AND p_permission = ANY (s.permissions)
              AND m.user_id = app_current_user_id()
              AND m.role = 'clinician' AND m.status = 'active' AND m.revoked_at IS NULL
        )
    $$
"""


def _execute_each(script: str) -> None:
    """Run a script one statement at a time (asyncpg accepts one statement per call).

    Statements in TABLES_SQL end with a semicolon at the end of a line, and no statement
    contains one inside it, so splitting on that is exact.
    """
    for statement in script.split(";\n"):
        if statement.strip():
            op.execute(statement)


def _policy_statements(table: str) -> list[str]:
    statements = [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
        f"CREATE POLICY {table}_owner ON {table} "
        "USING (user_id = app_current_user_id()) "
        "WITH CHECK (user_id = app_current_user_id())",
        f"CREATE POLICY {table}_clinician_read ON {table} FOR SELECT "
        "USING (app_clinician_has_share_permission(user_id, 'view_reports'))",
    ]
    if table == "action_plans":
        statements += [
            "CREATE POLICY action_plans_clinician_insert ON action_plans FOR INSERT "
            "WITH CHECK (app_clinician_has_share_permission(user_id, 'set_action_plan'))",
            "CREATE POLICY action_plans_clinician_update ON action_plans FOR UPDATE "
            "USING (app_clinician_has_share_permission(user_id, 'set_action_plan')) "
            "WITH CHECK (app_clinician_has_share_permission(user_id, 'set_action_plan'))",
        ]
    if table == "respiratory_profiles":
        # RLS is row-level: the service layer must limit this update to personal_best_pef.
        statements.append(
            "CREATE POLICY respiratory_profiles_clinician_personal_best "
            "ON respiratory_profiles FOR UPDATE "
            "USING (app_clinician_has_share_permission(user_id, 'set_personal_best')) "
            "WITH CHECK (app_clinician_has_share_permission(user_id, 'set_personal_best'))"
        )
    return statements


# Semgrep: the f-strings below interpolate module constants only (role, table and function
# names). DDL cannot take bind parameters, and migrations take no runtime input.
def upgrade() -> None:
    _execute_each(TABLES_SQL)
    op.execute(CURRENT_USER_FUNCTION)
    op.execute(CLINICIAN_FUNCTION)
    for function in (
        "app_current_user_id()",
        "app_clinician_has_share_permission(UUID, TEXT)",
    ):
        # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
        op.execute(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC")
        # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
        op.execute(f"GRANT EXECUTE ON FUNCTION {function} TO {RUNTIME_ROLE}")
    for table in HEALTH_TABLES:
        for statement in _policy_statements(table):
            op.execute(statement)
        # No DELETE: health records leave only through the retention job.
        # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
        op.execute(f"GRANT SELECT, INSERT, UPDATE ON {table} TO {RUNTIME_ROLE}")


def downgrade() -> None:
    for table in reversed(HEALTH_TABLES):
        # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
        op.execute(f"DROP TABLE {table}")
    op.execute("DROP FUNCTION app_clinician_has_share_permission(UUID, TEXT)")
    op.execute("DROP FUNCTION app_current_user_id()")
