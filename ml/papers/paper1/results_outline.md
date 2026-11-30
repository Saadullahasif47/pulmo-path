# Paper 1 draft: Results (outline, no numbers yet)

| Field | Value |
| --- | --- |
| Status | **Outline, 2026-11-30.** Written before any test image was scored. Every number is filled in from `ml/results/paper1/` (made by `python -m xray.analysis.cli run-all`), never by hand, and reported whatever it shows |
| Frozen points | [`ml/results/frozen/`](../../results/frozen/README.md), committed before scoring |
| Order of reporting | The protocol's: RQ1 first (confirmatory), then RQ2-RQ4 (secondary), then ablations and limitations |

## 3.1 Data flow

From the logged runs: images per partition after duplicate removal (training 5,215, model
selection 580, calibration 550, internal test 827), lung-mask rejections per set, external set
sizes after duplicate checks. Source: split and records manifests; `run.json` of each run.

## 3.2 Lung segmentation

Montgomery held-out Dice (logged: mean 0.969, target 0.95 met; 138 images).

## 3.3 RQ1 (confirmatory): lung crop against full image on external sites

From `reports/rq1.json`:

- the combined paired AUROC difference (crop minus full image), its 95% two-level bootstrap CI
  and the two-sided p-value;
- each site's difference with its CI and weight;
- the per-seed DeLong tests as supporting evidence;
- the difference-in-differences against the internal test (secondary).

A non-significant result is read only through its CI.

## 3.4 Discrimination and operating point on every set

From `eval/*.json` and `summary.md`, any-TB view first, then active TB and healthy negatives
where a set supports them:

- AUROC with 95% CI;
- sensitivity and specificity at the frozen threshold;
- sensitivity at 70% specificity and specificity at 90% sensitivity, compared descriptively with
  the WHO triage target (not WHO approval; its reference standard is bacteriological).

## 3.5 Calibration (RQ2, part)

ECE and Brier score at the frozen temperatures; reliability diagrams (`reports/figures`).
Secondary: the site-recalibrated analysis on each external set.

## 3.6 Abstention and selective prediction (RQ4)

The frozen band, its coverage, referral rate, missed TB among answered TB cases with its upper
bound, risk-coverage curves and AURC per site. **State first:** the Learn-then-Test guarantee was
not met on calibration for any model, so the pre-specified fallback band was used (frozen points
README); how far the error goes on each site is the RQ4 finding.

## 3.7 Zones (RQ3)

Agreement against the weak labels on the internal test now. Agreement with the radiologist after
the approved reading (Study 4).

## 3.8 Exploratory backbones and ablations

EfficientNet-B0 and MobileNetV3-Large, crop and full image, on every set (labelled exploratory).
Quality gate on and off once it is frozen (fit split awaits the supervisor). Photo robustness
(RQ2) after the LungGuard-Photo capture.

## 3.9 Not yet available

- the Pakistani set (licence reply pending; DEC-22 checks before any result is read);
- LungGuard-Photo (allocation approval pending);
- the radiologist reading (image counts pending approval).
