# Paper 1 draft: Methods (and data flow so far)

| Field | Value |
| --- | --- |
| Status | **Draft 0.2, 2026-11-29** (0.1: 2026-11-28; 0.2 adds how the quality gate is measured and fitted and how the radiologist reads zones). Methods written from the frozen protocol before any classifier result exists; Results and Discussion follow the external runs |
| Protocol | [`paper1_protocol_v1.md`](../../protocols/paper1_protocol_v1.md), tag `paper1-protocol-v1.4` (Amendments 1-4). Where this draft and the protocol differ, the protocol governs |
| Code | `ml/xray`, run as `python -m xray.train.cli`; training code tag `engine-x-code-v0.6`; quality-gate inputs `engine-x-code-v0.8` (training unchanged) |
| Reporting | CLAIM 2024, with TRIPOD+AI items where they apply ([mapping](claim_2024_mapping.md)) |
| Claims | Research only. Not a diagnostic device, not WHO-endorsed, not DRAP-authorised |

Working title: *Quality-gated, lung-focused TB screening and six-zone lung involvement from
digital and smartphone-photographed chest X-rays, with calibrated abstention and external
testing including Pakistani data.*

Numbers marked **[run]** come from the logged Kaggle runs (2026-11-27); every other number is a
pre-specified setting. Placeholders for results not yet produced are written `[pending: ...]`.

## 2. Methods

### 2.1 Study design

A retrospective diagnostic-accuracy study of a deep-learning pipeline on public, de-identified
chest X-ray datasets, with a pre-registered protocol frozen in git before any data were
downloaded (tag `paper1-protocol-v1`, 2026-11-24) and four dated amendments made before any
classifier was trained or any external image was scored. The confirmatory question (RQ1) asks
whether cropping to the lungs reduces the loss of discrimination on external data compared with
full images. Secondary questions: performance on smartphone photographs of displayed X-rays and
the effect of a quality gate and recalibration (RQ2); agreement of a six-zone lung-involvement
estimate with a radiologist (RQ3); and whether selective prediction keeps the missed-TB rate
bounded across sites (RQ4). The independent timestamp (OSF or Zenodo DOI) is
[pending: deposit by the author before any external image is scored].

Ethics: the study uses public de-identified datasets only. A written determination from the
Islamia University of Bahawalpur that it is not human-subjects research, or is exempt, is
obtained before the radiologist reading (Amendment 3 item 9) [pending].

### 2.2 Data sources

| Dataset | Use | Images | Reference standard | Licence |
| --- | --- | --- | --- | --- |
| TBX11K (Liu et al., CVPR 2020) | Training, model selection, calibration, internal test | 8,400 labelled trainval images (6,600 official training, 1,800 official validation); the hidden-label test set and `imgs/extra/` are never used | Image class (healthy, sick but not TB, TB) and TB bounding boxes (active, inactive, unstated type) | CC BY-NC-SA 4.0, non-commercial research |
| Shenzhen (NLM) | External test, run once | 662 (326 normal, 336 TB) **[run]** | TB or normal as published | Public, NLM |
| Montgomery (NLM) | External test, run once; its manual lung masks measure segmentation Dice | 138 (80 normal, 58 TB) **[run]** | TB or normal as published | Public, NLM |
| Pakistani TB set | Secondary external test, reported separately | 3,008 published (2,494 TB, 514 normal) | Undocumented (see 2.4) | As published |
| NIH ChestX-ray14 with CheXmask masks | Lung-segmentation training only | 5,500 sampled masks | Expert-quality-filtered masks (Dice RCA mean at least 0.7) | Public |
| LungGuard-Photo | External photo arm (RQ2), run once | 300 sources x 3 phones x 2 lighting conditions [pending capture] | Label of the photographed source image | Public images only |

Every file was downloaded from the source in the project's licence register and recorded with
its SHA-256 in a manifest; images never enter the repository. TBX11K's "latent TB" category is
called **inactive (healed) TB** throughout, because it denotes healed lesions, not latent TB
infection (Amendment 3 item 3).

### 2.3 Reference standard and TB types

For RQ1, an image is positive when TBX11K labels it TB of any type; negatives are healthy and
sick-but-not-TB images. A TBX11K TB image is **active TB** when at least one of its boxes is
active, **inactive TB** when all its boxes are inactive, and **TB of unstated type** otherwise;
external TB labels are of unstated type (Amendment 4 item 1). The key secondary analysis uses
active TB against all negatives, leaving inactive-only images out. Internal metrics are also
reported with healthy-only negatives, to mirror the external sets.

### 2.4 Pakistani set: pre-specified checks

The Pakistani set has 82.9% prevalence and an undocumented reference standard; unless its
depositors answer, the paper states "The label source and reference standard of this dataset are
undocumented." It is never pooled with the NLM sets and never used for training or threshold
setting. Pre-specified checks (Amendment 4 item 4): the class is the image's top folder and the
counts must match the dataset page (2,494 TB, 514 normal); images within Hamming distance 4 of a
TBX11K, Shenzhen or Montgomery image are removed and listed; every result is reported with and
without blanking the outer 5% of each side; and a shortcut probe, an L2-regularised logistic
regression (lambda 1, standardised features, 5-fold stratified cross-validation, seed 2027) on
image size, border and intensity features only, gives an out-of-fold AUROC for all features and
for each group.

### 2.5 Duplicates and data partitions

Each image's 64-bit perceptual hash was computed; pairs within Hamming distance 4 are
near-duplicates. Within TBX11K, a near-duplicate group stays in one partition, and a group whose
images carry different labels is left out. Any TBX11K image within distance 4 of a Shenzhen or
Montgomery image is removed from every TBX11K partition, so the two NLM sets stay complete as
published. The official TBX11K training images give training (90%) and model selection (10%);
the official validation images give calibration (40%) and the internal test (60%), each
stratified by class at seed 2027. TBX11K has no patient identifiers, so partitions are by image.

**Data flow [run].** Of 8,400 TBX11K images, 1,032 were removed as near-duplicates (49
near-duplicate groups had conflicting labels) and 196 matched a Shenzhen or Montgomery image,
leaving 7,172: training 5,215, model selection 580, calibration 550, internal test 827 (split
file SHA-256 `c3fc2744…dc2cc8`). No Shenzhen or Montgomery image was removed, and neither set
contained near-duplicates within itself. [pending: figure, and the Pakistani set's counts.]

### 2.6 Preprocessing

Images are read as grayscale and letterboxed to 512 x 512 (aspect ratio kept, padded),
scaled to 0-1, normalised with ImageNet statistics and replicated to three channels. No
horizontal flips are used anywhere, so left and right zones stay correct.

### 2.7 Lung segmentation

A U-Net with a ResNet-34 encoder (ImageNet initialisation), Dice plus binary cross-entropy loss,
selected on CheXmask validation Dice. The training set is 5,000 training and 500 validation
CheXmask masks over NIH images with Dice RCA (Mean) at least 0.7, sampled at seed 2027 from the
rows sorted by image ID (Amendment 2 item 1). Every decoded mask must show two lungs side by side
covering 15-70% of the image; the run stops if more than 5% fail. NLM images are never used to
train segmentation, so no external image is seen in training.

**[run]** 5,318 mask pairs passed the layout check and 182 (3.3%) failed. Held-out Dice on the 138
Montgomery manual masks (left and right lungs joined) was **0.969**, against the pre-specified
target of at least 0.95. Shenzhen masks are not in the licence register, so Dice is reported on
Montgomery alone (Amendment 2 item 3).

**Lung crop and mask check.** The crop is the bounding box of both lungs plus a 5% margin,
taken from the source image at full resolution. A predicted mask is rejected when the lungs cover
under 15% or over 70% of the image or two lungs are not found (regions under 1% of the image are
ignored); the image then fails the quality gate, is excluded from classifier training and counts
in every quality-rejection rate. **[run]** 249 of the 7,172 TBX11K images (3.5%) failed the mask
check.

### 2.8 Classifiers

DenseNet-121 (primary), EfficientNet-B0 and MobileNetV3-Large (exploratory), each with ImageNet
initialisation, global average pooling and two linear heads, one TB logit and six zone logits,
trained on full images and on lung crops. DenseNet-121 is trained with 5 seeds (13, 42, 2027, 7,
99), the exploratory backbones with 3 (13, 42, 2027).

**Training.** AdamW (learning rate 1e-4, weight decay 1e-4), cosine schedule, at most 30 epochs,
batch 32, early stopping on model-selection AUROC with patience 5. Augmentation: rotation up to
10 degrees, scale up to 10%, translation up to 5%, brightness and contrast up to 10%; the
photo-augmentation ablation adds perspective, blur, glare and JPEG compression. To fit batch 32
at 512 px on a 16 GB GPU, DenseNet-121 recomputes its dense-layer concatenations in the backward
pass instead of storing them; outputs and gradients are identical (decision log, 2026-11-28).
Training ran on Kaggle NVIDIA T4 GPUs; software versions are recorded in every run file (Python
3.13, PyTorch 2.11, CUDA 13.0 **[run]**).

**Zones.** Each lung mask is split into upper, middle and lower thirds of its height (RU, RM, RL,
LU, LM, LL; the Timika convention). A zone is involved when the active-TB boxes intersected with
the lung mask cover at least 10% of the zone's mask area (sensitivity analyses at 5, 20, 30 and
50%); inactive-TB boxes form a separate, reported channel; boxes of unstated type are not used.
The zone head is a multi-label head on the shared backbone.

### 2.9 Calibration, operating point and abstention

All of these are fitted on the calibration partition, which is disjoint from model selection,
and frozen with the SHA-256 of the frozen file before any external image is scored.

- **Model averaging:** the per-image mean of the 5 DenseNet-121 lung-crop seeds' probabilities
  (the model that would be deployed).
- **Calibration:** temperature scaling with the any-TB labels the model was trained on; zones
  have their own temperatures, and a zone counts as involved at a calibrated probability of at
  least 0.5.
- **Threshold:** the highest threshold with at least 90% sensitivity for **active TB**.
- **Abstention band (Learn-then-Test):** bands symmetric around the threshold, half-widths 0 to
  0.5 in steps of 0.005. The selective risk is the false-negative rate among answered TB cases. A
  band is accepted when the one-sided 95% Clopper-Pearson upper bound of that rate is at most
  10%, testing from the widest band towards narrower ones and stopping at the first rejection
  (delta 0.05). The narrowest accepted band with coverage of at least 50% is used; if none is
  accepted, the band with coverage of at least 50% and the lowest upper bound is used and the
  target is reported as not met. Abstaining means **refer for confirmatory testing**.

The guarantee assumes exchangeability and is not expected to hold under site shift; how far it
breaks per site is an RQ4 finding.

### 2.10 Quality and out-of-distribution gate

Thresholds are set on the model-selection partition and frozen: blur when the variance of the
Laplacian is below the 1st percentile; glare when the share of pixels at or above 250 of 255 is
above the 99th percentile; out-of-distribution when the Mahalanobis distance of the embedding
(model-selection covariance plus a ridge of 0.001 times its mean variance) is above the 99th
percentile; the lung-mask check of 2.7; and a view classifier (frontal, lateral, not a chest
X-ray) trained only on registered sources. Each image ends in one of four research decision
states: screen-positive, screen-negative, abstain (refer), or rejected for quality.

Blur and glare are measured on the grayscale image (0 to 1) resized exactly as for the model
(longer side 512 pixels) but without the letterbox padding, whose flat borders would change both
measures. Thresholds use only the model-selection images that passed the lung-mask check
(**[run]** 561 of 580). The out-of-distribution distance is computed separately for each of the
five DenseNet-121 lung-crop seeds, each with its own mean and covariance, and averaged per image,
because the seeds' embeddings are not in a common space. The frozen gate records the SHA-256 of
every input file.

**[pending: supervisor decision, decision log 2026-11-29]** The DenseNet-121 embedding has 1,024
dimensions, more than the model-selection images, so the model-selection covariance is singular
and the ridge alone would decide the distances. The proposed fit is the training partition's
embeddings (5,215 images) for the mean and covariance, with the 99th-percentile threshold still
set on the model-selection partition, which the fit has not seen. Whichever is approved is
recorded as a dated amendment before the gate is frozen, and this paragraph will state it.

### 2.11 External testing

Each external set is scored once, after all thresholds are frozen, in a logged run that records
the protocol tag, the git commit and the split and model manifest hashes. No retraining, threshold
change or recalibration is made on an external set; a rerun is allowed only for a documented
technical failure, and both runs are reported. Results at the frozen threshold and band are
primary. Secondary, site recalibration: temperature, threshold and band are refitted with the same
rules on a random half of each site (stratified by class, seed 2027, any-TB labels) and evaluated
on the other half; the model is never retrained.

### 2.12 Statistical analysis

**RQ1 (confirmatory).** The paired AUROC difference, lung crop minus full image, DenseNet-121, is
estimated on Shenzhen and on Montgomery separately; each site's difference is the mean over the 5
seeds of the per-seed paired difference. The two site differences are combined by a fixed-effect
inverse-variance weighted mean. The 95% CI comes from a two-level bootstrap (2,000 resamples, seed
2027): seeds are drawn once per resample and shared by both sites, then images are drawn within
each site by class. Each site's weight uses the variance of its bootstrap values; the combined CI
is the percentile interval of the weighted combination, and a two-sided p-value from the normal
approximation is reported alongside. Supporting: per-seed paired DeLong tests. Secondary: the
difference-in-differences, (internal minus external AUROC) for full images minus the same for
crops, computed per seed and averaged, per site and combined. A non-significant result is read
only through its CI.

**Power (pre-specified, before any classifier was trained).** Simulation with the published
Shenzhen and Montgomery sizes, binormal scores, 5 seeds and the estimator above: a true
difference of 0.05 is detected in 97.5-100% of simulated studies, 0.03 in 64-98.5% and 0.02 in
32-75%, depending on the full-image AUROC (0.85, 0.90) and the crop-to-full correlation (0.5,
0.8).

**Other metrics.** AUROC with 95% bootstrap CIs (2,000 resamples, percentile, seed 2027, by image,
stratified by class); sensitivity at 70% specificity and specificity at 90% sensitivity, compared
descriptively with the WHO 2014 target product profile for a community-based triage test
(sensitivity above 90%, specificity above 70%), which assumes a bacteriological reference these
labels do not have; ECE (15 equal-width bins) and Brier score; risk-coverage curves and AURC;
at the frozen band, the error among answered cases, sensitivity counting referrals as positive,
specificity and the referral rate. Zones (RQ3): per-zone Cohen's kappa with bootstrap CIs, PABAK
(twice the observed agreement minus one) and prevalence per zone, on at least 150 images read
blind to the model by a radiologist, after a 40-image pilot that only checks the zone rule; the
mean absolute error of the 0-6 count is secondary.

**Radiologist reading (Study 4).** The pilot and the main reading use different TBX11K
internal-test images that passed the lung-mask check. Each image is shown under a shuffled
reading ID, without its file name, label, category, boxes or any model output; the key linking
IDs to images is kept from the reader. For each of the six zones the radiologist records 1 for
findings of active TB and 0 otherwise (healed changes alone are 0), or marks the image unreadable;
unreadable images are counted and excluded. The pilot is compared with the weak-label rule only.
The main reading is compared with the model's zones (five seeds averaged, frozen zone
temperatures, involved at a calibrated probability of at least 0.5) and, alongside, with the weak
labels. **[pending: supervisor decision, decision log 2026-11-29]** Proposed image counts: pilot
30 TB and 10 non-TB, main 100 TB and 50 non-TB, drawn at seed 2027, TB enriched so that every zone
has positives.

**Multiplicity.** RQ1 is the only confirmatory question. RQ2-RQ4 are secondary, Holm-adjusted
within each family, or labelled exploratory.

**Ablations and shortcut audit.** Lung crop versus full image, quality gate on and off,
calibration on and off, three backbones, photo augmentation on and off. A logistic probe predicts
the source dataset from frozen embeddings (balanced accuracy, full image versus crop), and a
lungs-masked-out test sets the lung region to the image mean (AUROC near 0.5 expected).

### 2.13 Reproducibility

Fixed seeds; every step writes a run file with the protocol tag, software versions and input
hashes; splits and frozen operating points carry SHA-256 digests; the results table regenerates
from the frozen configurations with the tested `xray` code. Public datasets only were used on
free Kaggle GPUs; no patient data were processed.

## Limitations stated in advance

- TBX11K and the Pakistani set have no patient identifiers, so partitions and bootstraps are by
  image.
- The Pakistani set's reference standard is undocumented, and its labels may be predictable from
  non-clinical image properties (the shortcut probe tests this).
- Zone labels come from detection boxes, not a radiologist; RQ3 measures the gap.
- Phone photographs are of displayed digital images, not of real films.
- The abstention guarantee holds only under exchangeability with the calibration partition.
- 1,032 TBX11K images (12.3%) were removed as near-duplicates at Hamming distance 4; the
  pre-specified rule is conservative against train-test leakage and may also remove some
  distinct images.

## 3. Results

[pending: classifier runs, frozen operating point, internal test, external runs.]
