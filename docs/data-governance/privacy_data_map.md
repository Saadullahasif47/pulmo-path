# Privacy data map

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.11 (Section 10.2, Day 7; gate G1) |
| Scope | Every flow of health or location data: phone → API → database / R2 → Gemini, Sentry, email, SMS, push, PDF, and the research store |
| Companion | [Threat model](../security/threat_model.md) (threats and controls for these flows) |
| Status | Design. Each flow is verified when its feature is built. Controls marked **P** were confirmed by Saad on 2026-11-24 ([DEC-06](../decisions/decision_log.md)) |

Data classes: **H** health (TB history, conditions, symptoms, peak flow, action plan, tier,
X-ray-derived values), **L** location, **I** identity (phone, email, name on images), **T**
tokens and secrets, **O** operational (request IDs, timings, versions).

## 1. Flows

| ID | Flow | Data | Path | Stored where (retention class) | Key controls |
| --- | --- | --- | --- | --- | --- |
| DF-01 | Sign-up and login | I, T | Phone → API → SMS provider (OTP) / Resend (email) | `users`, `device_sessions` | 18+ check (S23); Argon2id; single-use OTP, 5 min; refresh rotation with reuse detection (§11 items 5, 7) |
| DF-02 | Consents | I, O | Phone → API → DB | `consents` (`audit`) | Separate consent per purpose, versioned and timestamped (§4.3) |
| DF-03 | Profile and lung history | H | Phone → API → DB | `respiratory_profiles`, `lung_profiles` (`health_profile`) | Owner RLS; clinician read only with an active share (§8, schema design §4) |
| DF-04 | Symptom and peak-flow logs | H | Phone (encrypted outbox) → API → DB | `symptom_logs`, `peak_flow_logs` (`health_log`) | SQLCipher outbox, key in SecureStore; `client_event_id` dedupe (S24) |
| DF-05 | Clinician sets action plan / personal best | H | Clinician → API → DB | `action_plans` (`clinical_plan`), `respiratory_profiles` | Membership + active share with permission; identity shown before write; audit entry (S25) |
| DF-06 | Planned activity and outdoor session | L, H | Phone → API → DB | `outdoor_plans`, `outdoor_sessions` (`location`) | **P:** rounded to about 100 m on the phone before sending; the API rounds again (§11 item 15). The Smog Planner comparison (`POST /api/v1/planner/compare`) rounds to 3 decimals, uses the point once to find the nearest forecast and stores nothing |
| DF-07 | Air-quality ingestion | none (no user data) | Worker → OpenAQ / Open-Meteo / Punjab EPA | `aq_*` tables, `data_sources` | **P:** providers are queried by station or region on a schedule, never with a user's coordinates |
| DF-08 | Recommendation | H, L | API (rule engine, Engines A, B, V) → DB | `recommendations` (`recommendation`) | Minimal snapshot by reference and hash; high-risk payload encrypted (`inputs_encrypted`) (Architectural Law 4) |
| DF-09 | Explanation rephrasing | Minimised H | API → Gemini | Not stored by LungGuard beyond the validated text | Structured object only: no names, phone numbers, exact locations or free text (§11 item 19); never for emergency, red-zone, medication or action-plan text (§5.5) |
| DF-10 | Push notification | **P:** none in content | API → Expo Push → FCM / APNs → phone | `alerts` (`health_log`) | **P:** generic text ("You have a new LungGuard update"); details only inside the app after unlock |
| DF-11 | SMS (OTP, optional caregiver alert) | I; **P:** no H | API → SMS provider → phone | `alerts` | OTP only, or generic alert text (**P**) |
| DF-12 | Email | I | API → Resend → inbox | — | Account messages only. **P:** health reports are never e-mailed as attachments |
| DF-13 | Doctor report (30-day PDF) | H | Worker (WeasyPrint) → R2 → signed URL → phone | R2 prod bucket | Signed URLs valid 5 minutes (§11 item 14); refused after a share is revoked (S36) |
| DF-14 | Caregiver alert | Limited H | API → caregiver via push / SMS / in-app | `alerts` | Only what the patient shared; cancelled in the revocation transaction (S16, S40) |
| DF-15 | Clinician views a report | H | Clinic → API → DB / R2 | — | Active share + membership; every access audited (§7, §11 item 12) |
| DF-16 | X-ray upload (Track B, sandbox only) | H, I (if visible on film) | Phone (crop/blur, EXIF stripped) → API research gateway → TB service → R2 research bucket; results in research DB | R2 research; research DB (`research`) | Feature flags off outside sandbox (S48, S58); type sniffing, size limit, malware scan, DICOM tag strip, second PHI scan, quarantine (S39, S50; §11 item 14). Built 2026-11-28 (`POST /api/v1/research/xray-uploads`): 404 unless both research flags are on in a sandbox; needs the X-ray processing consent; type sniffed from bytes, 10 MB and 40 MP limits, full decode, EXIF-upright grayscale PNG from pixels only (all metadata dropped), AES-256-GCM per file bound to a random ID; R2, malware and burnt-in-text scans still to come |
| DF-17 | Error monitoring | O; risk of H, T in payloads | Phone / API → Sentry | Sentry | Scrubbing of health fields and tokens (§11 item 24); no health data in breadcrumbs |
| DF-18 | Logs and uptime | O | API → structured logs; Uptime Kuma → health endpoint | Server logs | Allowed log fields only; never symptoms, records, phone numbers, tokens or precise coordinates (§15.4) |
| DF-19 | Backups | All main-DB data, encrypted | DB → encrypted backup → storage | Backup store | Separate backup key; monthly restore test (§11 items 2, 23) |
| DF-20 | Export and deletion requests | H, L, I | Phone → API → export file / retention job | `data_subject_requests` | Identity checked; export by short-lived signed URL; deletion via the retention schedule (§11 item 17) |
| DF-21 | Store and clinic payments (Stage 8) | I, billing | Google Play / App Store / Safepay ↔ API | `subscriptions` (`financial`) | Server-side verification; webhook signatures verified (§11 item 20); no health data sent |
| DF-22 | Model training | Public datasets only | Research store → RunPod (prepaid) or Kaggle/Colab | Research store | Patient data never goes to a free notebook (§10.4); research data never in production (§4.3) |
| DF-23 | On-device storage | H, T | Phone | SecureStore (tokens); encrypted local DB; bundled templates | No health data in device logs; certificate pinning in release builds (§11 item 25) |

## 2. What each processor sees

| Processor | Purpose | Sees | Never sees (by design) |
| --- | --- | --- | --- |
| Hetzner (+ Coolify) | Hosting | Encrypted volumes; the running service | Not applicable: host, protected by encryption at rest and hardening (§11 items 2, 22) |
| Cloudflare R2 | X-rays, PDFs, backups | Encrypted objects, object keys | Plain content (server-side encryption; image keys encrypted in the app layer, §11 item 3) |
| Cloudflare DNS | Name resolution | Hostnames | API traffic. **P:** API hostnames are DNS-only, not proxied, so Cloudflare does not terminate TLS for health traffic |
| Google Gemini | Non-critical rephrasing | Minimised structured object, template ID, language | Names, phone numbers, exact location, free text, emergency or medication text |
| Expo Push, FCM, APNs | Notifications | Device token; **P:** generic text | Health details |
| SMS provider (to be selected, Stage 1) | OTP; optional alerts | Phone number, OTP; **P:** generic alert text | Health details |
| Resend | Email | Email address, account messages | Health reports |
| Sentry | Errors | Scrubbed stack traces, release and request metadata | Health fields, tokens |
| OpenAQ, Open-Meteo, Punjab EPA | Air data | LungGuard server's requests by station or region | Any user's location or identity |
| RunPod, Kaggle, Colab | Training | Public research datasets | Patient data |
| GitHub | Code, CI | Source code, public licence snapshots | Any user or patient data |
| Google Play, Apple, Safepay (Stage 8) | Billing | Purchase records | Health data |

Every processor's data-processing terms are reviewed before the alpha (§11 item 26).

## 3. Controls marked P (confirmed 2026-11-24, DEC-06)

1. Round location on the phone before sending (DF-06). About 100 m does not change air-quality
   values, which come from stations and model grids kilometres apart.
2. Query air-quality providers by station or region only (DF-07).
3. Generic push and SMS text, details only in the app (DF-10, DF-11). Notifications still arrive
   while the app is closed. An air-quality alert may state the smog level and general advice, but
   never the user's condition or health values.
4. Never e-mail health reports (DF-12).
5. API hostnames DNS-only in Cloudflare (Section 2).
