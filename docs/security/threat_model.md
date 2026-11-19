# Threat model

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.11 (Section 10.2, Day 7; gate G1) |
| Method | STRIDE per data flow; each threat mapped to a plan control and to the test that proves it |
| Flows | DF-01 to DF-23 in the [privacy data map](../data-governance/privacy_data_map.md) |
| Review | Updated whenever a flow, processor or trust boundary changes; reviewed in full before G5 (alpha) |

STRIDE: **S** spoofing, **T** tampering, **R** repudiation, **I** information disclosure,
**D** denial of service, **E** elevation of privilege.

## 1. Assets and trust boundaries

- **Assets:** health data (H), location (L), identity (I), tokens and keys (T), medical images,
  clinical rule tables and templates, model artefacts, audit log.
- **Boundaries:** (B1) phone ↔ API over the internet; (B2) API ↔ main database and R2; (B3) API ↔
  third-party processors; (B4) API ↔ TB research service and research database; (B5) developer
  and CI ↔ production; (B6) mobile build and OTA update ↔ users' phones.

## 2. Threats and controls

| ID | STRIDE | Threat | Flows | Control (plan reference) | Proved by |
| --- | --- | --- | --- | --- | --- |
| T01 | I, E | A user reads another user's records by changing an ID | DF-03–DF-08 | Deny-by-default grants and shares; forced RLS as a second layer (§11 item 9) | Isolation suite: cross-user (§11 item 10) |
| T02 | E | A clinician reads a patient without an active share, or at the wrong clinic | DF-15 | Share + membership checks; RLS clinician policies (schema design §4) | S15; isolation suite |
| T03 | I | A revoked caregiver or clinic keeps access, or still receives alerts | DF-14, DF-15, DF-13 | One-transaction revocation; cache dropped after commit; alerts cancelled; reports refused after `revoked_at` (§7; schema design F2–F4) | S16, S36, S40; schema design test 4 |
| T04 | S | Account takeover by guessing OTPs | DF-01 | Single-use OTP valid 5 minutes; rate limits on auth (§11 items 5, 8) | Auth tests: expiry, reuse, rate limit |
| T05 | S, E | Stolen refresh token reused | DF-01, DF-23 | Tokens in SecureStore; refresh rotation with reuse detection; user can revoke devices (§11 items 7, 25) | Expired-session and reuse-detection tests |
| T06 | E | A privileged account is misused | All | MFA for privileged grants; `platform_admin` cannot read identifiable health data; no break-glass in v1; audit; quarterly access review (§7; §11 items 6, 11, 12) | Authz tests for each grant; review log |
| T07 | I | Health data leaks into logs or Sentry | DF-17, DF-18 | Log field allowlist; Sentry scrubbing (§15.4; §11 item 24) | Log and Sentry scrubbing tests with health-like fixtures |
| T08 | I, T | The LLM receives identifiable data, or its output changes meaning | DF-09 | Minimised structured input; semantic validator; templates for critical text (§5.5; §11 item 19) | S12, S33; validator test set |
| T09 | I | Health details shown on a lock screen, or seen by push, SMS or email providers | DF-10, DF-11, DF-12 | **P:** generic notification text; health reports never e-mailed | Payload test: no health terms in push, SMS or email bodies |
| T10 | I | Location re-identifies a person | DF-06, DF-07 | Rounded to about 100 m; location retention class; providers never receive user coordinates (§11 item 15; data map P1, P2) | Rounding test; adapter test asserting no user coordinates leave the server |
| T11 | I | An X-ray carries a name, ID or DICOM identifiers into storage | DF-16 | On-device crop/blur warning; EXIF and DICOM stripping; second PHI scan; quarantine (§11 item 14) | S39, S50 |
| T12 | T, D | A malicious upload (malware, oversized or disguised file) | DF-16 | Type sniffing; size limits; malware scan; rate limits on uploads (§11 items 8, 13, 14) | Upload tests with bad types and sizes |
| T13 | I | The research store is breached or linked back to app users | DF-16, DF-22 | Separate research database (schema design SD-1); no link to production users; de-identification script reviewed and tested (§11 item 18) | Research DB role test: `lungguard_api` cannot connect |
| T14 | I | Secrets committed to the repository | B5 | gitleaks in CI on full history; secrets inventory with rotation (§11 item 4) | `secret-scan` CI check (live since Step 0.2) |
| T15 | T | A compromised dependency or CI action | B5 | Pinned action SHAs; lockfiles; pip-audit, npm audit, SBOM, Dependabot (§11 item 21) | CI quality gate (§15.4) |
| T16 | T, R | A recommendation is altered, or cannot be explained later | DF-08 | Versioned snapshot: inputs by hash, rule IDs, rule-table version, model version, certainty (Architectural Law 4) | Snapshot reproducibility test |
| T17 | T | Offline data on a lost phone is read or altered | DF-04, DF-23 | Encrypted outbox (SQLCipher); server keeps the first write per `client_event_id` (§15.4) | S24; outbox tests |
| T18 | E, I | The server or database is compromised | B2 | Hardening (SSH keys, no root, firewall, fail2ban); Postgres and Redis not internet-exposed; encrypted volumes; field-level encryption for highest-risk fields (§11 items 2, 3, 22) | Hardening checklist; port scan before G5 |
| T19 | I | Backups leak | DF-19 | Encrypted with a separate key; monthly restore test (§11 items 2, 23) | Restore test log |
| T20 | S | Fake payment notifications | DF-21 | Webhook signature verification; server-side receipt checks (§11 item 20) | Webhook tests with bad signatures |
| T21 | T | An OTA update changes clinical text or logic | B6 | OTA limited to non-clinical UI; CI fails an OTA bundle touching clinical paths (§15.2 item 4) | CI path check |
| T22 | D | The emergency screen fails when the network or API is down | DF-23 | Emergency flow runs offline from bundled templates; restored after app restart (S1a, S34) | S1a, S34 on the reference phone |
| T23 | T | Bad air data (unit change, impossible values, stale data) produces unsafe advice | DF-07, DF-08 | Versioned ingestion validator; certainty lowered or abstain (S8, S27, S28, S35) | S8, S27, S28, S35 |
| T24 | T, E | A clinician writes to the wrong patient | DF-05 | Identity and share status shown before any write; explicit confirmation; audit (S25) | S25 |
| T25 | I | A TLS-terminating proxy sees health traffic | B1, B3 | TLS 1.2+ and HSTS (§11 item 1); **P:** API hostnames DNS-only in Cloudflare | Configuration check before G5 |
| T26 | I | A processor's terms allow wider use of our data | B3 | Data-processing terms reviewed for Gemini, Sentry, SMS, email, push and hosting (§11 item 26) | Vendor review record |
| T27 | R | A sensitive action cannot be attributed | All | Append-only audit log: who, what, when, why (§7; §11 item 12) | Audit tests; runtime role cannot UPDATE or DELETE `audit_logs` |
| T28 | E | Research Lab or X-ray-derived output reaches a real user | DF-16 | `RESEARCH_LAB_ENABLED`, `TB_FEATURE_ENABLED` and `SANDBOX_MODE`; database sandbox CHECKs (S48, S58; schema design F1) | S48, S58 |
| T29 | S, T | A share or caregiver link is created on a consent that belongs to someone else, or a withdrawn consent is reused | DF-02, DF-14, DF-15 | Consent-ownership composite foreign keys; service checks `granted = true` and `withdrawn_at IS NULL`; versioned, timestamped consents (§4.3; §8) | Consent-ownership and withdrawn-consent tests |
| T30 | S, I | An export link is intercepted, or someone else requests deletion or export | DF-20 | Identity re-checked for each request; short-lived signed export URL; audit entry; deletion only through the retention job (§11 items 12, 17) | Data-subject-request tests: wrong user, expired link |

## 3. Residual risks and open items

1. **SMS provider** is not selected yet (Stage 1). Its data terms and the SMS content rule (P)
   are reviewed when it is chosen.
2. **Proposed controls (P)** in the data map need Saad's confirmation: device-side location
   rounding, region-only air queries, generic notification text, no e-mailed reports, and
   DNS-only API hostnames.
3. **Incident response plan and breach tabletop** are required before the alpha (§11 item 28).
4. A **penetration test or OWASP MASVS + ASVS level 2 assessment** using MASTG test cases is
   required before commercial launch (§11 item 29).
