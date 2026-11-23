# Research outcome definitions (draft v0, before any ML)

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.21 (Section 10.2, Day 13) |
| Rule | Outcome definitions are written before modelling; primary and secondary outcomes are separate and combined only if clinically justified and pre-specified (Section 4.4 item 3) |
| Status | **Draft.** Items marked **DECIDE** need the supervisor before the Paper 1 protocol (Step 0.25) is frozen and tagged in git |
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

**DECIDE (D-1):** which TBX11K classes form the positive class for the binary screening outcome:
active TB only, or active and latent TB. "Sick but not TB" is negative in either option.

### 1.3 Outcomes by research question

| RQ | Outcome | Measure |
| --- | --- | --- |
| RQ1 | Drop in screening performance from the internal test to each external set, lung crop vs full image | Difference in AUROC (DeLong test) between the two inputs, per external set |
| RQ2 | Degradation from digital image to phone photograph, and how much the quality gate and recalibration recover | AUROC and ECE on LungGuard-Photo vs its digital sources, with the gate and recalibration off and on |
| RQ3 | Agreement of the six-zone estimate with the radiologist | Cohen's kappa per zone; mean absolute error of the involved-zone count (0–6) |
| RQ4 | Whether selective prediction keeps error bounded across sites at a fixed coverage | Selective risk at the fixed coverage, per site; risk–coverage curve and AURC |

**DECIDE (D-2):** which outcome is **primary** for Paper 1 (the others are secondary). Each RQ
has its own measure, so they are not combined.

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

**DECIDE (D-3):** the coverage at which RQ4 is reported, and the target error the abstention band
is set to.
**DECIDE (D-4):** the sensitivity-analysis grid for the zone-overlap share.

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

**DECIDE (D-5):** confirm these operational definitions and which outcome is primary for Paper 2.
**D-6, partly decided** ([DEC-04](../../docs/decisions/decision_log.md), 2026-11-24): the source
is Open-Meteo historical air quality (CAMS model data), labelled as model data, with station data
added and compared when available. **DECIDE:** the replay days.

## 3. Optional Engine C (outside the FYP core; Section 5.3)

- **Primary:** clinician-confirmed exacerbation (oral steroid course, emergency visit or
  admission) within a pre-set window. **DECIDE (D-7):** the window.
- **Secondary:** symptom-worsening day. **DECIDE (D-8):** its definition, with the clinician.
- The two are never merged. "Insufficient events to train a deployable model" is an acceptable,
  reportable conclusion.

## 4. Open decisions

| ID | Decision | Owner |
| --- | --- | --- |
| D-1 | Positive class for TBX11K (active only, or active and latent) | Supervisor, with the radiologist |
| D-2 | Primary outcome for Paper 1 | Supervisor |
| D-3 | RQ4 coverage and the abstention target error | Supervisor |
| D-4 | Zone-overlap sensitivity grid | Supervisor |
| D-5 | Paper 2 operational definitions and primary outcome | Supervisor |
| D-6 | Replay days (source decided: DEC-04) | Saad and supervisor |
| D-7, D-8 | Engine C window and secondary outcome | Supervisor and pulmonologist |
