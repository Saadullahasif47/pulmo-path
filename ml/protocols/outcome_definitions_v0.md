# Research outcome definitions (draft v0, before any ML)

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.21 (Section 10.2, Day 13) |
| Rule | Outcome definitions are written before modelling; primary and secondary outcomes are separate and combined only if clinically justified and pre-specified (Section 4.4 item 3) |
| Status | **Decided** on 2026-11-24 under Saad's delegation (decision log DEC-10 to DEC-17); supervisor ratification pending. Paper 1 is frozen in [protocol v1](paper1_protocol_v1.md) |
| Reporting | Paper 1: CLAIM 2024, with TRIPOD+AI items where they apply. Engine C: TRIPOD+AI and PROBAST+AI |

## 1. Paper 1: Engine X (quality-gated TB screening and six-zone involvement)

### 1.1 Data and splits (fixed by the plan, Section 5.4)

- **TBX11K:** official train and validation splits; the internal test set is carved from the
  official validation set (test labels are hidden).
- **External sets:** Shenzhen, Montgomery, the Pakistani TB set, LungGuard-Photo and, optionally,
  CheXphoto. Each is run **once**, after the protocol is frozen.
- **Splits are by patient,** never by image row, wherever patient identity is available
  (Section 4.4 item 2). Duplicates across sets are removed by perceptual hash before the splits are
  frozen.
- **Seeds are fixed;** split manifests are hashed into the model manifest (Section 5.6).

### 1.2 Reference standard

| Dataset | Label used as reference |
| --- | --- |
| TBX11K | Image-level class (healthy, sick but not TB, active TB, latent TB) and TB bounding boxes |
| Shenzhen, Montgomery | TB or normal, as published by NLM |
| Pakistani TB set | TB or normal as published; how labels were confirmed is unknown (dependency register D5) and is reported as a limitation |
| LungGuard-Photo | Label of the source image that was photographed |
| LungGuard-Zone (Study 4) | Radiologist's six-zone labels |

**D-1, decided (DEC-10):** active and latent TB are positive; "sick but not TB" is negative.
Active-only is a secondary analysis.

### 1.3 Outcomes by research question

| RQ | Outcome | Measure |
| --- | --- | --- |
| RQ1 | Drop in screening performance from the internal test to each external set, lung crop vs full image | Difference in AUROC (DeLong test) between the two inputs, per external set |
| RQ2 | Degradation from digital image to phone photograph, and how much the quality gate and recalibration recover | AUROC and ECE on LungGuard-Photo vs its digital sources, with the gate and recalibration off and on |
| RQ3 | Agreement of the six-zone estimate with the radiologist | Cohen's kappa per zone; mean absolute error of the involved-zone count (0–6) |
| RQ4 | Whether selective prediction keeps error bounded across sites at a fixed coverage | Selective risk at the fixed coverage, per site; risk–coverage curve and AURC |

**D-2, decided (DEC-11):** RQ1 is primary (lung crop minus full image AUROC, DenseNet-121, pooled
external sets); the others are secondary. Each RQ has its own measure, so they are not combined.

### 1.4 Metrics (Section 5.4, evaluation protocol item 2)

- AUROC with 95% bootstrap confidence intervals (resampled by patient where patient identity is
  available).
- Sensitivity at 70% specificity and specificity at 90% sensitivity, reported against the WHO
  target product profile for a TB screening test (sensitivity above 90%, specificity above 70%).
  Meeting a benchmark is not WHO approval, clinical validation or DRAP authorization.
- Calibration: expected calibration error (ECE) and Brier score.
- Selective prediction: risk–coverage curve and AURC.
- Zones: per-zone AUROC, Cohen's kappa against the radiologist, mean absolute error of the count.

### 1.5 Fixed definitions

- **Weak zone label:** a zone is positive when a TBX11K box covers at least **10%** of it
  (protocol v1), with a sensitivity analysis over other overlap shares.
- **Zones:** each lung mask is split into upper, middle and lower thirds of its height (RU, RM, RL,
  LU, LM, LL).
- **Decision states:** screen-positive (research), screen-negative (research), abstain,
  rejected for quality.
- **Quality gate and abstention thresholds** are set on validation or calibration data and frozen
  in the protocol, never tuned on an external set.

**D-3, decided (DEC-12):** operating threshold at 90% sensitivity; abstention band with selective
error at most 10% (coverage at least 50%); also reported at 80% coverage.
**D-4, decided (DEC-13):** 5, 10, 20, 30 and 50%.

### 1.6 Shortcut audit (Section 5.4, item 4)

- A probe that predicts the source dataset from the embeddings, for full images and lung crops;
  outcome: probe accuracy.
- A lungs-masked-out test; outcome: screening AUROC with the lungs removed. A model that still
  "finds TB" without the lungs is using shortcuts.

## 2. Paper 2: smog guidance replay evaluation (Section 5.1 item 7)

Replay on real historical Punjab smog days (Step 0.15 dataset), comparing:
A = AQI category only; B = AQI with generic vulnerable-group advice; C = rules without
uncertainty; D = rules with uncertainty; E = profile-personalised rules with uncertainty.

| Outcome | Draft operational definition |
| --- | --- |
| Relative exposure-proxy reduction | For each scenario, (E_planned − E_recommended) / E_planned, using the exposure index `exposure-pm25-v1` |
| Abstention correctness | Share of scenarios where the arm abstains exactly when the data are stale, missing or conflicting under the pre-set rules |
| Recommendation stability | Share of recommendations unchanged when inputs vary within the measurement-error ranges (station distance, forecast error, indoor/outdoor assumptions, activity-weight range) |
| Data-freshness error | Share of recommendations made on data older than the staleness limit (target: none) |
| Comprehension | From the ethics-approved comprehension test only |

These outcomes never include "fewer asthma attacks" (Section 5.1 item 7).

**D-5, decided (DEC-14):** these definitions are confirmed; the primary outcome is the relative
exposure-proxy reduction of arm E against arm A.
**D-6, partly decided** ([DEC-04](../../docs/decisions/decision_log.md), 2026-11-24): the source
is Open-Meteo historical air quality (CAMS model data), labelled as model data, with station data
added and compared when available. **Days, decided (DEC-15):** every day from 1 November to
31 January of 2023-24, 2024-25 and 2025-26 for Lahore, Faisalabad and Multan.

## 3. Optional Engine C (outside the FYP core; Section 5.3)

- **Primary:** clinician-confirmed exacerbation (oral steroid course, emergency visit or
  admission) within a pre-set window. **D-7, provisional (DEC-16):** 7 days; the pulmonologist
  confirms.
- **Secondary:** symptom-worsening day. **D-8, provisional (DEC-17):** at least 2 consecutive days
  in the yellow zone or worse on the clinician-signed plan; the pulmonologist confirms.
- The two are never merged. "Insufficient events to train a deployable model" is an acceptable,
  reportable conclusion.
- AAMOS-00 audit (Step 0.16, [report](../risk/aamos00_audit.md)): the primary outcome is
  available only as a self-reported proxy, the secondary not at all, and events are too few for a
  deployable model.

## 4. Decisions

All decided on 2026-11-24 under Saad's delegation; see the
[decision log](../../docs/decisions/decision_log.md) (DEC-10 to DEC-17). D-7 and D-8 stay provisional
until the pulmonologist confirms them.
