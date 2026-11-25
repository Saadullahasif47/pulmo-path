# Research outcome definitions (draft v0, before any ML)

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.21 (Section 10.2, Day 13) |
| Rule | Outcome definitions are written before modelling; primary and secondary outcomes are separate and combined only if clinically justified and pre-specified (Section 4.4 item 3) |
| Status | Decided on 2026-11-24 under Saad's delegation; **revised by the supervisor on 2026-11-25** (decision log, DEC-10 to DEC-22). Paper 1 is frozen in [protocol v1](paper1_protocol_v1.md) with Amendment 3 (tag `paper1-protocol-v1.3`), which governs where this page is shorter |
| Reporting | Paper 1: CLAIM 2024, with TRIPOD+AI items where they apply |

## 1. Paper 1: Engine X (quality-gated TB screening and six-zone involvement)

### 1.1 Data and splits (fixed by the plan, Section 5.4)

- **TBX11K:** only the 8,400 labelled trainval images (official training and validation sets);
  the internal test set is carved from the official validation set (test labels are hidden).
  Images under `imgs/extra/` and any image duplicating a Shenzhen or Montgomery image are never
  used.
- **External sets:** Shenzhen and Montgomery (primary), the Pakistani TB set (secondary, reported
  separately), LungGuard-Photo and, optionally, CheXphoto. Each is run **once**, after the
  protocol is frozen.
- **Splits are by patient,** never by image row, wherever patient identity is available
  (Section 4.4 item 2). TBX11K has no patient identifiers, so its splits are by image. Duplicates
  across sets are removed by perceptual hash before the splits are frozen.
- **Seeds are fixed;** split manifests are hashed into the model manifest (Section 5.6).

### 1.2 Reference standard

| Dataset | Label used as reference |
| --- | --- |
| TBX11K | Image-level class (healthy, sick but not TB, active TB, inactive TB) and TB bounding boxes. TBX11K calls inactive TB "latent"; it means healed lesions, not latent TB infection |
| Shenzhen, Montgomery | TB or normal, as published by NLM |
| Pakistani TB set | TB or normal as published; the label source and reference standard are undocumented (dependency register D5, DEC-22) |
| LungGuard-Photo | Label of the source image that was photographed |
| LungGuard-Zone (Study 4) | Radiologist's six-zone labels |

**D-1, decided (DEC-10, revised 2026-11-25):** RQ1 positive = active or inactive TB; negative =
healthy plus sick-but-not-TB. Key secondary: active TB against all negatives, inactive-only images
left out. Every clinical operating-point claim uses the active-TB definition. Internal metrics are
also reported with healthy-only negatives.

### 1.3 Outcomes by research question

| RQ | Outcome | Measure |
| --- | --- | --- |
| RQ1 | Lung crop vs full image on external data | **Primary:** paired AUROC difference (crop minus full), DenseNet-121, 5 seeds, per site on Shenzhen and Montgomery and combined by fixed-effect inverse-variance weighting; 95% CI from a two-level bootstrap (seeds and images). Secondary: the difference-in-differences of the internal-to-external drop |
| RQ2 | Degradation from digital image to phone photograph, and how much the quality gate and recalibration recover | AUROC and ECE on LungGuard-Photo vs its digital sources, with the gate and recalibration off and on |
| RQ3 | Agreement of the six-zone estimate with the radiologist | Per-zone Cohen's kappa with bootstrap CIs, PABAK and prevalence per zone (at least 150 images, read blind); mean absolute error of the involved-zone count (0–6) |
| RQ4 | Whether selective prediction keeps the missed-TB rate bounded across sites | False-negative rate among answered TB cases per site at the frozen band; risk–coverage curve and AURC |

**D-2, decided (DEC-11, replaced by the supervisor on 2026-11-25):** RQ1 is the only confirmatory
question, with the estimand above. RQ2-RQ4 are secondary, Holm-adjusted within each RQ family, or
exploratory. EfficientNet-B0 and MobileNetV3 are exploratory.

### 1.4 Metrics (Section 5.4, evaluation protocol item 2)

- AUROC with 95% bootstrap confidence intervals (resampled by patient where patient identity is
  available).
- Sensitivity at 70% specificity and specificity at 90% sensitivity, compared descriptively with
  the WHO 2014 target product profile for a community-based triage test (sensitivity above 90%,
  specificity above 70%). This is not WHO approval, and the profile's bacteriological reference
  standard is not used. Meeting a benchmark is not clinical validation or DRAP authorization.
- Calibration: expected calibration error (ECE) and Brier score.
- Selective prediction: false-negative rate among answered TB cases, overall error among answered
  cases, sensitivity counting referrals as positive, specificity, referral rate, risk–coverage
  curve and AURC.
- Zones: per-zone AUROC, Cohen's kappa and PABAK against the radiologist, mean absolute error of
  the count.

### 1.5 Fixed definitions

- **Weak zone label:** a zone is involved when **active-TB boxes intersected with the lung mask**
  cover at least **10%** of the zone's mask area, with sensitivity analyses at 5, 20, 30 and 50%.
  Inactive-TB boxes are a separate channel.
- **Zones:** each lung mask is split into upper, middle and lower thirds of its height (RU, RM, RL,
  LU, LM, LL), the Timika convention.
- **Decision states:** screen-positive (research), screen-negative (research), abstain (refer for
  confirmatory testing), rejected for quality.
- **Quality gate and abstention thresholds** are set on validation or calibration data and frozen
  in the protocol, never tuned on an external set. Site-recalibrated results are a secondary
  analysis only.

**D-3, decided (DEC-12, revised 2026-11-25):** threshold at 90% sensitivity for active TB; the
abstention band keeps the false-negative rate among answered TB cases at most 10% (one-sided 95%
upper bound, Learn-then-Test) with coverage at least 50%.
**D-4, decided (DEC-13, revised 2026-11-25):** the 10% rule above, checked on a 40-image
radiologist pilot disjoint from the RQ3 test set.

### 1.6 Shortcut audit (Section 5.4, item 4)

- A probe that predicts the source dataset from the embeddings, for full images and lung crops;
  outcome: probe accuracy.
- A lungs-masked-out test; outcome: screening AUROC with the lungs removed. A model that still
  "finds TB" without the lungs is using shortcuts.
- For the Pakistani set (DEC-22): a probe on border and intensity features only (AUROC
  reported), and every result with and without border cropping.

## 2. Paper 2: smog guidance replay evaluation (Section 5.1 item 7)

Replay on real historical Punjab smog days (Step 0.15 dataset), comparing:
A = AQI category only; B = AQI with generic vulnerable-group advice; C = rules without
uncertainty; D = rules with uncertainty; E = profile-personalised rules with uncertainty.
Advice is computed from the forecast available at advice time and scored against the
best-available observed concentrations.

| Outcome | Draft operational definition |
| --- | --- |
| **Primary:** exposure-proxy difference | Arm E minus arm A in the estimated exposure proxy per person-day (exposure index `exposure-pm25-v1`), under adherence scenarios of 100%, 31% and 10% |
| **Co-primary:** advice burden | Activity-hours advised away, and the share of days with "stay indoors" advice; arm E must be non-inferior to arm A within a margin set before the replay |
| Abstention correctness | Share of scenarios where the arm abstains exactly when the data are stale, missing or conflicting under the pre-set rules |
| Recommendation stability | Share of recommendations unchanged when inputs vary within the measurement-error ranges (station distance, forecast error, indoor/outdoor assumptions, activity-weight range) |
| Data-freshness error | Share of recommendations made on data older than the staleness limit (target: none) |
| Appropriateness | Blinded pulmonologist rating (5-point) of a stratified random sample of at least 100 advice instances per arm |
| Comprehension | From the ethics-approved comprehension test only |

These outcomes never include "fewer asthma attacks" (Section 5.1 item 7).

**D-5, decided (DEC-14, revised 2026-11-25):** the outcomes above.
**D-6, decided (DEC-15, revised 2026-11-25):** all 828 city-days, 1 November to 31 January of
2023-24, 2024-25 and 2025-26, for Lahore, Faisalabad and Multan. The exposure input is the CAMS
global forecast archive via Open-Meteo (0.4 degrees, 3-hourly, labelled model data). Days are
stratified by US AQI PM2.5 categories (9 / 35.5 / 55.5 / 125.5 / 225.5 µg/m³), WHO 2021 interim
targets (75 / 50 / 37.5 / 25 µg/m³) and season-city terciles; the Punjab 35 µg/m³ standard is
reported only as the share of exceedance days. Where ground data exist, CAMS bias and rank
agreement are reported per city-season and the primary analysis is repeated on bias-corrected
series.

## 3. Engine C: removed from the FYP

The supervisor removed the optional Engine C on 2026-11-25 (DEC-17). Paper 2 instead reports an
AAMOS-00 feasibility check ([report](../risk/aamos00_audit.md)), labels derived retrospectively
only:

- **Severe** (ATS/ERS 2009, self-reported proxy): 39 independent episodes in 8 of 22
  participants (19 if reports in consecutive weeks are merged).
- **Moderate** (at least 2 days of worse symptoms, lung function and reliever use): not counted.
  AAMOS-00 records usual symptoms and reliever puffs, not change from baseline; the pulmonologist
  defines what deterioration counts.
- **Peak-flow proxy:** peak flow below 80% of the participant's stated best on at least 2
  consecutive days (the NAEPP EPR-3 yellow zone): 37 episodes in 7 participants. The 80% cut-off
  is the published action-plan zone, pending the pulmonologist's confirmation.
- **Sample size** (Riley et al. BMJ 2020, the `pmsampsize` method; 8 predictors; anticipated
  Cox-Snell R-squared 15% of its maximum): 861 participant-days with 110 events are needed.
  AAMOS-00 has 1,583 participant-days, but only 39 independent episodes from 22 people. Model
  development is not supported.

## 4. Decisions

Decided on 2026-11-24 under Saad's delegation and revised by the supervisor on 2026-11-25; see the
[decision log](../../docs/decisions/decision_log.md) (DEC-10 to DEC-22).
