# Paper 1 protocol v1 — frozen before any data are downloaded or any model is trained

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.25 and Stage 2 ML-1 (Sections 5.4, 5.6, 10.4) |
| Working title | Quality-gated, lung-focused TB screening and six-zone lung involvement from digital and smartphone-photographed chest X-rays, with calibrated abstention and external validation including Pakistani data |
| Status | **Frozen.** Git tag `paper1-protocol-v1`; Amendments 1 and 2 (2026-11-24, before any data), tagged `paper1-protocol-v1.1` and `paper1-protocol-v1.2` (the submitted draft); Amendment 3 (2026-11-25, the supervisor's review, before any classifier training), tagged `paper1-protocol-v1.3`; Amendment 4 (2026-11-25, implementation details), tagged `paper1-protocol-v1.4`. Independent timestamp (OSF or Zenodo DOI): pending. Any later change is a dated amendment (Section 11) |
| Decisions | [Outcome definitions](outcome_definitions_v0.md); decision log DEC-10 to DEC-15 and DEC-22, as revised by the supervisor on 2026-11-25 ([log](../../docs/decisions/decision_log.md)) |
| Reporting | CLAIM 2024, with TRIPOD+AI items where they apply |
| Claims | Research only. Not a diagnostic device, not WHO-endorsed, not DRAP-authorized; meeting a benchmark is not clinical validation |

> **Read with Section 11.** Sections 1-10 are the text frozen at `paper1-protocol-v1`. Where an
> amendment changes them, the amendment governs; Amendment 3 changes the RQ1 estimand, seeds,
> reference standard, operating point, zones, multiplicity and the Pakistani set, and Amendment 4
> fixes how they are computed.

## 1. Research questions and outcomes

| RQ | Question | Outcome (primary in bold) |
| --- | --- | --- |
| RQ1 | Does cropping to the lungs reduce the drop on external data compared with full images? | **AUROC difference, lung crop minus full image, DenseNet-121, on the pooled external sets (Shenzhen, Montgomery, Pakistani); DeLong test, two-sided, alpha 0.05.** Secondary: the same per external set (Holm-corrected) and per backbone; the internal-to-external drop for each input. |
| RQ2 | How much does performance drop on phone photographs, and how much do the quality gate and recalibration recover? | AUROC and ECE on LungGuard-Photo versus the digital sources of the same images, with the gate and recalibration off and on. |
| RQ3 | Does the six-zone estimate agree with a radiologist? | Cohen's kappa per zone; mean absolute error of the involved-zone count (0-6) against Study 4. |
| RQ4 | Does selective prediction keep error bounded across sites? | Selective error per site at the frozen abstention band and at 80% coverage; risk-coverage curves and AURC. |

## 2. Data

| Set | Role | Reference standard | Notes |
| --- | --- | --- | --- |
| TBX11K (S1) | Training, model-selection validation, calibration, internal test | Image class; positive = active or latent TB (DEC-10); TB boxes for zones | CC BY-NC-SA 4.0: non-commercial research only (DEC-07) |
| Shenzhen, Montgomery (S2) | External test only, run once | TB or normal as published by NLM | Their lung masks are used only to measure segmentation Dice |
| Pakistani TB set (S3) | External test only, run once | TB or normal as published | How labels were confirmed is unknown (D5); reported as a limitation (DEC-22) |
| CheXmask masks (S4) on NIH ChestX-ray14 images | Lung-segmentation training | Expert-quality-filtered masks | NIH images registered in the source register before download |
| LungGuard-Photo | External photo arm (RQ2), run once | Label of the photographed source image | Section 7 |
| CheXphoto (S5) | Optional, only if the Stanford research-use agreement is obtained | As published | Never trained on |

Datasets are downloaded only from the sources in the register, each with a SHA-256 manifest of
every file. Images never enter the repository; only manifests and split files do.

**Pre-registered change from the plan (Section 5.4 item 3).** The plan trains segmentation on
Shenzhen, Montgomery and JSRT masks plus a CheXmask subset. JSRT is not in the source register,
and training on Shenzhen or Montgomery images would let external-test images into training. The
segmentation model is therefore trained on CheXmask masks over NIH images only, and Shenzhen and
Montgomery masks are used only for the held-out Dice target (at least 0.95). This keeps every
external image unseen.

## 3. Splits (frozen before training; ML-1)

1. **Duplicates.** A 64-bit perceptual hash (pHash) of every image; pairs within Hamming
   distance 4 are duplicates. Within TBX11K, duplicates are kept in the same split; across sets,
   any external image duplicating a TBX11K image is removed from the external set. Counts are
   reported.
2. **TBX11K.** The official training set gives training (90%) and model-selection validation
   (10%), stratified by class. The official validation set gives calibration (40%) and the
   internal test (60%), stratified by class. The official test set is not used (labels hidden).
   TBX11K has no patient identifiers, so splits are by image; this is reported as a limitation.
3. **Seed** for every split: 2027. Each split file lists image file names with their SHA-256;
   its own SHA-256 goes into every model manifest (Section 5.6).

## 4. Pipeline

1. **Preprocessing.** Grayscale; resized to 512 x 512 (aspect kept, padded); intensity scaled to
   0-1 and normalised with ImageNet statistics, replicated to three channels. No horizontal
   flips anywhere, because left and right zones must stay correct.
2. **Lung segmentation.** U-Net with a ResNet-34 encoder (ImageNet initialisation); Dice plus
   binary cross-entropy loss; selection on CheXmask validation Dice. Lung crop = bounding box of
   both lungs plus a 5% margin. A mask is rejected when the lungs cover under 15% or over 70% of
   the image, or two lungs are not found; the image then fails the quality gate.
3. **Classifiers.** DenseNet-121, EfficientNet-B0 and MobileNetV3-Large (ImageNet
   initialisation), each on full images and on lung crops. TorchXRayVision weights only as a
   reported research baseline.
4. **Training.** AdamW (learning rate 1e-4, weight decay 1e-4), cosine schedule, at most 30
   epochs, batch 32, early stopping on validation AUROC (patience 5). Augmentation: rotation up
   to 10 degrees, scale up to 10%, translation up to 5%, brightness and contrast up to 10%. The
   photo-augmentation ablation adds perspective, blur, glare and JPEG compression. **Seeds 13,
   42 and 2027**; results are the mean of the three seeds' probabilities per image, with the
   spread across seeds reported.
5. **Zone head.** Each lung mask split into upper, middle and lower thirds of its height (RU,
   RM, RL, LU, LM, LL); a zone is positive when TBX11K boxes cover at least 10% of it (grid 5,
   10, 20, 30, 50% as sensitivity analysis, DEC-13); a multi-label head on the shared backbone.
6. **Calibration.** Temperature scaling on the calibration split only.
7. **Operating point and abstention (DEC-12).** Threshold: the highest threshold with at least
   90% sensitivity on the calibration split. Abstention band: the narrowest band around it with
   selective error at most 10% on the calibration split and coverage at least 50% (else the
   50%-coverage band, reported). All frozen before any external run.
8. **Quality and out-of-distribution gate** (thresholds from the validation split, frozen):
   blur when the variance of the Laplacian is below the 1st percentile; glare when the saturated
   fraction is above the 99th percentile; out-of-distribution when the Mahalanobis distance of
   the embedding is above the 99th percentile; the mask check of item 2; a view classifier
   (frontal versus lateral versus not a chest X-ray) trained only on registered sources.
9. **Decision states.** screen-positive (research), screen-negative (research), abstain,
   rejected for quality.

## 5. Analysis plan

- **Metrics:** AUROC with 95% bootstrap confidence intervals (2,000 resamples, percentile
  method, seed 2027, by image); sensitivity at 70% specificity and specificity at 90%
  sensitivity, reported against the WHO screening target (sensitivity above 90%, specificity
  above 70%); ECE (15 equal-width bins) and Brier score; risk-coverage curve and AURC; zones:
  per-zone AUROC, Cohen's kappa against the radiologist, mean absolute error of the count.
- **Tests:** DeLong for paired AUROC differences; Holm correction across the three external
  sets for secondary per-set tests; everything else is estimation with confidence intervals.
- **Ablations:** lung crop versus full image; quality gate on and off; calibration on and off;
  three backbones; photo augmentation on and off.
- **Shortcut audit:** a logistic-regression probe that predicts the source dataset from frozen
  embeddings (full image versus crop; balanced accuracy reported), and a lungs-masked-out test
  (AUROC with the lung region set to the image mean; near 0.5 expected).
- **Sample size:** fixed by the public sets. Precision is reported through confidence
  intervals; no power claim is made.
- **Poor results are reported** as they are (Section 10.4 VERIFY).

## 6. External evaluation rules

Each external set is evaluated once, after this protocol is tagged and all thresholds are frozen,
with a logged run that records the protocol tag, the git commit and the split and model manifest
hashes. No retraining, threshold change or recalibration on an external set. A rerun is allowed
only for a documented technical failure, and both runs are reported.

## 7. LungGuard-Photo (RQ2)

300 images sampled at seed 2027, stratified by label, from the TBX11K internal test, Shenzhen and
Montgomery, shown on a calibrated monitor and photographed with 3 phones (the reference vivo V20
on Android 11 and two others named before capture) under 2 lighting conditions (overhead office
light; daylight near a window). Each photo is linked to its source image. Capture uses public
images only; no patient images (G3 and G8).

## 8. Reproducibility and reporting

Fixed seeds; MLflow runs; model cards and deployment manifests in `ml/model_cards/`
(Section 5.6); the results table regenerates from frozen configs on a clean machine. Free Kaggle
or Colab GPUs are used for these public datasets only; nothing with patient data ever goes to a
free notebook (Section 10.4).

## 9. Limitations stated in advance

- TBX11K and the Pakistani set have no patient identifiers, so splits and bootstraps are by
  image.
- Label confirmation of the Pakistani set is unknown.
- The weak zone labels come from detection boxes, not a radiologist.
- Phone photographs are of displayed digital images, not of real films.

## 10. Context benchmarks

Published results (for example Killing 2026 and the 2026 conformal-triage preprint) are cited for
context and not claimed as head-to-head comparisons unless the protocol matches.

## 11. Amendments

An amendment is dated, gives its reason, and is made before the external runs it affects;
anything changed after an external run is reported as post hoc.

### Amendment 1 — 2026-11-24, before any data were downloaded

Reason: writing the analysis code (`ml/xray`, ADR-004) showed details that v1 did not fix. They
are fixed here so that no choice is made after seeing data.

1. **Involved zones.** A zone counts as involved when its probability, after per-zone
   temperature scaling on the calibration split, is at least 0.5 (the 0-6 count of RQ3).
2. **Bootstrap.** Resampling is by image and stratified by class (positives and negatives are
   drawn separately), so every resample has both classes.
3. **Duplicates.** A near-duplicate group whose images have different labels is left out and
   reported. A TBX11K official-validation image that duplicates an official-training image is
   removed from calibration and the internal test.
4. **Lung masks.** Connected regions smaller than 1% of the image are ignored when counting
   lungs.
5. **Quality measures.** Glare is the share of pixels at or above 250 of 255. The Mahalanobis
   distance uses the validation covariance plus a ridge of 0.001 times its mean variance.
6. **Abstention fallback.** When no band reaches 10% selective error, the band with coverage at
   least 50% and the lowest selective error is used (ties: the narrowest).
7. **Active-only analysis.** TB images without an active-TB box are left out of it.
8. **Seed averaging.** Three seeds' probabilities are averaged per image before calibration;
   the seed spread is reported.

### Amendment 2 — 2026-11-24, before any data were downloaded

Reason: building the pipeline command (`python -m xray.train.cli`) needed the segmentation data
rules that v1 and Amendment 1 left open.

1. **Segmentation training set.** NIH ChestX-ray14 images whose CheXmask masks have Dice RCA
   (Mean) of at least 0.7 (source register S4): 5,000 training and 500 validation masks, sampled
   at seed 2027 from the rows sorted by image ID.
2. **Mask layout check.** Every decoded mask must show two lungs side by side, with the
   patient's left lung on the image's right, covering 15-70% of the image. If more than 5% of
   the sampled masks fail, the run stops (a wrong decoding, not bad masks).
3. **Held-out Dice** uses Montgomery's manual masks (left and right joined). Shenzhen masks are
   used only if a lung-mask source for Shenzhen is verified and added to the source register;
   otherwise Dice is reported on Montgomery alone.
4. **Quality rejections.** An image whose predicted lung mask fails the mask check is rejected
   for quality: it is left out of classifier training and counted in every evaluation's
   quality-rejection rate.
5. **Software.** CI checks the code on CPU with PyTorch 2.14.1; training uses the notebook's GPU
   build, whose versions are recorded in every run file.

### Amendment 3 — 2026-11-25, before any classifier was trained or any external image scored

Reason: the supervisor reviewed DEC-10 to DEC-22 (decision log, 2026-11-25) and changed the
analysis. Tag `paper1-protocol-v1.2` is the **submitted draft** that went to that review; this
amendment is the reviewed protocol (tag `paper1-protocol-v1.3`). At this date the NIH and NLM
images and CheXmask masks had been downloaded and lung segmentation could be trained; TBX11K
had not been downloaded, no classifier had been trained and no external image had been scored.
Segmentation (Amendment 2) is unaffected. Where an item below changes Sections 1-10 or
Amendments 1-2, this amendment governs. Before any external image is scored, v1.3 is deposited
on OSF or Zenodo for an independent timestamp, and its DOI is added to the Status row.

Each item gives the old text, the new rule and the reason.

1. **RQ1 primary estimand (Sections 1 and 5; DEC-11).**
   - Old: AUROC difference, lung crop minus full image, DenseNet-121, on the pooled external
     sets (Shenzhen, Montgomery, Pakistani); DeLong test, two-sided, alpha 0.05.
   - New: the paired AUROC difference (lung crop minus full image), DenseNet-121, estimated
     separately on Shenzhen and on Montgomery, then combined by a fixed-effect inverse-variance
     weighted mean of the two site-level differences (no random effects with two sites). Each
     site-level difference is the mean over the 5 seeds of the per-seed paired difference. The
     95% CI comes from a two-level bootstrap: resample seeds, then images within each site
     (stratified by class, 2,000 resamples, seed 2027); the variance of each site's
     difference for the weights comes from the same bootstrap. Supporting: per-seed paired
     DeLong tests. Secondary: the difference-in-differences, (internal AUROC minus external
     AUROC) for full images minus the same for lung crops, per site and combined. The Pakistani
     set is not pooled (item 8).
   - Reason: pooling sites with different scanners, prevalence and reference standards mixes
     site effects with the crop effect; a test on one trained model ignores seed variance.
2. **Seeds and backbones (Section 4 item 4; Amendment 1 item 8).**
   - Old: seeds 13, 42 and 2027 for every configuration; results from the per-image mean of the
     three seeds' probabilities.
   - New: DenseNet-121 (both inputs) is trained with **5 seeds: 13, 42, 2027, 7 and 99**.
     EfficientNet-B0 and MobileNetV3-Large are exploratory and keep seeds 13, 42 and 2027. RQ1
     uses per-seed AUROCs (item 1). Calibration, the operating point, abstention and the
     quality gate use the per-image mean of the 5 DenseNet-121 lung-crop seeds, the model that
     would be deployed.
   - Reason: the primary statistic averages over seeds, so seed variance must be estimated with
     more than three seeds; the other backbones answer no confirmatory question.
3. **Reference standard and TBX11K images (Section 2; Section 3 items 1-2; Amendment 1
   item 7; DEC-10).**
   - Old: positive = active or latent TB; TBX11K official training and validation sets; external
     images that duplicate TBX11K images removed from the external set.
   - New: TBX11K's "latent" category is called **inactive (healed) TB** everywhere; it means
     healed lesions, not latent TB infection. RQ1 positive: any image with an active or inactive
     TB label; negative: healthy plus sick-but-not-TB. Key secondary: active TB (active-only plus
     active-and-inactive) against all negatives, with inactive-only images left out. Internal
     metrics are also reported with healthy-only negatives, to mirror the external sets. Only the
     8,400 labelled trainval images are used (6,600 official training, 1,800 official
     validation); images under `imgs/extra/` are never used. Any TBX11K image within Hamming
     distance 4 of a Shenzhen or Montgomery image is removed from every TBX11K split, so the
     two NLM sets stay complete; the counts are reported. Pakistani images that duplicate a
     TBX11K image are still removed from the Pakistani set and counted.
   - Reason: the word "latent" misleads clinical readers; the external sets have healthy
     negatives only; removing overlap on the training side keeps the external sets as
     published.
4. **Operating point and abstention (Section 4 item 7; Section 6; Amendment 1 item 6;
   DEC-12).**
   - Old: threshold = the highest threshold with at least 90% sensitivity on the calibration
     split; abstention band = the narrowest band with selective error at most 10% and coverage
     at least 50%; no recalibration on external sets.
   - New:
     - Everything is fitted on the calibration split (disjoint from model selection) with the
       **active-TB** definition, and frozen, with the SHA-256 of the frozen file recorded,
       before any external image is scored. Abstaining means **refer for confirmatory testing**.
     - Threshold: the highest threshold with at least 90% sensitivity for active TB.
     - Band: candidate bands are symmetric around the threshold in calibrated probability,
       half-widths 0 to 0.5 in steps of 0.005. Primary selective risk: the false-negative rate
       among answered TB cases. A band is accepted when the one-sided 95% Clopper-Pearson upper
       bound of that rate is at most 10% (Learn-then-Test with fixed-sequence testing, delta
       0.05, from the widest band towards narrower ones, stopping at the first band not
       accepted). The narrowest accepted band with coverage of at least 50% is used. If none is
       accepted, the band with coverage of at least 50% and the lowest upper bound is used and
       the target is reported as not met.
     - Also reported: overall error among answered cases, sensitivity counting referrals as
       positive, specificity and the referral rate.
     - The guarantee assumes exchangeability and is not expected to hold under external shift.
       How far it breaks per site is a reported RQ4 finding.
     - External results at the frozen threshold and band are primary. Secondary: site
       recalibration, in which temperature, threshold and band are refitted with the same rules
       on a random half of each external site (stratified by class, seed 2027) and evaluated on
       the other half. The model is never retrained.
   - Reason: missing TB is the harm that matters, so the risk is the false-negative rate; a
     point estimate on a finite calibration split is not a bound.
5. **WHO comparison (Section 5).**
   - Old: reported against the WHO screening target (sensitivity above 90%, specificity above
     70%).
   - New: compared descriptively with the WHO 2014 target product profile for a community-based
     triage test (sensitivity above 90%, specificity above 70%). Not WHO approval, and not
     measured against the profile's bacteriological reference standard.
   - Reason: the profile assumes a bacteriological reference; these labels are radiological or
     undocumented.
6. **Zones (Section 4 item 5; Section 1 RQ3; Amendment 1 item 1; DEC-13).**
   - Old: a zone is positive when TBX11K boxes cover at least 10% of it; RQ3 is per-zone kappa
     and the mean absolute error of the count.
   - New: each lung mask is split into upper, middle and lower thirds of its height (the Timika
     convention, Ralph et al., Thorax 2010). A zone is involved when the **active-TB boxes
     intersected with the lung mask** cover at least 10% of the zone's mask area; sensitivity
     analyses at 5, 20, 30 and 50%. Inactive-TB boxes form a separate channel. A 40-image
     radiologist pilot, disjoint from the RQ3 test set, only checks the rule; any change is a
     dated amendment made before RQ3 reading. RQ3 reports per-zone Cohen's kappa with bootstrap
     CIs, PABAK and the prevalence per zone, on at least 150 images read blind to the model's
     output. The mean absolute error of the 0-6 count stays as a secondary measure.
   - Reason: boxes spill outside the lungs; healed lesions are not active disease; kappa alone
     misleads when a zone is rarely involved.
7. **Multiplicity, sample size and power (Section 5).**
   - Old: Holm across the three external sets for per-set tests; "no power claim is made".
   - New: RQ1 is the only confirmatory question. RQ2-RQ4 are secondary, Holm-adjusted within
     each RQ family, or labelled exploratory. A simulation-based power check is added to this
     section, as a dated note, before any classifier is trained. It uses the published sizes of
     Shenzhen (336 TB, 326 normal) and Montgomery (58 TB, 80 normal), binormal score models
     over a stated range of AUROCs and crop-to-full correlations, 5 seeds, and the estimator and
     bootstrap of item 1. It reports power for true differences of 0.02, 0.03 and 0.05.
   - Reason: one primary test needs no correction across RQs; the reader needs to know what
     difference the external sets can detect.
8. **The Pakistani set (Sections 2, 6 and 9; DEC-22).**
   - Old: an external test pooled into RQ1; unknown label confirmation reported as a
     limitation.
   - New: a secondary external test, reported separately and never used for training or
     threshold setting. Unless the depositors answer (reminders at 2 and 4 weeks), the paper
     states: "The label source and reference standard of this dataset are undocumented."
     Pre-specified checks: a pHash duplicate search against TBX11K, Shenzhen and Montgomery;
     image size, border and intensity distributions by class; a shortcut probe (a classifier on
     border and intensity features only) whose AUROC is reported; every result with and without
     border cropping. Prevalence is 82.9%, so AUPRC is inflated and specificity rests on 514
     normal images. The 2026 preprint (medRxiv, not peer reviewed) is cited for its probes:
     frozen features 0.569, purpose-built classifier 0.761, label-only 1.000, intensity-only
     0.988.
   - Reason: the preprint's probes suggest the labels can be predicted from non-clinical image
     properties, so a high AUROC there may measure a shortcut.
9. **Ethics for Paper 1 (Section 8; DEC-21).** A written IUB determination that Paper 1 (public
   de-identified datasets and a radiologist's reading) is not human-subjects research, or is
   exempt, is obtained before the RQ3 reading.

### Amendment 4 — 2026-11-25, before any classifier was trained or any external image scored

Reason: writing the code for Amendment 3 (`engine-x-code-v0.3`) needed details that Amendment 3
left open. They were set by Claude under Saad's delegation, are listed here for the supervisor,
and are fixed before any choice could be made after seeing data. Tag `paper1-protocol-v1.4`.

1. **TB types.** A TBX11K TB image with at least one active-TB box is active TB; one whose boxes
   are all inactive is inactive TB; any other TB image (boxes of unstated type, such as
   TBX11K's "PulmonaryTuberculosis", or none) is TB of unstated type. It is positive for RQ1 and
   left out of the active-TB analyses. External TB labels are TB of unstated type. Only the
   official list files are read, so `imgs/extra/` is never opened.
2. **What is fitted on what.** The TB temperature is fitted on every calibration image with the
   any-TB labels the model was trained on; the threshold and band use the active-TB images.
   Freezing averages all of a backbone's protocol seeds (5 for DenseNet-121, 3 for the
   exploratory backbones, which are frozen the same way); the pipeline refuses other seeds.
   Site recalibration (Amendment 3 item 4) uses any-TB labels, since external sets have no TB
   type.
3. **Zones.** The zone head is trained on the active-TB zones. Inactive-TB zones are recorded for
   every image and reported; boxes of unstated type are not used for zones.
4. **Pakistani set.** The class is the image's top folder (a name containing "normal", or "tb" or
   "tuberculosis"); the counts must match the dataset page (2,494 TB, 514 normal) or the run
   stops. Images within Hamming distance 4 of a TBX11K, Shenzhen or Montgomery image are removed
   and listed; duplicate groups within the set are reported. **Border check:** the outer 5% of
   each side is set to black before scoring (blanked rather than cut, so the lung-crop boxes
   stay valid); results are reported with and without it. **Shortcut probe:** features are
   image size (rows, columns, aspect ratio), the outer 5% border (mean, standard deviation,
   share of pixels at or below 0.02 and at or above 0.98) and intensity (mean, standard
   deviation, 1st, 50th and 99th percentiles); an L2-regularised logistic regression (lambda 1,
   standardised features) with 5-fold stratified cross-validation at seed 2027 gives the
   out-of-fold AUROC, for all features and for each group alone.
5. **RQ1 computation.** In each bootstrap resample the seed draw is shared by every site (the
   same models score every site) and images are drawn within each site by class. A site's
   variance is the variance of its bootstrap values; the combined CI is the percentile interval
   of the weighted combination; a two-sided p-value from the normal approximation (standard
   error the square root of one over the summed weights) is reported alongside. The
   difference-in-differences is computed per seed, then averaged.
6. **Power check (Amendment 3 item 7).** Scenarios: full-image AUROC 0.85 and 0.90; true
   differences 0.02, 0.03 and 0.05; crop-to-full correlation 0.5 and 0.8; 90% of score variance
   shared across seeds. 200 simulated studies per scenario with 300 bootstrap resamples each
   (the real analysis uses 2,000); power is the share of studies whose combined 95% CI lies
   above zero. Results: [`rq1_power.json`](../results/rq1_power.json) and the note below.
7. **Zone agreement.** PABAK is twice the observed agreement minus one; the kappa CI is a
   bootstrap by image (2,000 resamples, seed 2027). When both readings are constant and equal,
   kappa is reported as 1.

**Power check result (2026-11-25, before any classifier was trained).** Share of simulated
studies whose combined 95% CI excluded zero ([`rq1_power.json`](../results/rq1_power.json)):

| Full-image AUROC | Crop-full correlation | Difference 0.02 | 0.03 | 0.05 |
| --- | --- | --- | --- | --- |
| 0.85 | 0.5 | 32% | 64% | 97.5% |
| 0.85 | 0.8 | 54% | 91.5% | 100% |
| 0.90 | 0.5 | 47% | 80% | 100% |
| 0.90 | 0.8 | 75% | 98.5% | 100% |

The external sets can reliably detect a true gain of 0.05 from cropping, often 0.03, and not
reliably 0.02. A non-significant RQ1 result is therefore read only through its CI (which
differences it rules out), never as evidence of no difference.
