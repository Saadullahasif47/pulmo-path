# Paper 1 results

Score files from the Kaggle notebook (`runs/*/*.npz`, `run.json`) arrive in
`ml/results_incoming/`, which git ignores. They are analysed with the tested `xray` code only:

1. **Freeze** each backbone x input on the calibration split (three seeds averaged):

   ```sh
   uv run --locked python -m xray.analysis.cli freeze --backbone densenet121 --mode crop \
     --calibration ml/results_incoming/densenet121-crop-*/calibration.npz \
     --out ml/results/frozen/densenet121-crop.json
   ```

2. **Commit the frozen files** (`ml/results/frozen/`) in their own pull request *before* any
   internal or external test set is scored. The commit date proves the order (protocol
   Sections 5-6).
3. **Evaluate** a frozen point on a scored set, and **compare** lung crop with full image
   (RQ1) with `evaluate` and `compare`. Reports go to `ml/results/reports/`, poor results
   included.
