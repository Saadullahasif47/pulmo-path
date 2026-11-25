# Running Engine X training on Kaggle

The notebook [`engine_x_kaggle.ipynb`](engine_x_kaggle.ipynb) runs Stage 2 ML-1 and ML-2 on
Kaggle's free GPU, using **public datasets only** (plan Section 10.4). It clones the reviewed code
at the tag `engine-x-code-v0.4` and runs `python -m xray.train.cli` step by step. Every result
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

## First session

1. Run every cell from the top through section 4b: code, downloads, frozen splits, lung
   segmentation (about 2 hours) and packing. Every step prints one line per epoch as it goes
   (`python -u`), so a long cell with new lines appearing is working, not stuck.
2. Check that `seg/seg_eval.json` shows `"target_met": true` (Dice at least 0.95 on Montgomery).
   If it does not, stop and report it: the plan's target was missed and that is reported, not
   tuned away.
3. Train as many section 5 runs as the session allows, then save a version (section 6):
   *Save Version*, *Quick Save*, and under *Advanced Settings* choose to save the output.

Bulky data (images, the code) stays in `/tmp/lungguard`, outside `/kaggle/working`, so a saved
version holds only the results and two data archives in `carry/` (about 8 GB, under Kaggle's
20 GB output limit, and few files).

## Later sessions

1. Import the notebook (or reuse it), then *Add Input*, *Your Work*, and pick this notebook's
   **latest** saved version. Attach only one version.
2. Run sections 1 and 1b. Section 1b checks the archives' SHA-256, unpacks them and restores the
   lung model, splits, records and every earlier run, then says "skip to section 5". Sections
   2-4b skip themselves if run.
3. Train the next runs in section 5, then save a version again (section 6). Each version keeps
   all runs so far.

There are 22 runs: first the 10 primary ones (DenseNet-121, full and crop, seeds 13, 42, 2027, 7
and 99), then the 12 exploratory ones (EfficientNet-B0 and MobileNetV3-Large, full and crop,
seeds 13, 42 and 2027). Kaggle gives about 30 GPU hours a week.

Download `runs/*/run.json` and the `.npz` score files and share them. Calibration, the operating
point, abstention and every metric are computed from them with the tested `xray` code, never
inside the notebook ([results guide](../results/README.md)).

## What the notebook will not do

- Use patient data, or anything outside the source register.
- Score the internal test or any external set. Those run once, after the protocol's thresholds
  are frozen (protocol Sections 5-6).
- Commit model weights: they stay in the Kaggle outputs.
