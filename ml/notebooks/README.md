# Running Engine X training on Kaggle

The notebook [`engine_x_kaggle.ipynb`](engine_x_kaggle.ipynb) runs Stage 2 ML-1 and ML-2 on
Kaggle's free GPU, using **public datasets only** (plan Section 10.4). It clones the reviewed code
at the tag `engine-x-code-v0.3` and runs `python -m xray.train.cli` step by step. Every result
file records the protocol tag (`paper1-protocol-v1.4`) and the software versions.

## One-time setup (Saad)

1. **Kaggle account.** Sign up at kaggle.com, then in *Settings* verify your phone number. This
   unlocks the GPU and Internet access for notebooks.
2. **Read-only GitHub token** (the repository is private).
   - GitHub, then *Settings*, *Developer settings*, *Fine-grained tokens*, *Generate new token*.
   - Repository access: only `Lung-Guard-Ai`. Permissions: *Contents: Read-only*. Expiry: 30
     days.
   - Never paste the token into the notebook, chat or a file.
3. **New notebook.** On Kaggle, *Create*, then *New Notebook*, then *File*, *Import Notebook*,
   and choose `ml/notebooks/engine_x_kaggle.ipynb`.
4. **Notebook settings** (right-hand panel):
   - *Accelerator*: GPU (T4 x2 or P100).
   - *Internet*: on.
   - *Add Input*: search for **NIH Chest X-rays** (by the National Institutes of Health) and
     add it.
   - *Add-ons*, *Secrets*: add a secret named `GITHUB_TOKEN` holding the token from step 2.

The CheXmask CSV link is already in the first code cell. If TBX11K's Google Drive link says the
quota is exceeded, follow the comment in that cell.

## Each session

1. Run sections 1-4 once: code, downloads, frozen splits, lung segmentation. Check that
   `seg/seg_eval.json` shows `"target_met": true` (Dice at least 0.95 on Montgomery). If it does
   not, stop and report it: the plan's target was missed and that is reported, not tuned away.
   A notebook run with an older code tag (v0.2) must redo section 3 (splits) and the last cell
   of section 4 (`seg-predict`): the splits now leave out TBX11K images that match the NLM sets,
   and the records now carry the TB type and the active-TB zones. The trained lung model
   (`seg/unet.pt`) and the downloads can be kept.
2. Section 5 trains one configuration. Set `BACKBONE`, `MODE` and `SEED`, run it, then
   *Save Version*, *Quick Save*. Every step prints one line per epoch as it goes
   (`python -u`), so a long cell with new lines appearing is working, not stuck. There are 22 configurations: first the 10 primary ones
   (DenseNet-121, full and crop, seeds 13, 42, 2027, 7 and 99), then the 12 exploratory ones
   (EfficientNet-B0 and MobileNetV3-Large, full and crop, seeds 13, 42 and 2027). Spread them
   over several sessions; Kaggle gives about 30 GPU hours a week.
3. Download `runs/*/run.json` and the `.npz` score files and share them. Calibration, the
   operating point, abstention and every metric are computed from them with the tested `xray`
   code, never inside the notebook ([results guide](../results/README.md)).

## What the notebook will not do

- Use patient data, or anything outside the source register.
- Score the internal test or any external set. Those run once, after the protocol's thresholds
  are frozen (protocol Sections 5-6).
- Commit model weights: they stay in the Kaggle outputs.
