# Paper 1: CLAIM 2024 reporting map

CLAIM 2024 (Tejani et al., *Radiology: Artificial Intelligence* 2024;6(4):e240300) is the
reporting guideline named in the protocol. Each item is answered Yes, No or Not applicable.

**Item numbers are not filled in yet.** The official checklist (the article's Word appendix)
could not be read on 2026-11-28: pubs.rsna.org refused automated access (HTTP 403), the PubMed
Central copy (PMC11304031) showed a browser check, and the EQUATOR Network site did not resolve.
No item is reconstructed from memory. Before submission, download the official checklist, copy
each item's number and wording into the first column, and check every row against it.

The table maps the parts of this study that CLAIM's manuscript sections ask about to where they
are reported. Status: **done** (in the Methods draft), **pending** (needs results or an outside
step), **n/a** (to be confirmed against the official item wording).

| CLAIM section | What this study reports | Where | Status |
| --- | --- | --- | --- |
| Title and abstract | AI method, task (TB screening, zones), external testing, research-only status | Title in [Methods draft](methods_draft.md); abstract after results | pending |
| Introduction | Clinical problem (TB burden, screening gap), why lung cropping and abstention, RQ1-RQ4 | [Introduction draft](introduction_draft.md) | draft; citations to verify |
| Study design | Retrospective, pre-registered, confirmatory RQ1 and secondary RQ2-RQ4 | Methods 2.1 | done |
| Data sources | Every dataset, licence, role, download provenance (SHA-256 manifests) | Methods 2.2 | done |
| Eligibility and exclusions | Labelled trainval only, `imgs/extra/` never used, near-duplicates and NLM matches removed, mask-check rejections | Methods 2.2, 2.5, 2.7 | done |
| Data preprocessing | Grayscale, letterbox 512, ImageNet normalisation, no flips | Methods 2.6 | done |
| De-identification | Public de-identified datasets only; no patient data | Methods 2.1, 2.13 | done |
| Missing data | Failed masks counted as quality rejections; undocumented Pakistani reference standard | Methods 2.4, 2.7 | done |
| Reference standard | Image class and TB boxes, TB types, rationale for "inactive (healed)" | Methods 2.2, 2.3 | done |
| Annotation of the reference standard | TBX11K and NLM labels as published; radiologist reading for RQ3 (blind reading IDs, key kept from the reader, active TB per zone, at least 150 images after a 40-image pilot; [reading guide](zone_reading_guide.md)) | Methods 2.3, 2.12 | done; image counts await approval; RQ3 reading pending |
| Data partitions | Sizes, stratification, seed, unit (image), no patient IDs | Methods 2.5 | done |
| Data flow figure | 8,400 → 7,172 TBX11K images, external sets | Methods 2.5 (numbers) | figure pending |
| Model | Architectures, heads, initialisation, seeds | Methods 2.7, 2.8 | done |
| Training | Optimiser, schedule, epochs, batch, early stopping, augmentation, hardware, software versions | Methods 2.8 | done |
| Model selection | Model-selection AUROC, patience 5; segmentation on CheXmask validation Dice | Methods 2.7, 2.8 | done |
| Ensembling | Mean of seed probabilities for the deployed model | Methods 2.9 | done |
| Calibration and operating point | Temperature scaling, threshold, Learn-then-Test band, freezing | Methods 2.9 | done |
| Evaluation metrics | AUROC, sensitivity/specificity, ECE, Brier, AURC, kappa, PABAK | Methods 2.12 | done |
| Statistical methods | Two-level bootstrap, fixed-effect combination, DeLong, Holm, power simulation | Methods 2.12 | done |
| Robustness and failure analysis | Ablations, quality gate, shortcut audit, lungs-masked-out test, Pakistani checks | Methods 2.4, 2.10, 2.12 | done; results pending |
| External testing | Run-once rule, frozen thresholds, site recalibration as secondary | Methods 2.11 | done; runs pending |
| Explainability | Six-zone map as a weak-label estimate, checked against a radiologist | Methods 2.8, 2.12 | done |
| Results: data | Flow of images, demographics (not available in these public sets) | Methods 2.5; results | pending |
| Results: performance | All metrics with 95% CIs, internal and per external site | Results | pending |
| Results: failure analysis | Quality rejections, abstentions, misclassified examples | Results | pending |
| Discussion | Limitations, implications, generalisability | Methods "Limitations"; discussion | pending |
| Registration and protocol | Git tags `paper1-protocol-v1` to `v1.4`; OSF or Zenodo DOI | Methods 2.1 | DOI pending |
| Data and code availability | Public datasets; code at the project repository and tag | Methods 2.13 | statement pending |
| Funding and conflicts | None declared yet | Front matter | pending |
