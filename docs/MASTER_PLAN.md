# LungGuard AI — Master Plan

## Current version

| Field | Value |
| --- | --- |
| Current plan | **v2.1.1** (19 Nov 2026) |
| File | [`MASTER_PLAN_v2.1.1.pdf`](MASTER_PLAN_v2.1.1.pdf) |
| SHA-256 | `ae5bb2490840c5522d91f8621ab0e4f329e568f57ba730fae1fb78e3e13f70ca` |
| Track A regulatory status | **PENDING DRAP/MDB** (undetermined until DRAP/MDB replies in writing) |

The PDF is the single source of truth. It never overrides current law, DRAP decisions,
ethics approvals or store rules; if they conflict, work stops and the conflict is flagged.
This file only records the current version, the version history and the Section 18
progress tracker. It does not change any decision in the plan.

## Version history

v1 to v2.0 are kept as history and are no longer current. Their content is recorded in the
change log on pages 2–5 of the v2.1.1 PDF; separate files for those versions are not in
this repository.

| Version | Date | Status |
| --- | --- | --- |
| v1 | 18 Nov 2026 | Historical (frozen) |
| v1.1 | 18 Nov 2026 | Historical |
| v1.2 | 18 Nov 2026 | Historical |
| v1.3 | 18 Nov 2026 | Historical |
| v1.3.1 | 18 Nov 2026 | Historical |
| v2.0 | 19 Nov 2026 | Historical |
| v2.1 | 19 Nov 2026 | Superseded by v2.1.1 |
| v2.1.1 | 19 Nov 2026 | **Current** |

## Build progress tracker (Section 18)

Update after every completed step. Status: PENDING, IN PROGRESS, DONE, BLOCKED.
Link the evidence file for every gate.

| Step | Description | Status | Date | Evidence / notes |
| --- | --- | --- | --- | --- |
| 0.1 | v1 to v2.0 kept as history; v2.1 current; Track A marked pending | DONE | 2026-11-19 | This file (version history, Track A status); [`README.md`](../README.md) |
| 0.2 | Intended Use v1 written | DONE | 2026-11-19 | [`intended_use_v1.md`](regulatory/intended_use_v1.md) (Track A, DRAP attachment); [`intended_use_v2.md`](regulatory/intended_use_v2.md) (current, adds Track B). PDF export made when attached to the DRAP request (0.4). |
| 0.3 | Pulmonologist contacted with specific brief | PENDING | | |
| 0.4 | DRAP classification request sent (Track A + Track B question) | IN PROGRESS | 2026-11-19 | Letter drafted: [`drap_classification_request.md`](regulatory/drap_classification_request.md); attachments [`intended_use_v1.pdf`](regulatory/intended_use_v1.pdf), [`intended_use_v2.pdf`](regulatory/intended_use_v2.pdf). DONE when sent and logged with date and reference. |
| 0.5 | Partner IRB (NBC-registered) contacted; NBC-R route confirmed | IN PROGRESS | 2026-11-19 | Email drafted: [`irb_nbc_request.md`](regulatory/irb_nbc_request.md). DONE when the hospital confirms NBC registration and the NBC-R workflow in writing. Route revised by the supervisor on 2026-11-25 (DEC-21): hospital IRB plus IUB's ethics committee (or its written reliance), NBC status of both checked; asthma cohort removed with Engine C. |
| 0.6 | Regulatory dependency register created | DONE | 2026-11-19 | [`dependency_register.md`](regulatory/dependency_register.md) (15 dependencies, D1–D15) |
| 0.7 | Licence/data requests sent (ACT, GINA, EPA Punjab, Open-Meteo, TBX11K) | IN PROGRESS | 2026-11-19 | Emails drafted: [`licence_data_requests.md`](regulatory/licence_data_requests.md); register rows D6–D10. DONE when all five are sent and logged. |
| 0.8 | Source and licence register built | DONE | 2026-11-19 | [`source_licence_register.md`](data-governance/source_licence_register.md) (S1–S15, checked against live pages); snapshots in [`docs/sources/2026-11-19/`](sources/2026-11-19/) |
| 0.9 | Engine A exposure proxy specified with real units, comparison domain and version | DONE | 2026-11-19 | [`engine_a_exposure_index_spec.md`](clinical/engine_a_exposure_index_spec.md) (`exposure-pm25-v1`; weights from EPA EFH Table 6-2) |
| 0.10 | Schema redesign finalised | DONE | 2026-11-19 | [`schema_design.md`](data-governance/schema_design.md) (SD-1 separate research DB, SD-2 single source for TB history/tier, SD-3 `lungprofile` domain; fixes F1–F6) |
| 0.11 | Threat model and privacy data map | DONE | 2026-11-19 | [`privacy_data_map.md`](data-governance/privacy_data_map.md) (DF-01–DF-23, processors); [`threat_model.md`](security/threat_model.md) (T01–T30, each mapped to a control and a test). Five proposed controls (P) await confirmation. |
| 0.12 | Repo, CI, local infrastructure | DONE | 2026-11-23 | Section 9 layout, [ADR-001](adr/ADR-001-modular-monolith.md), [ADR-002](adr/ADR-002-tb-service-boundary.md) (PR #10); FastAPI skeleton with error envelope, request IDs, health/readiness (PR #11); Expo SDK 58 skeleton (PR #12); [docker-compose](../infra/docker-compose.yml) Postgres/PostGIS, research Postgres, Redis (PR #13); mock air-quality adapter and ingestion validator (PR #14); [pre-commit](../.pre-commit-config.yaml). Required CI checks: secret-scan, markdown-lint, api-quality, api-integration, mobile-quality, pre-commit. |
| 0.13 | Auth/tenancy isolation tests written first | DONE | 2026-11-24 | [Isolation matrix](security/isolation_matrix.md): cross-user, clinician without a share, wrong clinic, revoked membership, revoked share and revoked caregiver proven at database level as the runtime role (`services/api/tests/authz/`). Deleted account and expired session need the Stage 1 authentication layer (after G1). Deleted account and expired session proven with Stage 1 authentication (`auth/test_auth_flows.py`); all Section 11 item 10 cases pass. |
| 0.14 | OpenAQ/Open-Meteo dev connectors with provenance | DONE | 2026-11-23 | Resilient HTTP client; Open-Meteo and OpenAQ v3 providers querying fixed city points and boxes only (PR #21); values stored insert-only with provenance (observation → station with PostGIS point → data source with licence, commercial-use and attribution fields), sources marked suspect on a unit change (S27), tested as the runtime role. Live OpenAQ use needs an API key from Saad. |
| 0.15 | Expo replay dataset from real history | DONE | 2026-11-24 | [Replay dataset](../ml/exposure/replay/README.md) (DEC-15): every 1 Nov-31 Jan day of 2023-26 for Lahore, Faisalabad and Multan from Open-Meteo history (CAMS model data, labelled as such), validated like live data; 828 complete city-days with provenance and hashes; built by `python -m app.workers.replay_build`. Revised by DEC-15 (2026-11-25): source is the 3-hourly CAMS global forecast (attribution corrected in code); days stratified by US AQI and WHO 2021 bands and terciles (`strata.csv`, `python -m studies.replay_strata`). |
| 0.16 | AAMOS-00 audit notebook | DONE | 2026-11-25 | [Audit report](../ml/risk/aamos00_audit.md), generated by the tested `python -m risk.aamos_audit` (a script instead of a notebook, so it is reproducible): 22 participants; primary outcome only as a self-reported proxy (19-39 independent episodes in 8 participants, 4.9 per candidate feature); secondary outcome not definable (no clinician-signed zones). Verdict: too few events for a deployable Engine C model, an accepted conclusion (plan 5.3 item 11). On 2026-11-25 the supervisor removed Engine C from the FYP (DEC-17); the audit is now a Paper 2 feasibility check: Riley (`pmsampsize`) criteria need 110 events, AAMOS-00 has 39 independent episodes, so model development is not supported; peak-flow proxy 37 episodes; moderate events wait for the pulmonologist's definition. |
| 0.17 | Clinical rule spec drafted (values pending) | DONE | 2026-11-23 | [`rule_table_v0.yaml`](../services/api/rules/rule_table_v0.yaml): 17 rules and 14 templates restating the plan, every clinical value and text `PENDING_CLINICIAN_REVIEW`; [spec for the pulmonologist](clinical/clinical_rule_spec.md); [change log](../services/api/rules/CHANGELOG.md). A test fails the build if any value is filled in before sign-off. |
| 0.18 | 30 user + 5 clinic interviews | PENDING | | |
| 0.19 | Alembic migrations: consent-ownership FKs, CHECKs, RLS policies, revocation procedure, deny tests | DONE | 2026-11-23 | Main DB: migrations 0001 (identity, authorization, consent, audit; runtime role, PR #16), 0002 (health tables, forced RLS, PR #17), 0003 (air, planner, alerts; revocation functions F2–F4, PR #18). Research DB: separate migrations in `services/tb/alembic` (SD-1, F5; safety triggers for S17, S37, S39). All round-trip and deny-tested on PostgreSQL 16 in CI. S36 report refusal is enforced in the reports domain when it is built. |
| 0.20 | Safety cases S24–S41 stubbed; Urdu review and comprehension test plan | DONE | 2026-11-24 | [Safety case register](clinical/safety_case_register.md) (S1a–S60); S24–S41 each tagged on a real test or an explicit stub, enforced by a coverage meta-test; [Urdu review and comprehension plan](clinical/urdu_review_and_comprehension_plan.md) (pass criteria set by the supervisor on 2026-11-25: ISPOR translation steps, 30% low-literacy share, Clopper-Pearson lower-bound pass rules, DEC-18 to DEC-20). |
| 0.21 | Research protocol outcome definitions drafted (before any ML) | DONE | 2026-11-24 | [Outcome definitions v0](../ml/protocols/outcome_definitions_v0.md): Paper 1 (RQ1–RQ4, reference standards, metrics, fixed zone rule, shortcut audit), Paper 2 (arms A–E, operational outcomes). Eight decisions (D-1 to D-8), revised by the supervisor on 2026-11-25; Engine C removed. |
| 0.22 | Reference Android phone named; pre-commit, lockfiles and Section 15.4 CI quality gate green on an empty skeleton | IN PROGRESS | 2026-11-24 | Section 15.4 items 1–9 green on the skeleton and required on `main`: lockfiles and gitleaks; ruff and mypy `--strict`; tsc, ESLint and Prettier; unit and PostgreSQL integration tests; migration round trips; safety library; [OpenAPI snapshot](../contracts/openapi/README.md) with an `oasdiff` breaking-change gate and the generated mobile client (PRs #27, #29, #30); pip-audit, npm audit, Semgrep CE and a CycloneDX SBOM (PR #28). Reference phone: vivo V20, Android 11 ([DEC-01](decisions/decision_log.md)). Item 10: CI Docker build and smoke test first, hosted staging before G5 (DEC-02); Maestro on the reference phone. |
| 0.23 | Radiologist contacted for zone annotation (Study 4); terms agreed in writing | PENDING | | |
| 0.24 | Pakistani TB dataset authors emailed about licence and label confirmation | IN PROGRESS | 2026-11-24 | [Email drafted](regulatory/licence_data_requests.md#6-pakistani-tb-chest-x-ray-set-authors--licence-and-labels-register-d5) (licence vs site footer, how labels were confirmed, repeated patients, ethics, provenance); register D5 `Drafted`. DONE when sent. |
| 0.25 | Paper 1 protocol v1 written and tagged in git before any training | DONE | 2026-11-24 | [Protocol v1](../ml/protocols/paper1_protocol_v1.md), tag `paper1-protocol-v1`; decisions DEC-10 to DEC-22 made under Saad's delegation and reviewed by the supervisor on 2026-11-25 (DEC-11 replaced, the rest changed, Engine C removed): Amendment 3, tag `paper1-protocol-v1.3`; v1.2 is the submitted draft. OSF or Zenodo deposit pending (Saad). |
| G1 | ARCHITECTURE GATE | PASSED | 2026-11-24 | \*\*\* GATE \*\*\* Passed: every G1 item exists (Section 10.2 item 18); Saad approved moving to Stage 1 on 2026-11-24. Since then the schema also enforces DEC-05, DEC-08 and DEC-09 (migrations 0005–0006). [Intended Use v1](regulatory/intended_use_v1.md); tenancy and retention schema ([design](data-governance/schema_design.md), migrations 0.19); [source and licence register](data-governance/source_licence_register.md); [threat model](security/threat_model.md). Passes only after review. |
| 1.x | Auth, MFA, sessions, authz + RLS, consent, DSR, retention, AQ ingestion | DONE | 2026-11-24 | [ADR-003](adr/ADR-003-authentication-and-sessions.md); migration 0007 (auth tables, consent documents); sign-in (phone OTP, email/password), refresh rotation with reuse detection, device revocation, TOTP MFA, rate limits; authorization layer (clinic-role + MFA guard, audit writer, share and caregiver-link revocation endpoints, audited clinician patient list) and the ADR-001 import-rule check; consent API (published versioned documents, grant, withdraw), data-subject requests (deletion ends access and sessions at once), retention job skeleton (holds every class pending review).; air-quality worker (`python -m app.workers.air_ingest`: mock, Open-Meteo, OpenAQ when a key is set; verified with a real Open-Meteo run). PRs #35-#39. |
| S1 | STAGE 1 COMPLETE — isolation tests pass | DONE | 2026-11-24 | Every Section 11 item 10 isolation case and every revocation test passes on PostgreSQL 16 in CI ([isolation matrix](security/isolation_matrix.md)); migrations apply from an empty database and round-trip. Open for later stages: SMS provider choice (Saad), consent texts (legal review, D14), retention values (legal and ethics), export and correction processing (reports domain). |
| 2.x | ML-1 to ML-4: licence/duplicate audit, frozen splits, lung segmentation, TB classifiers + lung-crop ablation, zone head, calibration and abstention, quality gate, photo set, external evaluation, ONNX export | IN PROGRESS | 2026-11-24 | [ADR-004](adr/ADR-004-ml-code-structure.md); `ml/xray` analysis code (manifests, pHash dedupe, frozen splits, lung-mask checks, zones, weak labels, metrics, bootstrap, DeLong, Holm, temperature scaling, operating point, abstention, quality gate, output contract) tested in CI; protocol Amendment 1; PyTorch models, datasets and loops tested in the required `ml-torch` job (#42); pipeline command `python -m xray.train.cli` (NLM download, TBX11K splits, CheXmask masks with layout self-check, segmentation train/eval/predict, classifier train/predict), protocol Amendment 2 and the [Kaggle notebook and run guide](../ml/notebooks/README.md). Training waits for Saad's Kaggle account (no GPU here). Protocol Amendment 3 (supervisor review, 2026-11-25) implemented in `engine-x-code-v0.3` with Amendment 4 (tag `paper1-protocol-v1.4`): active-TB operating point with a Learn-then-Test bound on missed TB, 5 DenseNet seeds, per-site RQ1 with a two-level bootstrap, active-TB zones, Pakistani-set checks, RQ1 power check; the notebook moves to v0.3. |
| S2 | STAGE 2 COMPLETE — Paper 1 results regenerate from frozen configs | PENDING | | |
| G2 | CLINICAL LOGIC GATE — rule table signed | PENDING | | \*\*\* GATE \*\*\* |
| 3.x | Mobile MVP: Lung Check research view, Engine V profile, personalised planner, rule engine, templates, safety library S1–S51 | IN PROGRESS | 2026-11-28 | Started early, while Engine X trains on Kaggle (Section 10: safe generic work continues while gates are pending). Engine A exposure index `exposure-pm25-v1` built as a pure engine with the spec's full test list ([spec](clinical/engine_a_exposure_index_spec.md)). Option comparison `planner-options-v1` (later, shorter, lighter, stay in; certainty at most "limited") added; Hourly forecast storage (`air_ingest --forecast`) and the planner endpoint `POST /api/v1/planner/compare` added (nearest point within 10 km, location rounded and never stored); App: languages (en-PK, ur-PK right-to-left, ur-Latn-PK; Urdu marked draft until reviewed), welcome, the 18+ check (S23, also enforced by the API) and the offline emergency screen with the Rescue 1122 call button (guidance text pending G2); then phone sign-in (birth year sent at sign-up; refresh token only in SecureStore, access token in memory), the consent flow (terms required, research and session location optional, in the person's language) and the Smog Planner screen (city or rounded location, approximate-location permission only, every option shown with certainty, reasons and limitations, nothing highlighted or called safe). Then the lung profile (self-reported TB history; on TB treatment the care-and-referral notice comes first, REF-001) and the peak-flow log (idempotent by client event ID, ordered by measured time, % of personal best when a clinician set one; no zones until the action plan exists), with a home menu. The symptom log waits for the clinician-written questions and scale (G2). Then the Track B gates: `SANDBOX_MODE`, `RESEARCH_LAB_ENABLED`, `TB_FEATURE_ENABLED` (the last two refuse to start without a sandbox; production is never a sandbox), `GET /features`, and the Research Lab shell shown only with a sandbox build and server; Lung Check stays closed until the upload pipeline and the released model exist (after ML-2 to ML-4). Clinical rules stay `PENDING_CLINICIAN_REVIEW` until G2 (S47 banner). |
| S3 | STAGE 3 COMPLETE | PENDING | | |
| 4.x | Paper 1 draft (CLAIM 2024), Paper 2 replay evaluation, figures (Engine C removed, DEC-17) | PENDING | | Paper 2 evaluation per DEC-14 (revised): forecast-at-advice-time scoring, adherence 100/31/10%, advice-burden co-primary with a non-inferiority margin set first, blinded ratings of at least 100 advice instances per arm. Comprehension pass rules coded in `ml/studies/comprehension.py`. |
| 3.E | Engine E: PLCOm2012noRace + Bach with applicability layer, verified against published examples | PENDING | | |
| 4.T | Engine T: Study 6 protocol and data dictionary reviewed by the pulmonologist | PENDING | | |
| F.x | Engine F (stretch, cut rule): LUNA16 false-positive reduction, LUNA25 malignancy, model card | PENDING | | |
| S4 | STAGE 4 COMPLETE — Paper 1 draft reviewed by the supervisor | PENDING | | |
| G4 | EXPO GATE | PENDING | | \*\*\* GATE \*\*\* |
| S5 | FYP / EXPO DEMO | PENDING | | \*\*\* MILESTONE \*\*\* |
| G5 | ALPHA GATE — security checklist, restore test, tabletop | PENDING | | \*\*\* GATE \*\*\* |
| S6 | SECURITY/USABILITY ALPHA COMPLETE | PENDING | | |
| G3 | HUMAN RESEARCH GATE — IRB/NBC approvals | PENDING | | \*\*\* GATE \*\*\* |
| G6 | CLINICAL VALIDATION GATE — Study 3 threshold met | PENDING | | \*\*\* GATE \*\*\* |
| 8.x | DRAP outcome, company/NTN, Apple org account, legal, billing, pen test, store declarations | PENDING | | |
| S9 | CLINIC PILOT COMPLETE (8–10 weeks) | PENDING | | |
| G7 | COMMERCIAL TRACK A GATE — written GO decision | PENDING | | \*\*\* GATE \*\*\* |
| S10 | COMMERCIAL LAUNCH (Track A) | PENDING | | \*\*\* MILESTONE \*\*\* |
| G8 | TB RESEARCH GATE | PENDING | | \*\*\* GATE \*\*\* |
| S11 | Study 1 feasibility + main study; Study 2 | PENDING | | |
| G9 | TB CLINICAL GATE — validation + DRAP | PENDING | | \*\*\* GATE \*\*\* |
| S12 | TB MODULE RELEASED TO CLINICS | PENDING | | \*\*\* MILESTONE \*\*\* |
