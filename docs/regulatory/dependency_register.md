# Regulatory dependency register

Master Plan v2.1.1, Step 0.6 (Section 10.2, Day 3). One row per external approval, licence or
reply the project depends on. External approvals are dependencies, not calendar dates: safe
generic work continues while they are pending, but nothing downstream of a gate starts before
that gate passes (Section 10).

**How to update.** When a request is sent, set Status to `Sent`, fill Submitted (YYYY-MM-DD) and
Response due (the date the recipient gave, otherwise blank), and add the sent copy or its
reference number under Evidence. When a reply arrives, set Status to `Answered`, `Refused` or
`Granted` and link the reply. Keep correspondence dated; personal details stay outside the
repository.

Status values: `Not started` · `Drafted` · `Sent` · `Answered` · `Granted` · `Refused`.

## Register

| # | Dependency | Step / gate | Owner | Status | Submitted | Response due | Blocks FYP? | Blocks patient study? | Blocks commercial? | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D1 | DRAP/MDB written classification of Track A and pathway for Track B | 0.4 · G7, G9 | Saad | Drafted | | | No — Track A is built as a research prototype until DRAP replies | To confirm — the letter asks whether a patient-image study also needs DRAP approval | Yes | [`drap_classification_request.md`](drap_classification_request.md) |
| D2 | Partner hospital IRB (NBC-registered) and NBC-R route | 0.5 · G3 | Saad | Drafted | | | No — public-dataset research may run before G3 | Yes | Yes | [`irb_nbc_request.md`](irb_nbc_request.md) |
| D3 | Pulmonologist as clinical co-advisor; signed rule table | 0.3 · G2 | Supervisor | Drafted | | | No — without G2 the app runs with a "placeholder rules" sandbox label (S47) | Yes | Yes | Message held by the supervisor; add the sent copy here |
| D4 | Radiologist zone labels for Study 4; time and authorship agreed in writing | 0.23 | Supervisor / Saad | Not started | | | Yes — reference for RQ3 in Paper 1; images due in week 8 (11 Jan 2027) | No | No | |
| D5 | Pakistani TB X-ray set (Mendeley): licence and label-confirmation reply from the authors | 0.24 | Saad | Drafted | | | Not stated in the plan — decide with the supervisor how a non-reply is reported | No | No | [`licence_data_requests.md`](licence_data_requests.md#6-pakistani-tb-chest-x-ray-set-authors--licence-and-labels-register-d5) |
| D6 | QualityMetric: Asthma Control Test licence terms | 0.7 | Saad | Drafted | | | No — v1 uses LungGuard's own clinician-written questions | No | No — the ACT is not used unless licensed | [`licence_data_requests.md`](licence_data_requests.md#1-qualitymetric--asthma-control-test-register-d6) |
| D7 | GINA: permission status for use as an evidence source | 0.7 | Saad | Drafted | | | No — GINA wording, tables and figures are never copied | No | No — record the permission status | [`licence_data_requests.md`](licence_data_requests.md#2-gina--use-as-an-evidence-source-register-d7) |
| D8 | EPA/EPCCD Punjab: air-quality data agreement | 0.7 | Saad | Drafted | | | No — OpenAQ and Open-Meteo are the fallback; no scraping | No | No — fallback providers exist | [`licence_data_requests.md`](licence_data_requests.md#3-epa--epccd-punjab--air-quality-data-register-d8) |
| D9 | Open-Meteo: commercial plan quote | 0.7 | Saad | Drafted | | | No — free tier in development only | No | Yes — paid plan before any commercial use | [`licence_data_requests.md`](licence_data_requests.md#4-open-meteo--commercial-plan-quote-register-d9) |
| D10 | TBX11K: licence clarification (CC BY-NC-SA 4.0; commercial use needs written permission). Optional since DEC-07 | 0.7 | Saad | Drafted | | | No — non-commercial research use | No | Yes — no commercial training without written permission | [`licence_data_requests.md`](licence_data_requests.md#5-tbx11k-authors--licence-clarification-register-d10) |
| D11 | Partner hospital data-use agreement and subject provenance for patient images (Study 5) | G8 | Saad | Not started | | | No — Study 5 is not needed for the FYP | Yes | Yes | |
| D12 | Ethics determination for alpha testers | G5 | Saad | Not started | | | No | Yes — if testers enter health data | Yes | |
| D13 | Company registration and NTN; Apple organization account | G7 | Saad | Not started | | | No | No | Yes — App Store submission and DRAP licensing need a legal entity | |
| D14 | Lawyer review of terms, privacy policy and claims (Urdu and English) | G7 | Saad | Not started | | | No | No | Yes | |
| D15 | Store declarations (Google Play Health apps; Apple medical-device status) matching the DRAP outcome | G7 | Saad | Not started | | | No | No | Yes — only after D1 is answered | |
