"""Deletion requests end clinician access; only the writing clinician can be recorded as one.

Decisions of 2026-11-24 (docs/decisions/decision_log.md):

- DEC-05: when a patient requests deletion (``users.status = 'deletion_requested'``), clinicians
  with a share lose access at once, not when the retention job runs. The share check now requires
  the patient's account to be active.
- DEC-08: patients may enter their own action plan and personal best; these stay marked as
  patient-entered until a clinician confirms them. A trigger stops a write through the runtime
  role from naming a clinician other than the one writing, so a patient-entered value can never
  appear clinician-confirmed.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-24
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RUNTIME_ROLE = "lungguard_api"


def _share_check(patient_must_be_active: bool) -> str:
    active_patient = (
        "AND EXISTS (SELECT 1 FROM users u WHERE u.id = p_patient AND u.status = 'active')"
        if patient_must_be_active
        else ""
    )
    return f"""
CREATE OR REPLACE FUNCTION app_clinician_has_share_permission(p_patient UUID, p_permission TEXT)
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
              {active_patient}
        )
    $$
"""


SHARE_CHECK_ACTIVE_PATIENT = _share_check(patient_must_be_active=True)
SHARE_CHECK_ORIGINAL = _share_check(patient_must_be_active=False)

# Applies only to the runtime role (the API path); migrations and the owner are trusted.
# app_current_user_id() raises when no user is set, so the check fails closed.
PROVENANCE_FUNCTION = f"""
CREATE FUNCTION app_guard_clinical_provenance()
    RETURNS trigger
    LANGUAGE plpgsql
    SET search_path = public
    AS $$
    DECLARE
        v_actor UUID;
    BEGIN
        IF current_user <> '{RUNTIME_ROLE}' THEN
            RETURN NEW;
        END IF;
        v_actor := app_current_user_id();

        IF TG_TABLE_NAME = 'action_plans' THEN
            IF NEW.user_id = v_actor THEN
                IF NEW.set_by_clinician IS NOT NULL THEN
                    RAISE EXCEPTION 'a patient-entered action plan cannot name a clinician'
                        USING ERRCODE = 'check_violation';
                END IF;
            ELSIF NEW.set_by_clinician IS DISTINCT FROM v_actor THEN
                RAISE EXCEPTION 'set_by_clinician must be the clinician writing the plan'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END IF;

        -- respiratory_profiles: the clinician confirmation covers personal_best_pef.
        IF NEW.user_id = v_actor THEN
            IF TG_OP = 'INSERT' THEN
                IF NEW.clinician_confirmed_by IS NOT NULL OR NEW.clinician_confirmed_at IS NOT NULL
                THEN
                    RAISE EXCEPTION 'a patient-entered personal best cannot be clinician-confirmed'
                        USING ERRCODE = 'check_violation';
                END IF;
            ELSIF NEW.personal_best_pef IS DISTINCT FROM OLD.personal_best_pef THEN
                IF NEW.clinician_confirmed_by IS NOT NULL OR NEW.clinician_confirmed_at IS NOT NULL
                THEN
                    RAISE EXCEPTION 'a patient-entered personal best cannot be clinician-confirmed'
                        USING ERRCODE = 'check_violation';
                END IF;
            ELSIF NEW.clinician_confirmed_by IS DISTINCT FROM OLD.clinician_confirmed_by
               OR NEW.clinician_confirmed_at IS DISTINCT FROM OLD.clinician_confirmed_at THEN
                RAISE EXCEPTION 'a patient cannot change the clinician confirmation'
                    USING ERRCODE = 'check_violation';
            END IF;
        ELSIF NEW.clinician_confirmed_by IS DISTINCT FROM v_actor
           OR NEW.clinician_confirmed_at IS NULL THEN
            RAISE EXCEPTION 'a clinician update must record that clinician as confirming'
                USING ERRCODE = 'check_violation';
        END IF;
        RETURN NEW;
    END
    $$
"""

TRIGGERS = (
    "CREATE TRIGGER action_plans_provenance BEFORE INSERT OR UPDATE ON action_plans "
    "FOR EACH ROW EXECUTE FUNCTION app_guard_clinical_provenance()",
    "CREATE TRIGGER respiratory_profiles_provenance "
    "BEFORE INSERT OR UPDATE ON respiratory_profiles "
    "FOR EACH ROW EXECUTE FUNCTION app_guard_clinical_provenance()",
)


# Semgrep: PROVENANCE_FUNCTION interpolates only the RUNTIME_ROLE constant. DDL cannot take bind
# parameters, and migrations take no runtime input.
def upgrade() -> None:
    op.execute(SHARE_CHECK_ACTIVE_PATIENT)
    # nosemgrep: sqlalchemy-execute-raw-query, formatted-sql-query
    op.execute(PROVENANCE_FUNCTION)
    op.execute("REVOKE ALL ON FUNCTION app_guard_clinical_provenance() FROM PUBLIC")
    for statement in TRIGGERS:
        op.execute(statement)


def downgrade() -> None:
    op.execute("DROP TRIGGER respiratory_profiles_provenance ON respiratory_profiles")
    op.execute("DROP TRIGGER action_plans_provenance ON action_plans")
    op.execute("DROP FUNCTION app_guard_clinical_provenance()")
    op.execute(SHARE_CHECK_ORIGINAL)
