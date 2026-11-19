# LungGuard AI — Intended Use v1 (Track A)

| Version 1 · 19 November 2026 | Track A only; attachment to the DRAP/MDB classification request. |
| --- | --- |
| Regulatory status | **Undetermined — pending a written DRAP/MDB response.** This document makes no claim that the software is or is not a medical device. |
| Clinical values | Every threshold stays pending until the partner pulmonologist sets and signs it. |

## 1. Intended purpose

LungGuard helps adults with chronic respiratory conditions compare options for outdoor
activity during air pollution episodes. It combines outdoor air-quality information with the
person's own respiratory history, symptoms and peak flow, and helps them follow the action plan
written by their own clinician.

## 2. Intended users and environment

- Adults aged 18 or over with asthma or other chronic respiratory conditions, including people
  who have had tuberculosis (TB), in Punjab, Pakistan (Lahore, Faisalabad, Multan and Bahawalpur
  first).
- Adult caregivers, who see only the alerts and status the patient chooses to share.
- Clinicians, who see reports only for patients who share them with their clinic, and who enter
  the patient's personal best peak flow and action plan.
- Used on a personal smartphone (Android or iOS), at home and outdoors, in Urdu, Roman Urdu or
  English. The emergency screen works without a network connection.

## 3. Inputs

1. Measured and forecast outdoor air quality (PM2.5 and other pollutants), each value with its
   source, licence, time and distance.
2. A planned outdoor activity: start time, duration, intensity (rest, light, moderate, vigorous)
   and location rounded to about 100 m.
3. Patient-entered TB history (never, on treatment, treated under 2 years ago, treated 2 or more
   years ago, unknown; self-reported or clinician-confirmed) and diagnosed chronic lung conditions.
4. Answers to LungGuard's own clinician-written symptom questions, and peak flow readings as a
   percentage of the clinician-set personal best.
5. The clinician's action plan and treatment regimen.

## 4. Outputs

1. A comparison of outdoor options (go now, later, shorter, lighter or stay in) using a relative
   ambient exposure index (PM2.5 × time × a documented activity weight, in µg·h/m³ × a
   dimensionless weight), not an inhaled amount.
2. A vulnerability tier (0–3) from history, symptoms and peak flow only, with the inputs that set
   it. Track A uses no X-ray input.
3. A reliability state on every result (high, moderate, limited or abstain). With stale, missing
   or conflicting air data, reliability is lowered or the app abstains and shows general
   precautions.
4. The clinician's own action-plan zone text; an emergency screen with fixed clinician-approved
   text and a Rescue 1122 call button; a 30-day report the person can give to their doctor.

## 5. How decisions are made

- A versioned, clinician-signed rule table decides every recommendation; each result records its
  rule IDs, rule-table version and certainty state. Emergency rules run first, offline.
- Emergency, red-zone, medication and action-plan messages are fixed clinician-approved Urdu and
  English templates. A language model may only rephrase other approved text, checked against its
  template. Reliever logic follows the clinician's plan for that person's regimen.

## 6. Permitted claims

"Helps you compare options", "estimated exposure index", "based on your doctor's plan",
"see a doctor".

## 7. What LungGuard does not do, and exclusions

- It does not provide a diagnosis of any disease, and gives no cancer assessment and no
  "percentage" score of lung condition.
- It does not start, stop or change medicines, and gives no doses.
- It does not measure the air a person actually breathes; station and forecast values are not
  personal measurements.
- It does not replace the person's clinician or emergency services, and it does not analyse chest
  X-rays (a separate research module, Track B, not part of this Intended Use).
- People under 18 are excluded; sign-up is blocked.
