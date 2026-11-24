# ADR-004: Machine-learning code structure (Engine X)

| Field | Value |
| --- | --- |
| Status | Accepted |
| Date | 2026-11-24 |
| Plan reference | Sections 5.4, 5.6, 9 (`ml/xray/`), 10.4; Paper 1 protocol v1 |

## Context

Paper 1 needs reproducible data handling, metrics, calibration and abstention that follow the
frozen protocol exactly, plus deep-learning training on a GPU. This laptop has no GPU; training
runs in a free Kaggle or Colab notebook on public data only (Section 10.4). PyTorch is about 1 GB
per platform: locking it in the shared `uv.lock` would make every CI job download it.

## Decision

1. **`ml/` is a uv workspace member, `lungguard-ml`, importable as `xray`** (the Section 9
   layout: `xray/data`, `seg`, `quality`, `tb`, `zones`, `uncertainty`, `photo`,
   `export_onnx`). Its locked dependencies are light: NumPy, SciPy and Pillow.
2. **Everything that decides a result is plain, typed NumPy code** in that package, tested in CI
   with known answers: manifests, duplicate removal, splits, lung-mask checks and zones, weak
   labels, metrics and statistical tests, calibration, the operating point, abstention and the
   quality measures. Notebooks never re-implement these; they import them.
3. **PyTorch code** (models, training loops, ONNX export) lives in the same package but is
   imported only inside training entry points. It uses the PyTorch build of the notebook image,
   and each run records the exact PyTorch, CUDA and package versions in its manifest
   (Section 5.6). A CPU-only check of that code runs in CI with a hash-pinned PyTorch wheel.
4. **No data, images or weights in git.** Only file manifests (SHA-256 per file), split files
   and model cards are committed.

## Consequences

- The numbers in Paper 1 come from code that CI tests on every change; the GPU notebook only
  produces model scores.
- Notebook runs are not bit-for-bit reproducible across GPU builds. Fixed seeds, recorded
  versions and the three-seed average (protocol Section 4) keep results comparable.
