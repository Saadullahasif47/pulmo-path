# Dataset acquisition plan (Stage 2, ML-1)

Images are never committed. Each set is downloaded from its registered source into the training
environment (a free Kaggle or Colab notebook for these public sets only, Section 10.4), with a
SHA-256 manifest of every file committed under `ml/data/manifests/`.

| Set | Source (register) | Size checked 2026-11-24 | Use (protocol v1) |
| --- | --- | --- | --- |
| Shenzhen | NLM LHNCBC, `data.lhncbc.nlm.nih.gov/public/Tuberculosis-Chest-X-ray-Datasets/` (S2) | 662 PNG images, 3.77 GB | External test; masks for held-out Dice |
| Montgomery | Same (S2) | 138 PNG images, 0.61 GB, plus manual lung masks | External test; masks for held-out Dice |
| Pakistani TB set | Mendeley Data, doi:10.17632/8j2g3csprk.3 (S3) | 3,008 resized images; size measured at download | External test only |
| TBX11K | Project page and repository (S1) | Measured at download | Training, validation, calibration, internal test |
| CheXmask masks | PhysioNet, doi:10.13026/3705-zg36 (S4) | Measured at download | Segmentation training |
| NIH ChestX-ray14 images (subset with CheXmask masks) | NIH Clinical Center (S17, verify first) | Measured at download | Segmentation training |

This laptop has no NVIDIA GPU and about 19 GB free, so training runs in the notebook
environment. A notebook account is created by Saad; no patient data ever goes to a free notebook.
