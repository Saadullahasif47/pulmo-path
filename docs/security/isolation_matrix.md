# Authorization isolation matrix

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.13 (Section 10.2, Day 9) and Section 11 item 10 |
| Rule | Every case must **fail closed**. Every RLS policy has a deny test in `services/api/tests/authz/` (Section 15.3) |
| Runs | In CI on PostgreSQL 16 as the real runtime role `lungguard_api` (`api-integration` job) |

The plan's Day 9 cases and the other isolation cases from Section 11 item 10, each with the test
that proves it.

| Case | Layer | Status | Proved by |
| --- | --- | --- | --- |
| No authenticated user in the session | Database (RLS) | Proven | `authz/test_rls.py::test_without_a_user_in_the_session_nothing_is_readable` |
| Cross-user read | Database (RLS) | Proven | `authz/test_rls.py::test_a_patient_sees_only_their_own_logs` |
| Cross-user write | Database (RLS) | Proven | `authz/test_rls.py::test_a_patient_cannot_write_a_row_for_someone_else` |
| Clinician without a share | Database (RLS) | Proven | `authz/test_rls.py::test_a_clinician_with_an_active_share_reads_only_that_patient` |
| Wrong clinic | Database (RLS) | Proven | `authz/test_rls.py::test_wrong_clinic_revoked_membership_and_caregiver_see_no_logs[other_clinic_clinician]` |
| Revoked clinic membership | Database (RLS) | Proven | `authz/test_rls.py::test_wrong_clinic_revoked_membership_and_caregiver_see_no_logs[revoked_clinician]` |
| Revoked share | Database (RLS) | Proven | `authz/test_rls.py::test_revoking_the_share_removes_clinician_access_immediately`; `authz/test_revocation.py::test_revoking_a_clinic_share_removes_clinician_access` |
| Revoked caregiver (and queued alerts) | Database (RLS + revocation function) | Proven | `authz/test_revocation.py::test_after_revocation_the_caregiver_sees_no_alerts`; `authz/test_revocation.py::test_revoking_a_caregiver_link_cancels_its_queued_alerts_in_one_transaction` |
| Caregiver reading raw health logs | Database (RLS) | Proven | `authz/test_rls.py::test_wrong_clinic_revoked_membership_and_caregiver_see_no_logs[caregiver]` |
| Permission outside the share | Database (RLS) | Proven | `authz/test_rls.py::test_clinician_writes_follow_the_share_permissions` |
| Revocation by someone other than the patient | Database (function) | Proven | `authz/test_revocation.py::test_only_the_patient_in_the_session_can_revoke` |
| Deleting health, identity or consent rows | Database (privileges) | Proven | `authz/test_rls.py::test_runtime_role_cannot_delete_health_rows`; `test_migrations.py::test_runtime_role_cannot_delete_identity_or_consent_rows` |
| Clinician access after a deletion request (DEC-05) | Database (RLS) | Proven | `authz/test_rls.py::test_a_deletion_request_ends_clinician_access_at_once` |
| Caregiver access after a deletion request (DEC-09) | Database (RLS + trigger) | Proven | `authz/test_revocation.py::test_a_deletion_request_ends_caregiver_access_and_cancels_queued_alerts`; `authz/test_revocation.py::test_only_the_patient_in_the_session_can_request_their_deletion` |
| **Deleted account** | Authentication | **Pending** | Stage 1 authentication (Step 1.x), after gate G1 |
| **Expired session** | Authentication | **Pending** | Stage 1 authentication (Step 1.x), after gate G1 |

## Pending cases

Both pending cases depend on the authentication layer (tokens, device sessions with refresh
rotation), which is Stage 1 work and downstream of gate G1. They are written as real tests in the
same change that builds authentication, never as placeholders. Step 0.13 stays IN PROGRESS until
they pass.

Decided on 2026-11-24 ([DEC-05](../decisions/decision_log.md)): once a patient requests deletion
(`users.status = 'deletion_requested'`), clinicians lose access at once. Migration 0005 enforces
this in the share check. Caregivers lose access at once too ([DEC-09](../decisions/decision_log.md)):
migration 0006 hides their alerts, blocks new ones and cancels queued ones.
