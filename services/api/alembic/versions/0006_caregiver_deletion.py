"""A deletion request also ends caregiver access at once (decision DEC-09, 2026-11-24).

When ``users.status`` becomes ``deletion_requested``:

- caregivers can no longer read the patient's alerts, and no new caregiver alert can be created
  (RLS on ``alerts``);
- queued caregiver alerts are cancelled in the same transaction and the cancellation is audited
  (trigger on ``users``). Alerts already sent are past facts and stay as they are, as with link
  revocation (F2, S40);
- through the runtime role, only the patient in the session can request their own deletion, like
  revocation (F3). Otherwise row-level security would hide the alerts to cancel.

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-24
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ACTIVE_LINK = (
    "  SELECT 1 FROM caregiver_links c WHERE c.id = alerts.caregiver_link_id"
    "  AND c.status = 'active' AND c.revoked_at IS NULL"
)
ACTIVE_LINK_FOR_INSERT = (
    "  SELECT 1 FROM caregiver_links c WHERE c.id = alerts.caregiver_link_id"
    "  AND c.patient_id = alerts.user_id AND c.caregiver_id = alerts.recipient_id"
    "  AND c.status = 'active' AND c.revoked_at IS NULL"
)
PATIENT_ACTIVE = (
    "  AND EXISTS (SELECT 1 FROM users u WHERE u.id = alerts.user_id AND u.status = 'active')"
)


def _recipient_read(patient_must_be_active: bool) -> str:
    extra = PATIENT_ACTIVE if patient_must_be_active else ""
    return (
        "CREATE POLICY alerts_recipient_read ON alerts FOR SELECT USING ("
        " recipient_id = app_current_user_id()"
        " AND (caregiver_link_id IS NULL OR EXISTS ("
        f"{ACTIVE_LINK}{extra})))"
    )


def _patient_insert(patient_must_be_active: bool) -> str:
    extra = PATIENT_ACTIVE if patient_must_be_active else ""
    return (
        "CREATE POLICY alerts_patient_insert ON alerts FOR INSERT WITH CHECK ("
        " user_id = app_current_user_id()"
        " AND (caregiver_link_id IS NULL OR EXISTS ("
        f"{ACTIVE_LINK_FOR_INSERT}{extra})))"
    )


DELETION_FUNCTION = """
CREATE FUNCTION app_on_deletion_request()
    RETURNS trigger
    LANGUAGE plpgsql
    SET search_path = public
    AS $$
    DECLARE
        v_cancelled INTEGER;
    BEGIN
        IF current_user = 'lungguard_api' AND NEW.id <> app_current_user_id() THEN
            RAISE EXCEPTION 'only the patient in the session can request deletion of their account'
                USING ERRCODE = 'insufficient_privilege';
        END IF;
        UPDATE alerts SET delivery_status = 'cancelled'
         WHERE user_id = NEW.id AND caregiver_link_id IS NOT NULL
           AND delivery_status = 'queued';
        GET DIAGNOSTICS v_cancelled = ROW_COUNT;
        INSERT INTO audit_logs (actor_id, action, target_type, target_id, reason)
        VALUES (
            NULLIF(current_setting('app.user_id', true), '')::UUID,
            'deletion_requested_caregiver_alerts_cancelled', 'user', NEW.id,
            v_cancelled || ' queued caregiver alerts cancelled'
        );
        PERFORM pg_notify('authz_revoked', 'deletion_requested:' || NEW.id::text);
        RETURN NEW;
    END
    $$
"""

DELETION_TRIGGER = (
    "CREATE TRIGGER users_deletion_request AFTER UPDATE OF status ON users FOR EACH ROW "
    "WHEN (NEW.status = 'deletion_requested' AND OLD.status IS DISTINCT FROM NEW.status) "
    "EXECUTE FUNCTION app_on_deletion_request()"
)


def _replace_alert_policies(patient_must_be_active: bool) -> None:
    op.execute("DROP POLICY alerts_recipient_read ON alerts")
    op.execute(_recipient_read(patient_must_be_active))
    op.execute("DROP POLICY alerts_patient_insert ON alerts")
    op.execute(_patient_insert(patient_must_be_active))


def upgrade() -> None:
    _replace_alert_policies(patient_must_be_active=True)
    op.execute(DELETION_FUNCTION)
    op.execute("REVOKE ALL ON FUNCTION app_on_deletion_request() FROM PUBLIC")
    op.execute(DELETION_TRIGGER)


def downgrade() -> None:
    op.execute("DROP TRIGGER users_deletion_request ON users")
    op.execute("DROP FUNCTION app_on_deletion_request()")
    _replace_alert_policies(patient_must_be_active=False)
