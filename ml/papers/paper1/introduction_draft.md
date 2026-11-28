# Paper 1 draft: Introduction

| Field | Value |
| --- | --- |
| Status | **Draft 0.1, 2026-11-29.** Written from the Master Plan's problem statement (Section 1.1) and reference list; every factual claim carries a reference ID from the plan (R..) or is listed under "to add" |
| Rule | No claim beyond the cited source; nothing about results until the external runs are done; research only, never a diagnosis (Claims Policy) |

## 1. Introduction

Pakistan carries about 6.4% of the world's tuberculosis (TB) cases [WHO 2026]. Chest X-ray
reading by computer-aided detection (CAD) software is recommended by the World Health
Organization for TB screening and triage, with bacteriological confirmation of every positive
screen [R18, R33]. In community case-finding, CAD has performed below the WHO target product
profile for a triage test (sensitivity above 90%, specificity above 70%) [R31], and the best
threshold has differed between populations [R32]. A model that works on the images it was
developed with may therefore fail quietly where it is used.

Three gaps matter for a low-resource setting such as Punjab. First, models trained on public
chest X-ray collections can learn **shortcuts**: features of the source hospital, the scanner
or the image border that predict the label without describing the lungs. Restricting the input
to the lungs has been reported to reduce such shortcut learning [R55], but whether it reduces
the loss of accuracy on external data, measured against a pre-registered estimand, is not
established. Second, in practice X-rays are often **photographed with a phone** from a film or
a screen; photographs lower CAD performance, and recalibration recovers part of it [R34, R54,
R56]. Third, a screening model should **abstain and refer** when it is unsure or when the image
is unsuitable, and the guarantee behind that abstention should be stated, not assumed; prior
work combined image-quality assessment with conformal prediction for TB triage but has not been
peer reviewed [R44].

TB also leaves lasting damage. Post-TB lung disease affects roughly half of survivors and now
has a minimum case definition [R46]; in one cohort 70% had abnormal X-rays after treatment,
correlated with reduced lung function [R47], and involvement of four or more X-ray zones was
associated with lung-function impairment (adjusted odds ratio 11.1) [R45]. A zone-level
description of a chest X-ray (which of six lung zones look involved) is therefore useful beyond
a single TB score, and earlier work has scored TB severity by zones [R52]. The closest prior
study estimated lung function from the X-ray and peak flow, with uncertainty, in post-TB
patients, but on private data and without handling poor-quality inputs [R43].

Public datasets make an open, reproducible study possible: TBX11K for development [R16, R36],
the NLM Shenzhen and Montgomery sets for external testing [R17], expert-quality-filtered
CheXmask lung masks for segmentation [R48], and a public Pakistani TB chest X-ray set [R50].
The Pakistani set's label source is undocumented, and a recent preprint reported that its
labels can be predicted almost perfectly from non-clinical image properties [Pakistani-set
probe preprint 2026], so any result on it needs explicit shortcut checks.

**This study.** We pre-registered a protocol (git tags `paper1-protocol-v1` to `v1.4`, before
any classifier was trained) and ask four questions:

- **RQ1 (confirmatory):** does cropping to the lungs reduce the drop in discrimination on
  external data, compared with full images? The estimand is the paired AUROC difference, lung
  crop minus full image, for DenseNet-121 with five seeds, estimated on Shenzhen and on
  Montgomery and combined by a fixed-effect inverse-variance mean.
- **RQ2:** how much do phone photographs of displayed X-rays lower performance, and how much
  do a quality gate and recalibration recover?
- **RQ3:** does a six-zone involvement estimate agree with a radiologist?
- **RQ4:** does an abstention band, fitted with a finite-sample bound on the missed-TB rate
  among answered cases, keep that rate bounded across sites?

Our contributions are a fully specified and reproducible pipeline (lung segmentation, crop and
full-image classifiers, a six-zone head, calibration, a quality gate and Learn-then-Test
abstention) trained only on public data; an external test with site-level estimates and the
uncertainty from training seeds; a phone-photo arm; and pre-specified shortcut checks for the
Pakistani set. Every result, including poor ones, is reported against the pre-registered plan,
following CLAIM 2024 [R51]. This is research software; it is not a diagnostic device and does
not replace a clinician reading the X-ray.

## References used here (from the Master Plan's list)

| ID | Source as listed in the plan | Status |
| --- | --- | --- |
| WHO 2026 | WHO Global Tuberculosis Report 2026 (plan Section 1.1) | **Add the full citation** (the plan names the report, not the page) |
| R18 | WHO CAD policy statement 2025 | Add full citation |
| R31 | Scott et al., CAD during community case-finding, South Africa, Lancet Glob Health 2025, doi:10.1016/S2214-109X(24)00516-3 | Check the sentence against the paper |
| R32 | Universal vs stratified CAD thresholds, Uganda, Lancet Digit Health 2025, doi:10.1016/j.landig.2025.100934 | Check |
| R33 | WHO consolidated TB guidelines, Module 3: diagnosis (2025) | Add full citation |
| R34 | qXR on digital CXRs vs smartphone photos of films, JMIR Form Res 2024, e55641 | Check |
| R36 | Liu et al., Rethinking Computer-Aided Tuberculosis Diagnosis (TBX11K), CVPR 2020 | Check |
| R16 | TBX11K project page / distribution record | Check |
| R17 | NLM TB chest X-ray datasets (Shenzhen, Montgomery) | Add the dataset paper (see below) |
| R43 | Killing et al., Commun Med 2026, doi:10.1038/s43856-026-01702-7 | Check |
| R44 | Aditya, edge-deployable TB triage with IQA and Mondrian conformal prediction, Research Square preprint 2026, doi:10.21203/rs.3.rs-11034929/v1 | Preprint: cite as not peer reviewed |
| R45 | Post-TB lung function impairment and X-ray zones, Tamil Nadu, ICMR-NIRT | **Add the full citation** (the plan gives no DOI) |
| R46 | Post-TB lung disease: addressing the policy gap, PLOS Glob Public Health 2024, doi:10.1371/journal.pgph.0003560 | Check |
| R47 | Post-TB sequelae, X-ray scoring and lung function, PMC11278349 | Add authors and journal |
| R48 | CheXmask database, PhysioNet, doi:10.13026/3705-zg36 | Check |
| R50 | Pakistani TB chest X-ray set, Mendeley Data, doi:10.17632/8j2g3csprk.3 | Check |
| R51 | CLAIM 2024 update, Radiol Artif Intell, doi:10.1148/ryai.240300 | Check |
| R52 | Kantipudi et al., automated TB severity (Timika) assessment on chest X-rays | **Add the full citation** |
| R54 | Chattoraj et al., digital vs smartphone-photographed analog CXR for TB (qXR), arXiv 2307.14859 | Preprint |
| R55 | Lung cropping reduces shortcut learning in CXR models, arXiv 2603.05157 | Preprint: add authors |
| R56 | Recalibration of deep learning models for smartphone-captured chest radiographs, npj Digit Med 2021, doi:10.1038/s41746-021-00393-9 | Check |
| Pakistani-set probe preprint 2026 | medRxiv preprint cited in protocol Amendment 3 item 8 (frozen features 0.569 ... intensity-only 0.988) | **Add the full citation** |

## To add (methods references, not in the plan's list; verify each before citing)

- DeLong ER, DeLong DM, Clarke-Pearson DL. Comparing the areas under two or more correlated
  receiver operating characteristic curves: a nonparametric approach. Biometrics 1988.
- Angelopoulos AN, Bates S, Candes EJ, Jordan MI, Lei L. Learn then Test: calibrating
  predictive algorithms to achieve risk control. arXiv 2110.01052 (2021).
- Clopper CJ, Pearson ES. The use of confidence or fiducial limits illustrated in the case of the
  binomial. Biometrika 1934.
- Jaeger S, Candemir S, Antani S, et al. Two public chest X-ray datasets for computer-aided
  screening of pulmonary diseases. Quant Imaging Med Surg 2014 (Shenzhen and Montgomery).
- Ralph AP, et al. A simple, valid, numerical score for grading chest X-ray severity in adult
  smear-positive pulmonary tuberculosis. Thorax 2010 (the Timika zones).
- Guo C, Pleiss G, Sun Y, Weinberger KQ. On calibration of modern neural networks. ICML 2017
  (temperature scaling).
