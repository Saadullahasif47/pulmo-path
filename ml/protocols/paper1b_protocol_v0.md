# Paper 1b protocol: TB screening that holds across hospitals (draft v0)

| Field | Value |
| --- | --- |
| Status | **Draft v0, 2026-11-30, for the supervisor. Not frozen.** It becomes v1, tagged `paper1b-protocol-v1` and deposited, before any Paper 1b model is trained. After that, changes are dated amendments |
| Follows | Paper 1 ([protocol](paper1_protocol_v1.md), [results](../results/paper1/summary.md)). Paper 1's results are final and are not re-analysed or replaced |
| Datasets | [Candidate list](../../docs/data-governance/paper1b_dataset_candidates.md) |
| Claims | Research only. No model from this study screens patients; that needs the clinical and regulatory steps in Section 9 |

Items marked **[proposed]** are suggestions for the supervisor; **[pending]** items need someone
named in Section 10.

## 1. Why

In Paper 1, every model was near-perfect on TBX11K's own internal test but much weaker on Shenzhen
and Montgomery, and the TB score was poorly calibrated there. Lung cropping helped
(RQ1: +0.064 AUROC, 95% CI 0.015-0.111), but a large gap between hospitals remained. Paper 1b asks
whether training on many sources and removing scanner differences closes that gap on hospitals
the model has never seen.

## 2. Questions

| | Question | Primary measure |
| --- | --- | --- |
| **RQ1b (primary)** | Does the multi-source model, with harmonisation, have a higher AUROC than the Paper 1 model on held-out sites? | Paired AUROC difference (new minus Paper 1 DenseNet-121 lung crop), each held-out site, combined as in Paper 1 |
| RQ2b | Does it reach the WHO triage target (sensitivity at least 90%, specificity at least 70%) at the frozen threshold on held-out sites? | Sensitivity and specificity with 95% CIs, compared descriptively |
| RQ3b | Which ingredient helps: more sources, image harmonisation, scanner augmentation, chest X-ray pretraining? | Leave-one-source-out AUROC per pre-specified arm (Section 5) |
| RQ4b | Does calibration and the abstention band hold on new sites? | ECE, selective error, referral rate per held-out site |

## 3. Data

- **Training pool [proposed]:** TBX11K, Shenzhen, Montgomery, TB Portals, PadChest (TB, TB
  sequelae and a sample of normal and other-disease images).
- **Held-out test sites [proposed]:** VinDr-CXR (tuberculosis against normal), IN-CXR, and the
  Pakistani set if its licence reply allows. They are **never** used for training, selection,
  calibration or any threshold, and are scored once, after the frozen points are committed (the
  Paper 1 rule, enforced in the notebook the same way).
- **Duplicates:** perceptual-hash search across every source, as in Paper 1; a duplicate between
  the training pool and a test site is removed from the training pool.
- **Labels:** each source's own TB definition is recorded; where active and inactive TB are
  told apart, the active-TB definition is primary, as in Paper 1. **[pending]** How each new
  source defines TB (bacteriological, clinical or radiological) once access is granted.
- **Partitions:** each training source is split by patient where patient IDs exist, otherwise
  by image, into training, model selection and calibration, at seed 2027.

## 4. Pre-processing (fixed for every arm)

The Paper 1 lung mask and lung crop; letterbox to 512 x 512. **Harmonisation [proposed]:**
histogram equalisation within the lung mask, then intensity standardisation, so that scanner
brightness and contrast differences are removed before the model sees the image.

## 5. Arms (RQ3b) [proposed]

| Arm | Training sources | Harmonisation | Scanner augmentation | Initial weights |
| --- | --- | --- | --- | --- |
| A (Paper 1 recipe) | TBX11K only | No | No | ImageNet |
| B | Training pool | No | No | ImageNet |
| C | Training pool | Yes | No | ImageNet |
| D | Training pool | Yes | Yes (brightness, contrast, gamma, blur, noise) | ImageNet |
| E (full) | Training pool | Yes | Yes | Chest X-ray pretrained (TorchXRayVision DenseNet-121) |

DenseNet-121, lung crop, 5 seeds per arm, otherwise the Paper 1 training settings. Arm E is the
**primary** new model for RQ1b. The pretrained weights must not have seen any held-out test
site's images; **[pending]** check their training sets.

## 6. Leave-one-source-out (RQ3b)

For each arm, each training source in turn is left out, the model is trained on the rest, and
the left-out source is scored. This estimates performance on an unseen hospital without
touching the held-out test sites.

## 7. Operating point, calibration, abstention and quality gate

The Paper 1 rules unchanged: temperature scaling, the highest threshold with at least 90%
sensitivity, the Learn-then-Test abstention band with its pre-specified fallback, all fitted on
the pooled calibration partition and frozen before any held-out site is scored. The quality and
out-of-distribution gate is fitted as decided for Paper 1 and applied; results are reported
with and without it.

## 8. Analysis

- **RQ1b:** per held-out site, the paired AUROC difference averaged over seeds, with a two-level
  bootstrap (2,000 resamples, seed 2027); sites combined by a fixed-effect inverse-variance
  mean. A non-significant result is read only through its CI.
- **RQ2b:** sensitivity and specificity at the frozen threshold with Wilson 95% CIs.
- **RQ3b:** leave-one-source-out AUROC per arm, descriptive, with CIs.
- **RQ4b:** as Paper 1 RQ4.
- **Shortcut audit:** the lungs-masked-out test and a border-and-intensity probe, as in
  Paper 1, per held-out site.
- **Power [pending]:** a simulation like Paper 1's, once the held-out sites' sizes are known.
- Every result is reported as it is.

## 9. What this study does not do

It does not make the model ready for patients. That needs, at least:

- prospective validation in Pakistan against a bacteriological reference (such as GeneXpert);
- comparison with WHO-recognised TB screening software on the same images;
- ethics approval;
- the pulmonologist's sign-off;
- DRAP's classification of the software.

## 10. To settle before v1 is frozen

| Item | Who |
| --- | --- |
| Training pool and held-out test sites | Supervisor |
| Access to TB Portals, PadChest, VinDr-CXR (with CITI training) and IN-CXR | Saad |
| Each new source's TB definition and patient IDs | From the data, after access |
| Harmonisation method and augmentation ranges | Supervisor ([proposed] in Sections 4-5) |
| Whether the pretrained weights saw any test site | Check of the weights' training data |
| Kaggle time: 5 arms x 5 seeds plus leave-one-source-out runs | Saad (sessions); a reduced design if too many |
| Power simulation | After the test-site sizes are known |
