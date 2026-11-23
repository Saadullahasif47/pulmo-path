"""Air-quality, planning, recommendation and alert tables; revocation functions.

Master Plan Section 7 (revocation semantics), Section 8, and docs/data-governance/schema_design.md
F2, F3 and F4:

- F2: alerts get a patient SELECT policy and a patient UPDATE policy that may only set
  delivery_status to 'cancelled'. Without both, the revocation function's UPDATE matches zero
  rows under forced RLS and queued caregiver alerts would still be delivered (S40).
- F3: revoke_caregiver_link() and revoke_clinic_share() refuse unless p_actor is the session user.
- F4: revoke_clinic_share() is written out (S36; report refusal is enforced by the reports domain).

data_sources gains suspect_since (S27: a source that changes units is marked suspect).
Air-quality tables hold no personal data and have no RLS.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-23
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RUNTIME_ROLE = "lungguard_api"

PERSONAL_TABLES = ("outdoor_plans", "outdoor_sessions", "recommendations")
AIR_TABLES = ("data_sources", "aq_stations", "aq_observations", "aq_forecasts")

TABLES_SQL = """
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE data_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL,
    owner VARCHAR(200),
    source_url TEXT NOT NULL,
    licence_id VARCHAR(100) NOT NULL,
    licence_url TEXT,
    licence_snapshot_key TEXT,
    commercial_use_allowed BOOLEAN NOT NULL,
    attribution_text TEXT,
    version VARCHAR(50),
    accessed_at TIMESTAMPTZ NOT NULL,
    suspect_since TIMESTAMPTZ
);

CREATE TABLE aq_stations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    data_source_id UUID NOT NULL REFERENCES data_sources (id),
    source_station_id VARCHAR(100) NOT NULL,
    name VARCHAR(200),
    location GEOGRAPHY(POINT, 4326) NOT NULL,
    UNIQUE (data_source_id, source_station_id)
);
CREATE INDEX ix_aq_stations_location ON aq_stations USING GIST (location);

CREATE TABLE aq_observations (
    station_id UUID NOT NULL REFERENCES aq_stations (id),
    observed_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    pm25 REAL CHECK (pm25 >= 0),
    pm10 REAL CHECK (pm10 >= 0),
    o3 REAL CHECK (o3 >= 0),
    no2 REAL CHECK (no2 >= 0),
    so2 REAL CHECK (so2 >= 0),
    co REAL CHECK (co >= 0),
    source_unit_raw VARCHAR(20) NOT NULL,
    validator_version VARCHAR(20) NOT NULL,
    temperature_c REAL,
    humidity_pct REAL CHECK (humidity_pct BETWEEN 0 AND 100),
    PRIMARY KEY (station_id, observed_at)
);
CREATE INDEX ix_aq_observations_observed_at ON aq_observations USING BRIN (observed_at);

CREATE TABLE aq_forecasts (
    station_id UUID NOT NULL REFERENCES aq_stations (id),
    issued_at TIMESTAMPTZ NOT NULL,
    valid_at TIMESTAMPTZ NOT NULL,
    pm25 REAL CHECK (pm25 >= 0),
    pm10 REAL CHECK (pm10 >= 0),
    model VARCHAR(50) NOT NULL,
    PRIMARY KEY (station_id, issued_at, valid_at)
);
CREATE INDEX ix_aq_forecasts_station_valid ON aq_forecasts (station_id, valid_at);

CREATE TABLE outdoor_plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    planned_start TIMESTAMPTZ NOT NULL,
    duration_min SMALLINT NOT NULL CHECK (duration_min > 0),
    activity_category VARCHAR(20) NOT NULL
        CHECK (activity_category IN ('rest', 'light', 'moderate', 'vigorous')),
    location_rounded GEOGRAPHY(POINT, 4326),
    retention_class VARCHAR(20) NOT NULL DEFAULT 'location'
        REFERENCES retention_policies (retention_class),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE outdoor_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    plan_id UUID REFERENCES outdoor_plans (id),
    started_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ,
    activity_category VARCHAR(20)
        CHECK (activity_category IN ('rest', 'light', 'moderate', 'vigorous')),
    mask_type VARCHAR(20)
        CHECK (mask_type IN ('none', 'cloth', 'surgical', 'certified_respirator')),
    exposure_proxy REAL CHECK (exposure_proxy >= 0),
    exposure_method_version VARCHAR(20) NOT NULL,
    env_certainty VARCHAR(20)
        CHECK (env_certainty IN ('high', 'moderate', 'limited', 'abstain')),
    retention_class VARCHAR(20) NOT NULL DEFAULT 'location'
        REFERENCES retention_policies (retention_class),
    CHECK (ended_at IS NULL OR ended_at > started_at)
);
CREATE INDEX ix_outdoor_sessions_user_time ON outdoor_sessions (user_id, started_at DESC);

CREATE TABLE recommendations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    context VARCHAR(20) NOT NULL CHECK (context IN ('plan', 'session', 'daily', 'symptom')),
    ref_id UUID,
    snapshot_schema_version VARCHAR(10) NOT NULL,
    inputs_minimal JSONB NOT NULL,
    inputs_encrypted BYTEA,
    options JSONB NOT NULL,
    chosen_action VARCHAR(50) NOT NULL,
    rule_ids TEXT[] NOT NULL,
    rule_table_version VARCHAR(20) NOT NULL,
    model_version VARCHAR(50),
    certainty_state VARCHAR(20) NOT NULL
        CHECK (certainty_state IN ('high', 'moderate', 'limited', 'abstain')),
    certainty_reasons TEXT[] NOT NULL,
    message_source VARCHAR(20) NOT NULL
        CHECK (message_source IN ('template', 'llm_validated')),
    template_id VARCHAR(50),
    explanation_text TEXT,
    retention_class VARCHAR(20) NOT NULL DEFAULT 'recommendation'
        REFERENCES retention_policies (retention_class),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (message_source <> 'template' OR template_id IS NOT NULL)
);
CREATE INDEX ix_recommendations_user_time ON recommendations (user_id, created_at DESC);

CREATE TABLE alerts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users (id),
    recipient_id UUID NOT NULL REFERENCES users (id),
    caregiver_link_id UUID REFERENCES caregiver_links (id),
    recommendation_id UUID REFERENCES recommendations (id),
    channel VARCHAR(20) NOT NULL CHECK (channel IN ('push', 'sms', 'email', 'in_app')),
    delivery_status VARCHAR(20) NOT NULL DEFAULT 'queued' CHECK (delivery_status IN (
        'queued', 'sent', 'delivered', 'failed', 'cancelled', 'expired'
    )),
    expires_at TIMESTAMPTZ NOT NULL,
    sent_at TIMESTAMPTZ,
    opened_at TIMESTAMPTZ,
    retention_class VARCHAR(20) NOT NULL DEFAULT 'health_log'
        REFERENCES retention_policies (retention_class),
    -- An alert goes to the patient themself, or to a caregiver through a link.
    CHECK ((caregiver_link_id IS NULL) = (recipient_id = user_id))
);
CREATE INDEX ix_alerts_queued_by_link ON alerts (caregiver_link_id)
    WHERE delivery_status = 'queued';
"""

POLICIES = (
    # Outdoor plans, sessions and recommendations: owner, plus clinician read by share.
    *(
        statement
        for table in PERSONAL_TABLES
        for statement in (
            f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
            f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
            f"CREATE POLICY {table}_owner ON {table} "
            "USING (user_id = app_current_user_id()) "
            "WITH CHECK (user_id = app_current_user_id())",
            f"CREATE POLICY {table}_clinician_read ON {table} FOR SELECT "
            "USING (app_clinician_has_share_permission(user_id, 'view_reports'))",
        )
    ),
    "ALTER TABLE alerts ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE alerts FORCE ROW LEVEL SECURITY",
    # A recipient reads alerts sent to them; a caregiver only while the link is active.
    "CREATE POLICY alerts_recipient_read ON alerts FOR SELECT USING ("
    " recipient_id = app_current_user_id()"
    " AND (caregiver_link_id IS NULL OR EXISTS ("
    "  SELECT 1 FROM caregiver_links c WHERE c.id = alerts.caregiver_link_id"
    "  AND c.status = 'active' AND c.revoked_at IS NULL)))",
    # The patient reads alerts about themself (F2: needed for the cancelling UPDATE to see rows).
    "CREATE POLICY alerts_patient_read ON alerts FOR SELECT "
    "USING (user_id = app_current_user_id())",
    # Alerts are created for the session's patient, to themself or to an active linked caregiver.
    "CREATE POLICY alerts_patient_insert ON alerts FOR INSERT WITH CHECK ("
    " user_id = app_current_user_id()"
    " AND (caregiver_link_id IS NULL OR EXISTS ("
    "  SELECT 1 FROM caregiver_links c WHERE c.id = alerts.caregiver_link_id"
    "  AND c.patient_id = alerts.user_id AND c.caregiver_id = alerts.recipient_id"
    "  AND c.status = 'active' AND c.revoked_at IS NULL)))",
    # F2: the patient may cancel alerts about themself, and may set nothing else.
    "CREATE POLICY alerts_patient_cancel ON alerts FOR UPDATE "
    "USING (user_id = app_current_user_id()) "
    "WITH CHECK (user_id = app_current_user_id() AND delivery_status = 'cancelled')",
)

REVOKE_CAREGIVER_FUNCTION = """
CREATE FUNCTION revoke_caregiver_link(p_link UUID, p_actor UUID) RETURNS void
    LANGUAGE plpgsql
    SET search_path = public
    AS $$
BEGIN
    IF p_actor IS DISTINCT FROM app_current_user_id() THEN
        RAISE EXCEPTION 'actor_is_not_session_user' USING ERRCODE = '42501';
    END IF;
    UPDATE caregiver_links SET status = 'revoked', revoked_at = NOW()
     WHERE id = p_link AND patient_id = p_actor AND status = 'active';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found_or_not_owner' USING ERRCODE = 'P0002';
    END IF;
    UPDATE consents SET withdrawn_at = NOW()
     WHERE id = (SELECT consent_id FROM caregiver_links WHERE id = p_link)
       AND withdrawn_at IS NULL;
    UPDATE alerts SET delivery_status = 'cancelled'
     WHERE caregiver_link_id = p_link AND delivery_status = 'queued';
    INSERT INTO audit_logs (actor_id, action, target_type, target_id)
    VALUES (p_actor, 'caregiver_link_revoked', 'caregiver_link', p_link);
    PERFORM pg_notify('authz_revoked', 'caregiver_link:' || p_link::text);
END $$
"""

REVOKE_SHARE_FUNCTION = """
CREATE FUNCTION revoke_clinic_share(p_share UUID, p_actor UUID) RETURNS void
    LANGUAGE plpgsql
    SET search_path = public
    AS $$
BEGIN
    IF p_actor IS DISTINCT FROM app_current_user_id() THEN
        RAISE EXCEPTION 'actor_is_not_session_user' USING ERRCODE = '42501';
    END IF;
    UPDATE patient_clinic_shares SET status = 'revoked', revoked_at = NOW()
     WHERE id = p_share AND patient_id = p_actor AND status = 'active';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'not_found_or_not_owner' USING ERRCODE = 'P0002';
    END IF;
    UPDATE consents SET withdrawn_at = NOW()
     WHERE id = (SELECT consent_id FROM patient_clinic_shares WHERE id = p_share)
       AND withdrawn_at IS NULL;
    INSERT INTO audit_logs (actor_id, action, target_type, target_id)
    VALUES (p_actor, 'clinic_share_revoked', 'patient_clinic_share', p_share);
    PERFORM pg_notify('authz_revoked', 'clinic_share:' || p_share::text);
END $$
"""

FUNCTIONS = (
    "revoke_caregiver_link(UUID, UUID)",
    "revoke_clinic_share(UUID, UUID)",
)


def _execute_each(script: str) -> None:
    """Run a script one statement at a time (asyncpg accepts one statement per call).

    Statements in TABLES_SQL end with a semicolon at the end of a line, and no statement
    contains one inside it, so splitting on that is exact.
    """
    for statement in script.split(";\n"):
        if statement.strip():
            op.execute(statement)


# Semgrep: the f-strings below interpolate module constants only (role, table and function
# names). DDL cannot take bind parameters, and migrations take no runtime input.
def upgrade() -> None:
    _execute_each(TABLES_SQL)
    for statement in POLICIES:
        op.execute(statement)
    op.execute(REVOKE_CAREGIVER_FUNCTION)
    op.execute(REVOKE_SHARE_FUNCTION)
    for function in FUNCTIONS:
        # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
        op.execute(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC")
        # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
        op.execute(f"GRANT EXECUTE ON FUNCTION {function} TO {RUNTIME_ROLE}")
    # Ingestion writes air data; it holds no personal data. No DELETE anywhere.
    for table in AIR_TABLES:
        # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
        op.execute(f"GRANT SELECT, INSERT ON {table} TO {RUNTIME_ROLE}")
    # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
    op.execute(f"GRANT UPDATE (suspect_since) ON data_sources TO {RUNTIME_ROLE}")
    for table in (*PERSONAL_TABLES, "alerts"):
        # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
        op.execute(f"GRANT SELECT, INSERT, UPDATE ON {table} TO {RUNTIME_ROLE}")


def downgrade() -> None:
    for function in reversed(FUNCTIONS):
        # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
        op.execute(f"DROP FUNCTION {function}")
    for table in ("alerts", "recommendations", "outdoor_sessions", "outdoor_plans"):
        # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
        op.execute(f"DROP TABLE {table}")
    for table in reversed(AIR_TABLES):
        # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
        op.execute(f"DROP TABLE {table}")
