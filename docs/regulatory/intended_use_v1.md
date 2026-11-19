# LungGuard AI — Intended Use v1 (Track A)

| Field | Value |
| --- | --- |
| Document | Intended Use, version 1 |
| Date | 2026-11-19 |
| Scope | Track A only (Master Plan v2.1.1, Section 2.1) |
| Purpose of this document | Attachment to the written classification request to DRAP/MDB |
| Regulatory status | **Undetermined — pending a written DRAP/MDB response.** This document makes no claim that the software is or is not a medical device. |
| Clinical values | All thresholds are `PENDING_CLINICIAN_REVIEW` until the partner pulmonologist signs them |

## 1. Intended purpose

LungGuard helps adults with chronic respiratory conditions compare options for outdoor
activity during air pollution episodes. It combines outdoor air-quality information with the
person's own respiratory history, symptoms and peak flow, and helps them follow the action plan
written by their own clinician.

## 2. Intended users

- Adults aged 18 or over with asthma or other chronic respiratory conditions, including people
  who have had tuberculosis (TB), in Punjab, Pakistan (Lahore, Faisalabad, Multan and Bahawalpur
  first).
- Adult caregivers, who see only the alerts and status the patient chooses to share.
- Clinicians at respiratory clinics, who see reports only for patients who have shared them with
  that clinic, and who enter the patient's personal best peak flow and action plan.

## 3. Use environment

A personal smartphone (Android or iOS), at home and outdoors, in Urdu, Roman Urdu or English.
The emergency screen works without a network connection.

## 4. Inputs

1. Measured and forecast outdoor air quality (PM2.5 and other pollutants), each value stored with
   its source, licence, time and distance from the user.
2. A planned outdoor activity: start time, duration and intensity (rest, light, moderate,
   vigorous), with location rounded to about 100 m.
3. Patient-entered history: TB history (never, on treatment, treated under 2 years ago, treated
   2 or more years ago, unknown) and whether it is self-reported or clinician-confirmed; diagnosed
   chronic lung conditions.
4. Answers to LungGuard's own clinician-written symptom questions.
5. Peak flow readings, as a percentage of the clinician-set personal best.
6. The clinician's action plan and treatment regimen, entered by or with the clinician.

## 5. Outputs

1. Air-quality information with its source, licence, time and distance.
2. A comparison of outdoor options (go now, later, shorter, lighter or stay in) using a relative
   ambient exposure index: PM2.5 concentration × time × a documented activity weight, in
   µg·h/m³ × a dimensionless weight. It is a comparison between options, not an inhaled amount.
3. A vulnerability tier (0–3) built from history, symptoms and peak flow only, with the inputs
   that set it and a reliability state. Track A uses no X-ray input.
4. A reliability state on every result: high, moderate, limited or abstain. When air data are
   stale, missing or conflicting, reliability is lowered or the app abstains and shows general
   precautions.
5. The clinician's own action-plan zone text, shown when peak flow or symptoms place the person in
   that zone.
6. An emergency screen with fixed clinician-approved text and a Rescue 1122 call button.
7. A 30-day report that the person can give to their doctor.

## 6. How decisions are made

- A versioned, clinician-signed rule table decides every recommendation. Each result records the
  rule IDs, rule-table version and certainty state, so it can be reproduced.
- Emergency rules run first, use fixed templates and need no network or language model.
- Emergency, red-zone, medication and action-plan messages are fixed clinician-approved Urdu and
  English templates. A language model may only rephrase other approved, non-critical text, and
  every rephrasing is checked against its template; if a check fails, the template is shown.
- Reliever-use logic follows the clinician's plan for that person's regimen. With no plan, the app
  advises arranging a review when symptoms or reliever needs increase.

## 7. Permitted claims

"Helps you compare options", "estimated exposure index", "based on your doctor's plan",
"see a doctor".

## 8. What LungGuard does not do

- It does not provide a diagnosis of any disease.
- It does not start, stop or change medicines, and gives no doses.
- It does not measure the air a person actually breathes; station and forecast values are not
  personal measurements.
- It gives no cancer assessment and no "percentage" score of lung condition.
- It does not replace the person's clinician or emergency services.
- It does not analyse chest X-rays. X-ray analysis is a separate research module (Track B) and is
  not part of this Intended Use.

## 9. Exclusions

- People under 18. Sign-up is blocked.
- Anyone needing urgent help should call Rescue 1122. The emergency screen shows this first.
