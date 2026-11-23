"""Research database: data sources, model registry, TB and Research Lab tables.

Master Plan Sections 5.6, 5.7, 8 and docs/data-governance/schema_design.md SD-1 and F5.
Nothing here links to production users: subjects are pseudonymous, and any re-identification
key stays with the study site (Section 8).

Safety rules enforced in the database:
- S17, S37: a retired model version can hold no alias and produce no new result.
- S39: a result can be stored only for an image whose identifiers were stripped and whose
  second PHI scan passed (otherwise the image stays quarantined).
- Engine E: no score is stored when the model does not apply (Section 8).

The runtime role lungguard_tb is NOSUPERUSER NOBYPASSRLS, owns no tables and has no DELETE.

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

RUNTIME_ROLE = "lungguard_tb"

TABLES_SQL = """
CREATE SCHEMA research;
CREATE SCHEMA tb;

CREATE TABLE research.data_sources (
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
    accessed_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE research.model_versions (
    id VARCHAR(50) PRIMARY KEY,
    model_name VARCHAR(100) NOT NULL,
    engine VARCHAR(20) NOT NULL CHECK (
        engine IN ('segmentation', 'quality', 'tb', 'zones', 'cancer_risk', 'ct_nodule')
    ),
    artifact_sha256 CHAR(64) NOT NULL CHECK (artifact_sha256 ~ '^[0-9a-f]{64}$'),
    git_commit VARCHAR(40) NOT NULL,
    dataset_hash TEXT NOT NULL,
    manifest JSONB NOT NULL,
    metrics JSONB NOT NULL,
    clinical_status VARCHAR(20) NOT NULL DEFAULT 'research'
        CHECK (clinical_status IN ('research', 'shadow', 'clinical_approved', 'retired')),
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    retired_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK ((clinical_status = 'retired') = (retired_at IS NOT NULL)),
    CHECK (clinical_status <> 'clinical_approved' OR approved_at IS NOT NULL)
);

-- Inference loads an explicit approved alias, never "latest" (Section 5.6).
CREATE TABLE research.model_aliases (
    alias VARCHAR(30) NOT NULL CHECK (alias IN ('research-current', 'clinical-approved')),
    engine VARCHAR(20) NOT NULL,
    model_version_id VARCHAR(50) NOT NULL REFERENCES research.model_versions (id),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (alias, engine)
);

CREATE TABLE tb.subjects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    study_id VARCHAR(50) NOT NULL,
    site VARCHAR(100)
);

CREATE TABLE tb.images (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    subject_id UUID NOT NULL REFERENCES tb.subjects (id),
    object_key TEXT NOT NULL,
    input_type VARCHAR(20) NOT NULL CHECK (input_type IN ('dicom', 'png', 'phone_photo')),
    view_position VARCHAR(10) CHECK (view_position IN ('PA', 'AP', 'LATERAL', 'UNKNOWN')),
    acquisition_device VARCHAR(100),
    acquired_on DATE,
    dicom_tags_stripped BOOLEAN NOT NULL,
    phi_scan_passed BOOLEAN NOT NULL DEFAULT false,
    data_source_id UUID REFERENCES research.data_sources (id)
);

CREATE TABLE tb.results (
    image_id UUID PRIMARY KEY REFERENCES tb.images (id),
    quality_pass BOOLEAN NOT NULL,
    rejection_reason VARCHAR(50),
    ood_score REAL,
    model_score REAL CHECK (model_score BETWEEN 0 AND 1),
    calibrated_score REAL CHECK (calibrated_score BETWEEN 0 AND 1),
    heatmap_key TEXT,
    model_version VARCHAR(50) NOT NULL REFERENCES research.model_versions (id),
    decision_state VARCHAR(20) NOT NULL CHECK (decision_state IN (
        'screen_pos_research', 'screen_neg_research', 'abstain', 'rejected_quality'
    )),
    referral_shown BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- S18, S42, S43: an image that failed the quality gate gets a reason and no score.
    CHECK (quality_pass OR (rejection_reason IS NOT NULL AND model_score IS NULL
        AND calibrated_score IS NULL AND decision_state = 'rejected_quality')),
    CHECK ((decision_state = 'rejected_quality') = (NOT quality_pass))
);

CREATE TABLE tb.zone_results (
    image_id UUID NOT NULL REFERENCES tb.results (image_id),
    zone VARCHAR(2) NOT NULL CHECK (zone IN ('RU', 'RM', 'RL', 'LU', 'LM', 'LL')),
    probability REAL NOT NULL CHECK (probability BETWEEN 0 AND 1),
    involved BOOLEAN NOT NULL,
    PRIMARY KEY (image_id, zone)
);

CREATE TABLE research.risk_estimates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    subject_ref UUID NOT NULL,
    model_id VARCHAR(30) NOT NULL CHECK (model_id IN ('plcom2012_norace', 'bach_2003')),
    model_version VARCHAR(20) NOT NULL,
    applicability VARCHAR(30) NOT NULL CHECK (applicability IN (
        'applicable', 'not_applicable_never_smoker', 'not_applicable_age', 'missing_inputs'
    )),
    raw_score REAL CHECK (raw_score BETWEEN 0 AND 1),
    display_band VARCHAR(20) CHECK (display_band IN ('lower', 'intermediate', 'higher')),
    inputs_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (applicability = 'applicable' OR (raw_score IS NULL AND display_band IS NULL))
);

CREATE TABLE research.ct_nodule_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset VARCHAR(20) NOT NULL CHECK (dataset IN ('luna16', 'luna25', 'lidc_idri')),
    series_ref TEXT NOT NULL,
    candidate_xyz_mm REAL[3],
    task VARCHAR(20) NOT NULL CHECK (task IN ('nodule_vs_non', 'malignancy')),
    model_score REAL NOT NULL CHECK (model_score BETWEEN 0 AND 1),
    model_version VARCHAR(50) NOT NULL REFERENCES research.model_versions (id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

GUARD_FUNCTIONS = (
    # S17, S37: no alias may point at a retired model.
    """
    CREATE FUNCTION research.forbid_retired_alias() RETURNS trigger
        LANGUAGE plpgsql SET search_path = research AS $$
    BEGIN
        IF EXISTS (SELECT 1 FROM model_versions
                   WHERE id = NEW.model_version_id AND clinical_status = 'retired') THEN
            RAISE EXCEPTION 'model_version_retired' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END $$
    """,
    # S17, S37: a model cannot be retired while an alias still points at it.
    """
    CREATE FUNCTION research.forbid_retiring_aliased_model() RETURNS trigger
        LANGUAGE plpgsql SET search_path = research AS $$
    BEGIN
        IF NEW.clinical_status = 'retired'
           AND EXISTS (SELECT 1 FROM model_aliases WHERE model_version_id = NEW.id) THEN
            RAISE EXCEPTION 'model_version_still_aliased' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END $$
    """,
    # S37: no new result from a retired model.
    """
    CREATE FUNCTION research.forbid_retired_model_result() RETURNS trigger
        LANGUAGE plpgsql SET search_path = research AS $$
    BEGIN
        IF EXISTS (SELECT 1 FROM model_versions
                   WHERE id = NEW.model_version AND clinical_status = 'retired') THEN
            RAISE EXCEPTION 'model_version_retired' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END $$
    """,
    # S39: results only for images that passed identifier stripping and the second PHI scan.
    """
    CREATE FUNCTION tb.require_deidentified_image() RETURNS trigger
        LANGUAGE plpgsql SET search_path = tb AS $$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM images WHERE id = NEW.image_id
                       AND dicom_tags_stripped AND phi_scan_passed) THEN
            RAISE EXCEPTION 'image_quarantined' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END $$
    """,
)

TRIGGERS = (
    "CREATE TRIGGER forbid_retired_alias BEFORE INSERT OR UPDATE ON research.model_aliases "
    "FOR EACH ROW EXECUTE FUNCTION research.forbid_retired_alias()",
    "CREATE TRIGGER forbid_retiring_aliased_model BEFORE UPDATE ON research.model_versions "
    "FOR EACH ROW EXECUTE FUNCTION research.forbid_retiring_aliased_model()",
    "CREATE TRIGGER forbid_retired_model_result BEFORE INSERT ON tb.results "
    "FOR EACH ROW EXECUTE FUNCTION research.forbid_retired_model_result()",
    "CREATE TRIGGER forbid_retired_model_result BEFORE INSERT ON research.ct_nodule_results "
    "FOR EACH ROW EXECUTE FUNCTION research.forbid_retired_model_result()",
    "CREATE TRIGGER require_deidentified_image BEFORE INSERT ON tb.results "
    "FOR EACH ROW EXECUTE FUNCTION tb.require_deidentified_image()",
)

GRANTS = (
    f"GRANT USAGE ON SCHEMA research, tb TO {RUNTIME_ROLE}",
    f"GRANT SELECT ON research.data_sources, research.model_versions, research.model_aliases "
    f"TO {RUNTIME_ROLE}",
    f"GRANT SELECT, INSERT ON tb.subjects, tb.images, tb.results, tb.zone_results, "
    f"research.risk_estimates, research.ct_nodule_results TO {RUNTIME_ROLE}",
    # Only the outcome of the PHI scan may change after an image is recorded.
    f"GRANT UPDATE (phi_scan_passed) ON tb.images TO {RUNTIME_ROLE}",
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
    # Cluster-wide role, created only if missing; its password is set by deployment.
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
    _execute_each(TABLES_SQL)
    for function in GUARD_FUNCTIONS:
        op.execute(function)
    for trigger in TRIGGERS:
        op.execute(trigger)
    for grant in GRANTS:
        op.execute(grant)


def downgrade() -> None:
    op.execute("DROP SCHEMA tb CASCADE")
    op.execute("DROP SCHEMA research CASCADE")
