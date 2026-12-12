# Pulmo-Path

An X-ray-Informed AI Framework for Lung Vulnerability Assessment and Smog Exposure Guidance.

Final Year Project, BS Software Engineering, The Islamia University of Bahawalpur ·
Supervisor: Dr Sunnia Ikram · Presented at the 4th AFS Venture Spark, MNS University

Pulmo-Path is a mobile app that reads a chest X-ray with AI, tracks daily lung health and
gives smog advice based on the user's own lungs, in English, Urdu and Roman Urdu.

<!-- markdownlint-disable MD033 -- screenshot row needs fixed widths -->
<p>
  <img src="docs/screenshots/home.jpg" width="19%" alt="Home: Lung Health Score with reasons">
  <img src="docs/screenshots/daily-check.jpg" width="19%" alt="Daily health check and 2-week trend">
  <img src="docs/screenshots/smog-advice.jpg" width="19%" alt="Smog advice personalised to lung health">
  <img src="docs/screenshots/emergency.jpg" width="19%" alt="Emergency 1122, works offline">
  <img src="docs/screenshots/language.jpg" width="19%" alt="Roman Urdu interface">
</p>
<!-- markdownlint-enable MD033 -->

## The problem

Pakistan has one of the world's five highest TB burdens. Many people are diagnosed late
because most districts have no radiologist to read a chest X-ray. In winter, smog hits
people with weak lungs the hardest, yet air-quality apps give everyone the same advice.

## What it does

- **AI chest X-ray screening.** Photograph an X-ray and get a TB screening score and a map
  of which of 6 lung zones show signs, in about 2 seconds on an ordinary laptop CPU.
- **Lung Health Score.** The X-ray, a 30-second daily symptom check, a lung profile and
  peak flow combine into one explainable 0–100 score, with the reason behind every point.
- **Personal smog advice.** Live air forecasts (CAMS) combined with the user's lung
  sensitivity: a TB patient and a healthy student get different advice for the same air.
- **Emergency 1122.** One tap, with first-aid steps; works offline.

## What makes it different

- X-ray findings directly shape air-pollution advice.
- Safe by design: it refuses blurry or unusual images, says "unclear" instead of guessing,
  and never gives a diagnosis. AI screens; doctors confirm.
- The evaluation protocol was frozen in git before testing, and the model is tested on
  hospitals it never saw.
- CPU only, no paid AI API, so a scan costs close to nothing.

## AI model

| | |
| --- | --- |
| Pipeline | U-Net lung crop → five DenseNet-121 models (different seeds) → averaged, calibrated score |
| Training data | TBX11K (~11,000 chest X-rays) |
| External tests | Shenzhen and Montgomery sets (U.S. National Library of Medicine) |
| Results | AUROC 0.999 on the held-out TBX11K test; 0.79 on Montgomery and 0.65 on Shenzhen (unseen hospitals) |
| Lung cropping | +0.064 AUROC on unseen hospitals |
| Serving | Exported from PyTorch to ONNX and run with ONNX Runtime on CPU |

The drop from 0.999 to 0.79 on an unseen hospital is the main lesson of this project and
the reason for the quality gate and the "unclear" result. Validation on Pakistani X-rays
is the next step.

## Tech stack

**Mobile:** React Native, Expo, TypeScript · **Backend:** FastAPI (Python) ·
**Database:** PostgreSQL + PostGIS, Redis · **AI:** PyTorch, ONNX Runtime, Kaggle GPUs ·
**Security:** AES-256-GCM encryption at rest, Argon2id, JWT, row-level security ·
**Quality:** GitHub Actions, Semgrep, gitleaks, 500+ automated tests

## Next steps

Validation on Pakistani X-rays, a hospital pilot, DRAP registration and on-device offline AI.

---

The sections below are for developers. Internally the project is still called LungGuard.

## About this repository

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

## Repository layout

The layout follows Section 9 of the master plan; each area has a README.

| Path | Contents |
| --- | --- |
| [`apps/mobile/`](apps/mobile/) | React Native + Expo app |
| [`services/api/`](services/api/) | Main FastAPI backend ([ADR-001](docs/adr/ADR-001-modular-monolith.md)) |
| [`services/tb/`](services/tb/) | Isolated TB research service ([ADR-002](docs/adr/ADR-002-tb-service-boundary.md)) |
| [`ml/`](ml/) | Model research code (no data or weights committed) |
| [`contracts/openapi/`](contracts/openapi/) | API contract snapshots |
| [`tests/`](tests/) | End-to-end, performance, security and contract tests |
| [`infra/`](infra/) | Local and deployment infrastructure |
| [`docs/`](docs/) | Plan, ADRs, regulatory, clinical, data-governance, security and other records |

## Development setup

Requires Python 3.12 with [uv](https://docs.astral.sh/uv/) 0.13.7, Node 24 (see `.nvmrc`) and
Docker. Dependencies resolve only from the locked files (`uv.lock`, `package-lock.json`).

```bash
uv sync --all-packages --all-groups        # Python toolchain and the API
npm ci                                     # mobile app (install scripts are disabled in .npmrc)
uv run pre-commit install                  # run the hooks before every commit
cp infra/.env.example infra/.env           # then set your own local passwords
docker compose -f infra/docker-compose.yml --env-file infra/.env up -d --wait
```

| Check | Command |
| --- | --- |
| Backend tests | `uv run pytest services/api/tests -m "not integration"` |
| Backend integration tests (needs Docker) | `uv run pytest services/api/tests -m integration` |
| Mobile tests | `npm test --workspace @lungguard/mobile` |
| All hooks on all files | `uv run pre-commit run --all-files` |

## Contributing

There is one developer. Changes go through a pull request with a green CI quality gate
(master plan Section 15.4). Datasets, medical images, model weights and secrets are never
committed.
