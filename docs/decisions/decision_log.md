# Decision log

Decisions taken by Saad on items the Master Plan leaves open. Each entry names where it is recorded
or enforced. Clinical items still need the pulmonologist's sign-off at gate G2, and data-handling
items the ethics and legal review the plan requires; a decision here does not replace either.

## 2026-11-24

| ID | Topic | Decision | Recorded or enforced in |
| --- | --- | --- | --- |
| DEC-01 | Reference Android phone (Step 0.22) | Saad's own phone: **vivo V20, Android 11** (API level 30). Used for performance targets, Urdu layout checks (S41) and Maestro flows. | Tracker row 0.22 |
| DEC-02 | Staging for CI item 10 (Section 15.4) | For now, CI builds the API Docker image and smoke-tests it; no hosted server and no account. A free hosted staging server is chosen before gate G5. Staging never holds real patient data. | Tracker row 0.22 |
| DEC-03 | OpenAQ API key | Saad creates a free key and stores it only as the GitHub secret `OPENAQ_API_KEY` and in a local `.env`, never in the repository or in chat. Open-Meteo is used until then. | `infra/.env.example` (`OPENAQ_API_KEY`) |
| DEC-04 | Replay data source (Step 0.15, part of D-6) | Open-Meteo historical air quality (CAMS model data), labelled as model data. OpenAQ or EPA Punjab station data is added when available, and the two are compared. The replay days are still to be chosen. | [Outcome definitions](../../ml/protocols/outcome_definitions_v0.md) D-6 |
| DEC-05 | Clinician access after a deletion request | Access ends at once: once `users.status` is `deletion_requested`, no clinician share allows reading or writing. | Migration 0005; `authz/test_rls.py::test_a_deletion_request_ends_clinician_access_at_once`; [isolation matrix](../security/isolation_matrix.md) |
| DEC-06 | Proposed privacy controls P1–P5 | All five confirmed, with two clarifications. (1) Rounding the location to about 100 m does not change air-quality values, which come from stations and model grids kilometres apart. (3) Notifications are delivered while the app is closed, like any messaging app. Air-quality alerts may state the smog level and general advice, but never the user's condition or health values; those appear only inside the app. | [Privacy data map](../data-governance/privacy_data_map.md) |
| DEC-07 | TBX11K licence | Used for the FYP research and Paper 1. The CC BY-NC-SA 4.0 licence allows non-commercial research, so no permission is needed for that. Commercial use of models trained on TBX11K still needs written permission. The D10 email is optional. | [Source register](../data-governance/source_licence_register.md); [dependency register](../regulatory/dependency_register.md) D10 |
| DEC-08 | Who enters the action plan and personal best | Patients may enter their own (for example from their doctor's written plan). Such values are marked patient-entered until a clinician confirms them. How the app words its advice for unconfirmed values is a clinical rule for the pulmonologist (G2). | Migration 0005 provenance trigger; `authz/test_rls.py` provenance tests; [schema design](../data-governance/schema_design.md) |
| DEC-09 | Caregivers after a deletion request | Caregiver access also ends at once: caregivers can no longer read the patient's alerts, no new caregiver alert can be created, and queued caregiver alerts are cancelled and audited in the same transaction. Alerts already sent stay as history. Only the patient can request their own deletion through the app. | Migration 0006; `authz/test_revocation.py` deletion tests; [isolation matrix](../security/isolation_matrix.md) |

## Open

- For the supervisor: outcome decisions D-1 to D-5, D-7 and D-8
  ([outcome definitions](../../ml/protocols/outcome_definitions_v0.md)), the replay days (D-6), and
  the Urdu comprehension test sample size and pass criteria
  ([plan](../clinical/urdu_review_and_comprehension_plan.md)).
