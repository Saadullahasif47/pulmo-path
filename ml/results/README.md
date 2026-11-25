# Paper 1 results

Score files from the Kaggle notebook (`runs/*/*.npz`, `run.json`) arrive in
`ml/results_incoming/`, which git ignores. They are analysed with the tested `xray` code only
(protocol v1 with Amendments 1-4, tag `paper1-protocol-v1.4`).

1. **Freeze** each backbone x input on the calibration split. All the backbone's protocol seeds
   are needed and averaged: 5 for DenseNet-121 (13, 42, 2027, 7, 99), 3 for the exploratory
   backbones. The threshold and abstention band use the active-TB definition.

   ```sh
   uv run --locked python -m xray.analysis.cli freeze \
     --calibration ml/results_incoming/densenet121-crop-*/calibration.npz \
     --out ml/results/frozen/densenet121-crop.json
   ```

   The command prints the file's SHA-256.
2. **Commit the frozen files** (`ml/results/frozen/`, with their SHA-256 in the commit message)
   in their own pull request *before* any internal or external test set is scored. The commit
   date proves the order (protocol Sections 5-6).
3. **Evaluate** a frozen point on a scored set with `evaluate` (add `--recalibrate` on an
   external set for the secondary site-recalibrated analysis).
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

Reports go to `ml/results/reports/`, poor results included.

## Already here

- [`rq1_power.json`](rq1_power.json): the RQ1 power simulation (Amendment 3 item 7), run on
  2026-11-25 before any classifier was trained, with `python -m xray.analysis.cli power`.
