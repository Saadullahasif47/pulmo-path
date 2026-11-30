# Paper 1 results

Score files from the Kaggle notebook (`runs/*/*.npz`, `run.json`) arrive in
`ml/results_incoming/`, which git ignores. They are analysed with the tested `xray` code only
(protocol v1 with Amendments 1-4, tag `paper1-protocol-v1.4`).

0. **Check what arrived.** The notebook's section 6 writes one file, `results/lungguard_runs.zip`
   (every finished run's `run.json`, `selection.npz` and `calibration.npz`, with a SHA-256
   manifest; no model weights). Verify and unpack it:

   ```sh
   uv run --locked python -m xray.analysis.cli check-incoming \
     --zip lungguard_runs.zip --out ml/results_incoming
   ```

   It refuses a file whose hash differs or that the manifest does not list, and prints the runs
   present and the protocol runs still missing.

**All at once.** Once the zip with the test-set scores (code v0.9 or later) is checked and the
frozen points are committed, one step runs every analysis below (evaluate for all six frozen
points on the three test sets, RQ1, the report) and writes `summary.md`:

```sh
uv run --locked python -m xray.analysis.cli run-all \
  --incoming ml/results_incoming --frozen ml/results/frozen --out ml/results/paper1
```

It refuses to start, writing nothing, if any score file or frozen point is missing. The steps
it runs, one by one:

1. **Freeze** each backbone x input on the calibration split. All the backbone's protocol seeds
   are needed and averaged: 5 for DenseNet-121 (13, 42, 2027, 7, 99), 3 for the exploratory
   backbones. The threshold and abstention band use the active-TB definition.

   ```sh
   uv run --locked python -m xray.analysis.cli freeze \
     --calibration ml/results_incoming/densenet121-crop-*/calibration.npz \
     --out ml/results/frozen/densenet121-crop.json
   ```

   The command prints the file's SHA-256.

   **Freeze the quality gate** the same way, once the supervisor has chosen the split that fits
   the out-of-distribution model (decision log, 2026-11-29; recommended: `train`). It needs a zip
   from code v0.8 or later (`quality/selection.tsv` and each DenseNet-121 crop run's
   `train.npz`):

   ```sh
   uv run --locked python -m xray.analysis.cli freeze-gate \
     --measures ml/results_incoming/quality/selection.tsv \
     --selection ml/results_incoming/densenet121-crop-*/selection.npz \
     --fit-on ml/results_incoming/densenet121-crop-*/train.npz --fit-on-name train \
     --out ml/results/frozen/quality_gate.json \
     --models-out ml/results/frozen/ood_models.npz
   ```

   It prints the gate file's SHA-256. `ood_models.npz` holds each seed's embedding mean and
   precision (the deployed gate loads them; its SHA-256 is inside the gate file). It is about
   40 MB, so it goes into the model bundle, not into git.
2. **Commit the frozen files** (`ml/results/frozen/`, with their SHA-256 in the commit message)
   in their own pull request *before* any internal or external test set is scored. The commit
   date proves the order (protocol Sections 5-6).
3. **Evaluate** a frozen point on a scored set with `evaluate` (add `--recalibrate` on an
   external set for the secondary site-recalibrated analysis). The scored sets come from the
   notebook's section 5c (code v0.9 or later), which runs only with code holding the committed
   frozen points:

   ```sh
   uv run --locked python -m xray.analysis.cli evaluate \
     --frozen ml/results/frozen/densenet121-crop.json \
     --scores ml/results_incoming/densenet121-crop-*/shenzhen.npz \
     --set-name shenzhen --recalibrate --out ml/results/eval/densenet121-crop-shenzhen.json
   ```

4. **RQ1** with `rq1 --config rq1.json`, where the file names each site's per-seed score files:

   ```json
   {
     "sites": {
       "shenzhen": {"crop": ["...-13/shenzhen.npz", "..."], "full": ["..."]},
       "montgomery": {"crop": ["..."], "full": ["..."]}
     },
     "internal": {"crop": ["..."], "full": ["..."]}
   }
   ```

   The Pakistani set is never in this file: it is a secondary test, reported on its own.
5. **Pakistani-set checks** (DEC-22) before its results are read: `shortcut` on its split file,
   and `evaluate` on scores made with and without `cls-predict --border 0.05`.

6. **Tables and figures for the paper** with `report --config report.json --out ml/results/reports`.
   The configuration names the two frozen points (crop, full) and each set's per-seed score files,
   plus the `rq1` output; paths are relative to the configuration file:

   ```json
   {
     "frozen": {"crop": "frozen/densenet121-crop.json", "full": "frozen/densenet121-full.json"},
     "sets": {
       "internal_test": {"crop": ["..."], "full": ["..."]},
       "shenzhen": {"crop": ["..."], "full": ["..."]},
       "montgomery": {"crop": ["..."], "full": ["..."]}
     },
     "rq1": "reports/rq1.json"
   }
   ```

   It writes `results_tables.md` (every set, input and label view at the frozen operating point,
   and the RQ1 table), `results.json` and SVG figures (ROC, risk-coverage, reliability). Every
   number comes from `evaluate` and `rq1`; rerunning gives identical files (Section 10.4 VERIFY).

Reports go to `ml/results/reports/`, poor results included.

## Already here

- [`paper2/weight_stability.md`](paper2/weight_stability.md) and `.json`: Paper 2 groundwork, how
  often the planner's lowest-index option and whole ranking survive the activity-weight ranges of
  the Engine A spec (Section 8), on all 828 replay city-days, made on 2026-11-28 with
  `python -m app.workers.replay_weight_stability`. Pre-specified in that file before the run.

- [`rq1_power.json`](rq1_power.json): the RQ1 power simulation (Amendment 3 item 7), run on
  2026-11-25 before any classifier was trained, with `python -m xray.analysis.cli power`.
