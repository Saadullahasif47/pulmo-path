# Schema design (finalised for migrations)

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.10 (Section 10.2, Day 6; gate G1 "redesigned tenancy/retention schema") |
| Based on | Section 8 illustrative logical schema (v1.3 + v2.0 + v2.1 additions) |
| Authority | The Alembic migrations written in Step 0.19 are authoritative. This document is their specification: every rule below must exist in a migration **and** a test. |
| Decided by | Saad, 2026-11-19 (SD-1 to SD-3) |

This document records only what changes from, or is added to, the Section 8 SQL. Everything not
mentioned here is implemented as Section 8 states it, including: UUID keys, `timestamptz`, money
in integer paisa, CHECK constraints on enum-like columns, consent-ownership composite foreign
keys, the `client_event_id` dedupe keys, no `ON DELETE CASCADE` on health, consent, audit or
research tables, and the `lungguard_api` runtime role being `LOGIN NOSUPERUSER NOBYPASSRLS` and
owning no tables.

## 1. Decisions

### SD-1. Research data lives in a separate database

`tb.*` and `research.*` move out of the main database into a separate PostgreSQL database
(`RESEARCH_DATABASE_URL`). Reason: Section 4.3 item 4 ("research data lives in a separate store,
never in production") and Section 11 item 18 ("research store physically separate").

- Two Alembic environments: `services/api/alembic/` (main) and `services/tb/alembic/` (research).
- Only the isolated TB research service (`services/tb`) connects to the research database. The
  main API's `research` domain reaches it through an integration adapter, never by SQL.
- Cross-database foreign keys are impossible, so:
  - the research database has its **own** `data_sources` table (same columns as the main one),
    and `tb.images.data_source_id` references it;
  - `lung_profiles.research_result_ref` stays an opaque UUID with no foreign key (as Section 8
    already says).
- The research database has its own roles (owner for migrations, a runtime role for the TB
  service). `lungguard_api` has no login on it.
- No research table links to production users (Section 8, unchanged).

### SD-2. One source of truth for TB history and the tier

- `lung_profiles.tb_history` (with its CHECK) is the only place TB history is stored.
- `vulnerability_assessments` is the only place a tier is stored. The current tier is the latest
  row per user (index `(user_id, created_at DESC)`), which also carries its reasons, reliability
  and rule-table version.
- **Removed from `respiratory_profiles`:** `tb_history` and `risk_tier`. It keeps asthma, COPD,
  smoking status, comorbidities, triggers and the clinician-set personal best.

### SD-3. Engine V lives in a new `lungprofile` domain

Backend domains become: auth, consent, air, planner, asthma, **lungprofile**, reports, research.
`lungprofile` follows the standard layout (`service.py` public interface, `engine.py` pure
Engine V, `repo.py`, `schemas.py`) and matches the mobile feature folder `lungprofile`.

## 2. Corrections that enforce rules the plan already states

| # | Change | Rule it enforces |
| --- | --- | --- |
| F1 | `lung_profiles` gets `sandbox BOOLEAN NOT NULL DEFAULT true`, with `CHECK (zones_source <> 'research_model' OR sandbox)` and `CHECK (research_result_ref IS NULL OR sandbox)` | S48: an X-ray-derived input may not exist outside sandbox before G9. Section 8 put this guard on `vulnerability_assessments` only. |
| F2 | `alerts` gets an UPDATE policy letting the patient cancel queued alerts about themselves: `USING (user_id = app.user_id) WITH CHECK (user_id = app.user_id AND delivery_status = 'cancelled')`, **and** a SELECT policy for alerts about themselves (an `UPDATE … WHERE` must also be able to read the rows; without it the cancel still matches 0 rows) | S40. With RLS forced and only a SELECT policy, the revocation function's `UPDATE alerts … 'cancelled'` matches **0 rows without an error**, so queued caregiver alerts would still be delivered. (PostgreSQL: when RLS is enabled and no policy applies to a command, a default-deny policy is assumed. Section 8 reports testing on PostgreSQL 16, but not under which role; test 4 below proves the fix under `lungguard_api`.) |
| F3 | `revoke_caregiver_link` and `revoke_clinic_share` first check `p_actor = current_setting('app.user_id')::uuid` and raise otherwise | Only the patient may revoke (Section 7). The Section 8 function trusted the `p_actor` argument. |
| F4 | `revoke_clinic_share()` is written out in full: same steps as caregiver revocation, and report generation refuses any start time after `revoked_at` | S36. Section 8 only describes it in a comment. |
| F5 | Main-database `model_versions.engine` allows `exposure`, `risk`, `llm_prompt`. Research models (`segmentation`, `quality`, `tb`, `zones`, `cancer_risk`, `ct_nodule`) are registered in the research database's own model registry | SD-1 and Architectural Law 3 ("its own service and model registry"). Section 8's list predates Engines X-zones, E and F. |
| F6 | `audit_logs` and `consents` get `retention_class` (default `audit`) referencing `retention_policies` | Section 8 rule: deletion of consent and audit records runs through the retention job, never a cascade. |
| F7 | `data_sources` gets `suspect_since TIMESTAMPTZ` (the runtime role may update only this column) | S27: a source that changes units is "marked suspect"; Section 8 had no column for it. |

## 3. Retention schedule

The eight classes come from Section 8. How long each is kept is a legal and ethics decision
(Section 2.5, Section 11 item 16), so the first migration seeds every class with
`keep_for_days = NULL`, `action_after = 'review'` and `basis = 'PENDING: set by legal and ethics
review before G5'`. Nothing is deleted automatically until real values are set.

| Class | Used by |
| --- | --- |
| `health_profile` | `respiratory_profiles`, `lung_profiles`, `vulnerability_assessments` |
| `clinical_plan` | `action_plans` |
| `health_log` | `symptom_logs`, `peak_flow_logs`, `exacerbation_events`, `alerts` |
| `location` | `outdoor_plans`, `outdoor_sessions` |
| `recommendation` | `recommendations` |
| `financial` | `subscriptions` |
| `audit` | `audit_logs`, `consents` |
| `research` | Research database tables (governed by the approved protocol) |

## 4. Row-level security

Enabled **and forced** on every health and location table: `respiratory_profiles`,
`lung_profiles`, `vulnerability_assessments`, `action_plans`, `symptom_logs`, `peak_flow_logs`,
`exacerbation_events`, `outdoor_plans`, `outdoor_sessions`, `recommendations`, `alerts`.

| Policy | Applies to | Condition |
| --- | --- | --- |
| Owner | All of the above | `user_id = current_setting('app.user_id')::uuid` (read and write) |
| Clinician read | All of the above except `alerts` | Active, unrevoked `patient_clinic_shares` row with `view_reports`, joined to an active `clinician` membership of that clinic |
| Clinician write | `action_plans` (INSERT/UPDATE) | Same, with `set_action_plan` |
| Clinician write | `respiratory_profiles` (UPDATE) | Same, with `set_personal_best`. RLS is row-level, so the service layer must restrict the update to `personal_best_pef`; a test checks that other columns are refused. |
| Recipient read | `alerts` | As Section 8, including the active caregiver-link check |
| Patient cancel | `alerts` (UPDATE) | F2 |

- Migration 0005 (decisions of 2026-11-24, [decision log](../decisions/decision_log.md)): the
  clinician share check also requires the patient's account to be `active`, so a deletion request
  ends clinician access at once (DEC-05). A trigger on `action_plans` and `respiratory_profiles`
  records provenance (DEC-08): through the runtime role, a patient's own write can never name a
  clinician (`set_by_clinician`, `clinician_confirmed_by`), and a clinician's write must name that
  clinician. A patient who changes a confirmed personal best must clear the confirmation in the
  same update.
- Migration 0006 (DEC-09): a deletion request also ends caregiver access. The `alerts` recipient
  and insert policies require the patient's account to be `active` for caregiver alerts, and an
  `AFTER UPDATE OF status` trigger on `users` cancels queued caregiver alerts, audits it and
  notifies `authz_revoked`. Through the runtime role only the patient in the session can request
  their own deletion (as F3 for revocation).
- Caregivers get **no** policy on raw logs (Section 8). The source for a caregiver's
  `view_status` is defined in Stage 1, as a summary that is not a raw log.
- If `app.user_id` is not set, `current_setting()` raises and the query returns nothing.
- Every policy gets a deny test in `tests/authz/` (Section 15.3), and CI asserts that
  `lungguard_api` is `NOSUPERUSER`, `NOBYPASSRLS` and owns no tables (Section 15.4).

## 5. Table ownership by domain (SD-1, SD-3)

| Owner | Tables |
| --- | --- |
| `auth` | `users`, `device_sessions` |
| `authz` (core) | `role_grants`, `clinics`, `clinic_memberships`, `patient_clinic_shares`, `caregiver_links` |
| `consent` | `consents`, `data_subject_requests` |
| `retention` (core) | `retention_policies` |
| `asthma` | `respiratory_profiles`, `action_plans`, `symptom_logs`, `peak_flow_logs`, `exacerbation_events` |
| `lungprofile` | `lung_profiles`, `vulnerability_assessments` |
| `air` | `data_sources`, `aq_stations`, `aq_observations`, `aq_forecasts` |
| `planner` | `outdoor_plans`, `outdoor_sessions`, `recommendations`, `alerts` |
| core | `audit_logs` (append-only: INSERT only for `lungguard_api`), `model_versions` |
| Stage 8 billing | `subscriptions` |
| Research database (`services/tb`) | `data_sources`, model registry, `tb.subjects`, `tb.images`, `tb.results`, `tb.zone_results`, `research.risk_estimates`, `research.ct_nodule_results` |

Domains read another domain's tables only through its public service interface (Engineering
Constitution rule 3).

## 6. Tests the migrations must ship with (Step 0.19)

1. Migrations apply from an empty database, for both databases.
2. Each deny case fails closed: cross-user, clinician without a share, wrong clinic, revoked share,
   revoked caregiver, deleted account, expired session, and `app.user_id` unset.
3. F1: inserting a `research_model` zone count with `sandbox = false` is rejected.
4. F2 and F3: after `revoke_caregiver_link`, every queued alert for that link has
   `delivery_status = 'cancelled'` (row count checked, not just "no error"), and a call where
   `p_actor` is not the session user raises.
5. F4: a report requested after `revoked_at` is refused, with an audit entry.
6. SD-2: `respiratory_profiles` has no `tb_history` or `risk_tier` column.
7. The runtime role cannot UPDATE or DELETE `audit_logs`.
