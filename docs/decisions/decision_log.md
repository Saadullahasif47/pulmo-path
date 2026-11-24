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

## 2026-11-24 — research decisions delegated by Saad

Saad asked Claude to research and decide the items meant for the supervisor ("decide yourself
after doing research"). They are recorded as decided so the Paper 1 protocol can be frozen
(Step 0.25). The supervisor may still ratify or change them; a change after the freeze becomes a
dated protocol amendment, never a silent edit. Clinical items (DEC-16, DEC-17) are provisional
research definitions for the optional Engine C and need the pulmonologist's confirmation before
any Engine C data are collected (which also needs G3).

| ID | Topic | Decision | Basis |
| --- | --- | --- | --- |
| DEC-10 | D-1: TBX11K positive class | Active and latent TB together are positive; healthy and sick-but-not-TB are negative. Active-only is a secondary analysis. | Shenzhen and Montgomery label only TB versus normal; published TBX11K binary protocols differ (some active-only), so the choice is stated and the alternative reported. |
| DEC-11 | D-2: primary outcome of Paper 1 | RQ1: AUROC difference, lung crop minus full image, DenseNet-121, on the pooled external sets (DeLong, two-sided, alpha 0.05). RQ2-RQ4 are secondary. | The core claim; needs only public data, so it does not depend on Study 4 or the photo set. |
| DEC-12 | D-3: operating point and abstention | The operating threshold is the highest score threshold with at least 90% sensitivity on the calibration split (WHO screening target). The abstention band around it is the narrowest band whose selective error (misclassification among answered images) is at most 10% on the calibration split, with coverage not below 50%; if 10% is not reachable, the 50%-coverage band is used and that is reported. Results are also reported at a fixed 80% coverage, with the full risk-coverage curve and AURC. | WHO target product profile (sensitivity above 90%, specificity above 70%), as already cited in the plan. |
| DEC-13 | D-4: zone-overlap grid | 5, 10 (primary), 20, 30 and 50%. | Brackets the protocol value on both sides. |
| DEC-14 | D-5: Paper 2 outcomes | The draft operational definitions are confirmed; the primary outcome is the relative exposure-proxy reduction of arm E against arm A. Abstention correctness, stability and data freshness are secondary. | The paper's main claim; the others are safety properties. |
| DEC-15 | D-6: replay days | Every day from 1 November to 31 January of 2023-24, 2024-25 and 2025-26, for Lahore, Faisalabad and Multan, from Open-Meteo (CAMS) history; results are grouped by daily PM2.5 with the Punjab 24-hour standard of 35 micrograms per cubic metre as one cut-off. All days are used, none hand-picked. | Open-Meteo global history starts in August 2022; using whole seasons avoids selection bias. |
| DEC-16 | D-7: Engine C attack window (provisional) | An exacerbation (systemic steroids for at least 3 days, or an emergency visit or admission needing them; ATS/ERS) counts when it starts within 7 days after a reading; courses at least 7 days apart are separate events. | ATS/ERS severe-exacerbation definition; the 7-day window needs the pulmonologist. |
| DEC-17 | D-8: symptom-worsening day (provisional) | At least 2 consecutive days in the yellow zone or worse on the patient's clinician-signed action plan, without systemic steroids or an emergency visit. No thresholds are set by LungGuard. | Mirrors the moderate-exacerbation concept; the zones come from the clinician. |
| DEC-18 | Urdu comprehension sample | 60 adults: 30 Urdu-script and 30 Roman Urdu readers (people with chronic respiratory conditions and adult caregivers). | With 60, 55 correct gives a 95% Wilson lower bound of about 82%. |
| DEC-19 | Urdu pass criteria | Emergency and red-zone screens pass with at least 55 of 60 correct and at least 27 of 30 in each script group; other screens with at least 48 of 60. Any screen where a participant chooses a dangerous action is rewritten and re-tested regardless of the score. | Confidence-bound approach of the FDA label-comprehension guidance. |
| DEC-20 | Backup bilingual reviewer | A second bilingual physician from the partner hospital, named by the pulmonologist. | — |
| DEC-21 | Comprehension test ethics route | The partner hospital's IRB (D2) before any participant takes part. | Plan gates G3 and G5. |
| DEC-22 | Non-reply from dataset authors (D5) | Reminders at 2 and 4 weeks; with no reply, Paper 1 states that label confirmation is unknown as a limitation and the set stays external-test only. | Plan Section 2.3 (external test only). |

## Open

- Supervisor ratification of DEC-10 to DEC-22; pulmonologist confirmation of DEC-16 and
  DEC-17.
