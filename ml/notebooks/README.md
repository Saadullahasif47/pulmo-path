# Running Engine X training on Kaggle

The notebook [`engine_x_kaggle.ipynb`](engine_x_kaggle.ipynb) runs Stage 2 ML-1 and ML-2 on
Kaggle's free GPU, using **public datasets only** (plan Section 10.4). It clones the reviewed code
at the tag `engine-x-code-v1.0` and runs `python -m xray.train.cli` step by step. Every result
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

1. *Save Version*, then *Save & Run All (Commit)*, then *Save*. Kaggle runs every cell in the
   background (up to 12 hours; the browser can be closed) and keeps everything in
   `/kaggle/working` as that version's output. The first run takes about 3-5 hours: downloads,
   splits, the lung model and packing. It trains no classifier, so it stays well inside Kaggle's
   12-hour limit.
   Do not use an interactive session for this: it stops when Kaggle asks "are you still there?"
   and nobody answers, and everything in it is lost.
2. Follow it under *View Active Events* (bottom left) or open the version's log. Every step
   prints its progress line by line. Section 3 also prints how many TBX11K images were removed
   as near-duplicates and as matches of Shenzhen or Montgomery: send those three numbers. If anything fails, the notebook stops at that cell with a
   message saying what went wrong (for example a missing GPU, the TBX11K Drive quota, a missing
   NIH input or an expired token); send that message.
3. When it finishes, check that the log shows `'target_met': True` for the lung model (Dice at
   least 0.95 on Montgomery). If not, the notebook stops there by design: report it, the plan's
   target is reported, not tuned away.

Bulky data (images, the code) stays in `/tmp/lungguard`, outside `/kaggle/working`, so a saved
version holds only the results and two data archives in `carry/` (about 8 GB, under Kaggle's
20 GB output limit, and few files).

## Later sessions

A version saved with an older code tag can be resumed with a newer one when the decision log says
the data steps did not change (for example `engine-x-code-v0.5` to `v0.6`, which only lowers the
classifier's GPU memory, or `v0.6` to `v0.8`, which adds section 5b's quality gate inputs, or
`v0.8` to `v0.9`, which adds section 5c's test-set scoring, or `v0.9` to `v1.0`, which adds
section 7, Paper 1b); the notebook prints a note when the tags differ. To move to a newer notebook, *File*, *Import
Notebook* with the new `engine_x_kaggle.ipynb`, then attach the latest saved version as usual.

1. Open the notebook, then *Add Input*, *Your Work*, and pick this notebook's **latest**
   version. Remove the older one: attach only one version.
2. *Save Version*, *Save & Run All (Commit)*. Section 1b restores everything (checking the
   archives' SHA-256), sections 2-4b skip themselves, and section 5 trains the next runs that
   are not done yet, in protocol order, one after another. It starts a run only if it should end
   within `TIME_BUDGET_H` (11 hours; Kaggle stops a session at 12): the estimate is the slowest
   run so far in the session plus 15% (2 hours before the first). At 1.6 hours per DenseNet-121
   run that is six runs per session. Nothing needs changing between sessions; to train one
   particular run only, set `ONLY` in section 5.
3. The end of the log says which runs are done and which one is next. A run whose score files
   already exist is never retrained. Each version keeps all runs so far, so the next session
   attaches the newest one.

There are 22 runs, in this order: the 10 primary ones (DenseNet-121, crop then full image, seeds
13, 42, 2027, 7 and 99), then the 12 exploratory ones (EfficientNet-B0 and MobileNetV3-Large,
crop then full, seeds 13, 42 and 2027). Kaggle gives about 30 GPU hours a week, so the primary
runs take two sessions.

Download `runs/*/run.json` and the `.npz` score files and share them. Calibration, the operating
point, abstention and every metric are computed from them with the tested `xray` code, never
inside the notebook ([results guide](../results/README.md)).

## What the notebook will not do

- Use patient data, or anything outside the source register.
- Score the internal test or any external set. Those run once, after the protocol's thresholds
  are frozen (protocol Sections 5-6).
- Commit model weights: they stay in the Kaggle outputs.

## Test sets (section 5c, code v0.9)

Once every classifier run is finished and the code version contains the committed frozen
operating points (`ml/results/frozen/`, PR "Freeze the six Paper 1 operating points"), section 5c
finds the lungs in the Shenzhen and Montgomery images once and scores every run on the TBX11K
internal test and both external sets. With an older code tag it prints that the test sets wait
and does nothing, so the order (freeze, commit, then score) is enforced by the code itself. The
next `lungguard_runs.zip` then also holds each run's `internal_test.npz`, `shenzhen.npz` and
`montgomery.npz`.

## Paper 1b (section 7, code v1.0)

Section 7 runs only once all 22 Paper 1 runs are finished and the code holds the frozen
[Paper 1b protocol](../protocols/paper1b_protocol_v1.md) (tag `paper1b-protocol-v1`). Nothing
needs setting: attach the latest saved version, import the v1.0 notebook, *Save & Run All*.

1. Once: it finds the lungs in the Shenzhen and Montgomery images (unless section 5c already
   did), divides each set 70/15/15 into training, selection and calibration (`partition-source`),
   and builds the three folds (`combine-sources`): F-S (TBX11K + Montgomery), F-M (TBX11K +
   Shenzhen) and F-all (all three). These are carried to later sessions.
2. Then the 27 runs, arm B on every fold first, then C, then D, seeds 13, 42 and 2027, as many as
   fit in the session (same time rule as section 5; about six per session, so about five
   sessions). Arm D installs `torchxrayvision==1.5.7` to fetch its starting weights, so Internet
   must be on.
3. Download `results/lungguard_p1b_runs.zip` (scores, run files and fold definitions; never the
   weights) and share it, as with Paper 1.

Section 7 scores only the selection and calibration partitions. The left-out sets (Shenzhen for
F-S, Montgomery for F-M) and the never-used sets are scored in a later code version, after each
fold's operating points are frozen and committed, as in Paper 1.

## Export the Paper 1 model for the app (`engine_x_export.ipynb`, CPU only)

This needs no GPU quota. It turns the five frozen Paper 1 classifiers (DenseNet-121, lung crop,
seeds 7, 13, 42, 99, 2027) and the lung model into ONNX files. Each file must pass a parity check
against the trained model.

1. *File*, *Import Notebook*, then choose `ml/notebooks/engine_x_export.ipynb`.
2. In the right-hand panel set *Accelerator* to **None** and turn *Internet* **on**. Under *Add-ons*,
   *Secrets*, attach `GITHUB_TOKEN`.
3. *Add Input*, *Your Work*, then pick the **latest** saved version of the training notebook.
4. *Save Version*, then *Save & Run All (Commit)*. It takes about 30 to 60 minutes.
5. Download `lungguard_model_onnx.zip` from the version's *Output* and give it to the
   maintainer. It holds the ONNX files and their manifests: no images and no PyTorch weights.
