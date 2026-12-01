# Paper 1b protocol: TB screening that holds across hospitals (v1)

| Field | Value |
| --- | --- |
| Status | **Frozen v1, 2026-12-01**, tagged `paper1b-protocol-v1` before any Paper 1b model is trained. Design decided under Saad's delegation from the evidence review ([evidence](../../docs/research/tb_xray_generalization_evidence_2026-11-30.md); decision log 2026-12-01) and accepted by Saad. Any later change is an amendment with a date and a reason, made before the results it could affect |
| Follows | Paper 1 ([protocol](paper1_protocol_v1.md), [results](../results/paper1/summary.md)). Paper 1's results are final and are not re-analysed or replaced |
| Code | `ml/xray/data/multisource.py` (folds), `ml/xray/train/protocol1b.py` (arms, seeds, settings); `cls-train --arm` |
| Claims | Research only. No model from this study screens patients (Section 7) |

Changes from draft v0.1 (same day, before any training): the arm C and D settings are made exact
(Section 4); the open licence and pretraining-data checks are closed (Section 8); the seeds and
the arm A comparison are fixed (Sections 4 and 6); NLM sets are split by image, which is by
person (Section 3).

## 1. Why

Paper 1's models were near-perfect on TBX11K's internal test (AUROC about 0.999) and much weaker
on Shenzhen (0.65) and Montgomery (0.79); lung cropping helped (+0.064, 95% CI 0.015-0.111). An
independent 2026 study trained on TBX11K and found the same gap (0.997 internal, about 0.63 on
both NLM sets), so the drop is the known behaviour of single-source TB models, not an error.
No published TB study has measured, with confidence intervals, whether training on several
sources closes the gap on an unseen site. Paper 1b does that.

## 2. Questions

| | Question | Primary measure |
| --- | --- | --- |
| **RQ1b (primary)** | Does adding a second source to training improve AUROC on a site left out of training? | Paired AUROC difference on the left-out site, arm B minus arm A, each of folds F-S and F-M, combined as in Paper 1 |
| RQ2b | Do image harmonisation and augmentation (arm C), and chest X-ray pretraining (arm D), add to that? | Paired AUROC differences C - B and D - C per fold |
| RQ3b | How do the final models do on sites never used at all, against the WHO triage target? | AUROC; sensitivity and specificity at the frozen threshold, against at least 90% and 70% |
| RQ4b | Do calibration, the abstention band and the quality gate hold on new sites? | As Paper 1 RQ4 |

## 3. Data

| Role | Sets | Why |
| --- | --- | --- |
| **Training sources (leave-one-source-out)** | TBX11K (train, selection and calibration partitions as in Paper 1), Shenzhen (662 images, 336 TB), Montgomery (138 images, 58 TB) | Free, already downloaded and checked, both TB and normal images in each; TBX11K's TB is bacteriologically confirmed |
| **Never trained on (held-out tests)** | VinDr-CXR (tuberculosis against no finding; radiologist labels; Vietnam) | A different country and hospitals; PhysioNet credentialed access (Saad) |
| | The Pakistani set (Mendeley, as listed in DEC-22) | Exploratory only: labelling method undocumented; DEC-22 checks first |
| | TB Portals (if access is granted) | Sensitivity only: it has TB patients and no healthy controls |
| **Not used** | Rahman/Kaggle "TB Chest X-ray Database" and other Kaggle compilations | They re-use NLM, Belarus and TB Portals images and take normals from another source: test leakage and a source-equals-label shortcut |
| | TB Portals in training | TB-only images would teach "this source means TB" |
| | IN-CXR | Labelled normal/abnormal, not TB |
| | PadChest | Labels mostly text-mined from reports; large download; may be added in a later study |

**Partitions.** TBX11K keeps its Paper 1 partitions; its internal test never enters training.
When Shenzhen or Montgomery is a training source, it is divided into training, selection and
calibration, 70/15/15, stratified by label, at seed 2027 (`partition-source`). Each set has one
image per person as published, so the split by image is a split by person. Images failing
Paper 1's lung-mask check are rejected as in Paper 1.

**Duplicates.** Perceptual-hash search (Hamming 4) across every set used, as in Paper 1. A pair
between a training source and a test set removes the **training** image; in addition, a
sensitivity analysis drops the matching **test** image too (the independent 2026 study did both).

**Labels.** TB against normal for every set; TBX11K's "sick but not TB" images stay as negatives
in training (hard negatives) and are reported separately. The task difference (Shenzhen and
Montgomery have no sick-but-not-TB class) is stated as a limitation.

## 4. Folds and arms

**Folds** (leave one source out; `combine-sources` keeps only the fit partitions of each source):

- **F-S:** train on TBX11K + Montgomery; test on all of Shenzhen.
- **F-M:** train on TBX11K + Shenzhen; test on all of Montgomery.
- **F-all:** train on all three; test on the never-used sets (Section 3).

**Arms.** DenseNet-121, lung crop, 512 x 512, Paper 1's optimiser, learning rate, schedule, batch,
early stopping on selection AUROC and geometric, brightness and contrast augmentation, unchanged.
Seeds **13, 42 and 2027** for every arm and fold.

| Arm | Change from the arm above |
| --- | --- |
| A | The Paper 1 model (DenseNet-121, lung crop, TBX11K only); already trained, used for comparison only |
| B | Balanced sampling: each source gets an equal share of every epoch and, within a source, TB and not-TB get equal shares (weighted sampling with replacement; epoch length = number of training images) |
| C | + global histogram equalisation of each lung-crop image before resizing (train and test alike); + scanner augmentation in training: gamma 0.7-1.5, Gaussian blur (sigma 0.1-1.5, probability 0.3), Gaussian noise (sd 0.02, probability 0.3). CLAHE is **not** used (it lowered external AUROC from 0.92 to 0.71 in one study) |
| D | + initial weights from TorchXRayVision `densenet121-res224-all` (package 1.5.7) instead of ImageNet; one-channel input scaled to [-1024, 1024] as the weights expect; used at 512 px (the network is fully convolutional) |

Arm D condition, checked 2026-12-01: the TorchXRayVision code is Apache-2.0, and these weights
were trained on NIH ChestX-ray14, PadChest, CheXpert, MIMIC-CXR, Google's NIH labels, OpenI and
the RSNA pneumonia set. None of TBX11K, Shenzhen, Montgomery, VinDr-CXR, the Pakistani set or TB
Portals is among them, so no fold's test set was seen in pretraining. The package fetches its own
published weights file; the fine-tuned models are saved and loaded as plain state dicts.

**Exploratory arm E:** a frozen chest X-ray foundation encoder (RAD-DINO; research licence) with a
small logistic head on cached embeddings, same folds. Cheap; reported as exploratory.

**Not done, and why:** domain-generalisation algorithms (DANN, IRM, MixStyle, SWAD) did not beat
plain training on chest X-rays in published comparisons; the Rahman compilation (above);
CLAHE (above).

Compute: 3 folds x 3 arms (B, C, D) x 3 seeds = 27 runs, about 35 hours on a Kaggle T4, so about
four sessions with the existing scheduler; arm E adds about one hour.

## 5. Operating point, calibration, abstention, quality gate

The Paper 1 rules unchanged, fitted on the pooled calibration partitions of the training sources
of each fold, frozen and committed before that fold's test set is scored (the notebook enforces
it as in Paper 1). The threshold is reported as is on each test site; per-site recalibration is a
secondary analysis, because WHO requires a locally calibrated threshold before any deployment.

## 6. Analysis

- **Scores per arm:** the TB probability averaged over the arm's seeds for each image. Arm A uses
  the average over its five Paper 1 seeds, on the same images.
- **RQ1b, RQ2b:** per fold, the paired AUROC difference of the seed-averaged scores, with the
  Paper 1 two-level bootstrap (2,000 resamples, seed 2027); F-S and F-M combined by fixed-effect
  inverse-variance mean. Read through the CI; Holm across the RQ2b comparisons.
- **RQ3b:** AUROC with 95% CI; sensitivity and specificity at the frozen threshold with Wilson
  CIs; specificity at 90% sensitivity, against the WHO triage target (descriptive; the WHO target
  assumes a bacteriological reference, which VinDr-CXR and the Pakistani set do not have).
- **Hygiene:** the test-side duplicate sensitivity analysis; the lungs-masked-out test and the
  border-and-intensity probe per test site; seed spread reported for every arm.
- **Power:** simulated as in Paper 1 once VinDr-CXR's TB count is known.
- Every result is reported as it is.

## 7. What this study does not do

It does not make the model ready for patients. Models trained on Shenzhen or Montgomery are for
research only (the NLM sets state no licence for other use), and the pipeline refuses to export a
Paper 1b model for the app. Before any clinical use (WHO 2021 Module 2; the 2025 CAD policy
statement): a prospective study in Pakistan against culture or Xpert using the WHO/TDR generic
calibration protocol (the Indus Hospital Karachi study, Khan et al. 2020, is the template),
comparison with a WHO-assessed CAD product on the same images, ethics approval, the
pulmonologist's sign-off, and registration under DRAP's Medical Devices Rules.

## 8. Checks closed for v1, and what is still open

| Item | Result |
| --- | --- |
| TorchXRayVision licence and pretraining data | Closed: Apache-2.0 code; pretraining sets listed in Section 4, none a test set |
| TBX11K licence | Closed: the dataset page states CC BY 4.0, the code repository CC BY-NC-SA 4.0; the register keeps the stricter non-commercial reading |
| PhysioNet credentialing for VinDr-CXR | Submitted by Saad; VinDr-CXR is a test set only, so training can start without it |
| TB Portals access request | Optional (sensitivity only) |
| VinDr-CXR TB count (for power) | After access |
