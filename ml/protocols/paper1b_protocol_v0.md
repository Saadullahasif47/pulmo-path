# Paper 1b protocol: TB screening that holds across hospitals (draft v0.1)

| Field | Value |
| --- | --- |
| Status | **Draft v0.1, 2026-12-01.** Design decided under Saad's delegation from the evidence review ([evidence](../../docs/research/tb_xray_generalization_evidence_2026-11-30.md); decision log 2026-12-01). The university supervisor reviews it; it becomes v1, tagged `paper1b-protocol-v1` and deposited, before any Paper 1b model is trained |
| Follows | Paper 1 ([protocol](paper1_protocol_v1.md), [results](../results/paper1/summary.md)). Paper 1's results are final and are not re-analysed or replaced |
| Claims | Research only. No model from this study screens patients (Section 9) |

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
| **RQ1b (primary)** | Does adding a second source to training improve AUROC on a site left out of training? | Paired AUROC difference on the left-out site, multi-source model (arm B) minus the Paper 1 single-source model (DenseNet-121 lung crop, TBX11K only), each fold, combined as in Paper 1 |
| RQ2b | Do image harmonisation and augmentation (arm C), and chest X-ray pretraining (arm D), add to that? | Paired AUROC differences C - B and D - C per fold |
| RQ3b | How do the final models do on sites never used at all, against the WHO triage target? | AUROC; sensitivity and specificity at the frozen threshold, against at least 90% and 70% |
| RQ4b | Do calibration, the abstention band and the quality gate hold on new sites? | As Paper 1 RQ4 |

## 3. Data (decided)

| Role | Sets | Why |
| --- | --- | --- |
| **Training sources (leave-one-source-out)** | TBX11K (train and selection partitions as in Paper 1), Shenzhen, Montgomery | Free, already downloaded and checked, both TB and normal images in each; TBX11K's TB is bacteriologically confirmed |
| **Never trained on (held-out tests)** | VinDr-CXR (tuberculosis against no finding; radiologist labels; Vietnam) | A different country and hospitals; needs PhysioNet credentialing by Saad |
| | The Pakistani set (Mendeley, as listed in DEC-22) | Exploratory only: labelling method undocumented; DEC-22 checks first |
| | TB Portals (if access is granted) | Sensitivity only: it has TB patients and no healthy controls |
| **Not used** | Rahman/Kaggle "TB Chest X-ray Database" and other Kaggle compilations | They re-use NLM, Belarus and TB Portals images and take normals from another source: test leakage and a source-equals-label shortcut |
| | TB Portals in training | TB-only images would teach "this source means TB" |
| | IN-CXR | Labelled normal/abnormal, not TB |
| | PadChest | Labels mostly text-mined from reports; large download; may be added in a later study |

Duplicates: perceptual-hash search (Hamming 4) across every set used, as in Paper 1. A pair
between a training source and a test set removes the **training** image; in addition, a
sensitivity analysis drops the matching **test** image too (the independent 2026 study did both).
The Paper 1 partitions of TBX11K are kept; Shenzhen and Montgomery are split by patient where
possible, otherwise by image, into training, selection and calibration (70/15/15, stratified by
label, seed 2027) when they are training sources.

Labels: TB against normal for every set; TBX11K's "sick but not TB" images stay as negatives in
training (hard negatives) and are reported separately. The task difference (Shenzhen and
Montgomery have no sick-but-not-TB class) is stated as a limitation.

## 4. Folds and arms (decided)

**Folds** (leave one source out):

- **F-S:** train on TBX11K + Montgomery; test on Shenzhen.
- **F-M:** train on TBX11K + Shenzhen; test on Montgomery.
- **F-all:** train on all three; test on the never-used sets (Section 3).

**Arms** (DenseNet-121, lung crop, 512 x 512, Paper 1 training settings, **3 seeds** each):

| Arm | Change from the arm above |
| --- | --- |
| A | The Paper 1 model (TBX11K only); already trained, used for comparison only |
| B | Multi-source training: each source contributes equally per epoch (sampling weights), TB prevalence balanced within each source |
| C | + histogram equalisation inside the lung mask and z-scoring; photometric augmentation (brightness, contrast, gamma, mild blur and noise). CLAHE is **not** used (it lowered external AUROC from 0.92 to 0.71 in one study) |
| D | + initial weights from the TorchXRayVision DenseNet-121, only if its licence is confirmed and its pretraining data do not include a test set of the same fold; otherwise arm D is dropped and reported as such |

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

- **RQ1b, RQ2b:** per fold, the paired AUROC difference averaged over seeds, with the Paper 1
  two-level bootstrap (2,000 resamples, seed 2027); F-S and F-M combined by fixed-effect
  inverse-variance mean. Read through the CI; Holm across the RQ2b comparisons.
- **RQ3b:** AUROC with 95% CI; sensitivity and specificity at the frozen threshold with Wilson
  CIs; specificity at 90% sensitivity, against the WHO triage target (descriptive; the WHO target
  assumes a bacteriological reference, which VinDr-CXR and the Pakistani set do not have).
- **Hygiene:** the test-side duplicate sensitivity analysis; the lungs-masked-out test and the
  border-and-intensity probe per test site; at least 3 seeds everywhere, seed spread reported.
- **Power:** simulated as in Paper 1 once VinDr-CXR's TB count is known.
- Every result is reported as it is.

## 7. What this study does not do

It does not make the model ready for patients. Before any clinical use (WHO 2021 Module 2; the
2025 CAD policy statement): a prospective study in Pakistan against culture or Xpert using the
WHO/TDR generic calibration protocol (the Indus Hospital Karachi study, Khan et al. 2020, is the
template), comparison with a WHO-assessed CAD product on the same images, ethics approval, the
pulmonologist's sign-off, and registration under DRAP's Medical Devices Rules.

## 8. Still open

| Item | Who |
| --- | --- |
| Supervisor review of this design | University supervisor |
| PhysioNet credentialing (CITI course) for VinDr-CXR; TB Portals request | Saad |
| TorchXRayVision licence and pretraining data (arm D condition) | Check before v1 |
| TBX11K licence: the register says CC BY-NC-SA 4.0, the 2026 evidence review found CC BY 4.0 | Re-check the official page before v1 |
| VinDr-CXR TB count (for power) | After access |
