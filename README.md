# LungGuard AI

LungGuard AI is a final-year-project research prototype. It aims to read a chest X-ray
(digital, or a phone photo of the film) to estimate which lung zones the model marks,
combine that with a person's TB history, symptoms and peak flow into a lung vulnerability
profile, and use that profile to help adults (18+) in Punjab compare options for going
outdoors during smog. Every result carries a reliability state, in Urdu or English.

## Status

- **Research prototype.** Nothing in this repository is for use with real patients or the
  public. Each module is released only after its gate in the master plan is passed.
- **Track A regulatory status: pending DRAP/MDB.** It stays undetermined until DRAP/MDB
  replies in writing.
- **Track B (X-ray research modules): research only.** These modules run on public,
  licence-cleared images in a clearly labelled research view. They give a research
  screening result and a zone map, never a diagnosis.
- Clinical thresholds stay `PENDING_CLINICIAN_REVIEW` until the partner pulmonologist
  signs them.

## Source of truth

The plan for this project is
[`docs/MASTER_PLAN_v2.1.1.pdf`](docs/MASTER_PLAN_v2.1.1.pdf) (LungGuard AI — Ultimate
Master Plan v2.1.1). Its build progress tracker (Section 18) is kept up to date in
[`docs/MASTER_PLAN.md`](docs/MASTER_PLAN.md).

## Planned stack

React Native + Expo (TypeScript) · FastAPI (Python 3.12) · PostgreSQL 16 + PostGIS ·
Redis 7 · scikit-learn/XGBoost + PyTorch · ONNX Runtime · Hetzner + Coolify.
The repository layout follows Section 9 of the master plan and is created at Step 0.12.

## Contributing

There is one developer. Changes go through a pull request with a green CI quality gate
(master plan Section 15.4). Datasets, medical images, model weights and secrets are never
committed.
