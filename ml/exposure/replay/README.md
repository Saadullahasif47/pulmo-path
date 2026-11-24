# Smog replay dataset (Step 0.15)

Real historical air quality for the expo replay and the Paper 2 replay evaluation (decision
DEC-15). Built with `python -m app.workers.replay_build --out ml/exposure/replay`; every value
passed the same validator as live ingestion (`aq-validator-0.1.0`).

| Item | Value |
| --- | --- |
| Days | Every day from 1 November to 31 January of 2023-24, 2024-25 and 2025-26, by the calendar in Pakistan (UTC+5): 276 days per city, none hand-picked |
| Places | Lahore, Faisalabad and Multan, at fixed city points (never a user's location) |
| Source | Open-Meteo Air Quality API history: **model data** (CAMS global atmospheric composition, about 45 km grid), not station measurements |
| Licence | Free tier, non-commercial use only, with attribution (source register S11; a paid plan is needed before any commercial use, D9) |
| Files | `hourly.csv` (PM2.5 and PM10 per hour, UTC), `daily.csv` (daily means, hour counts, comparison with the Punjab 24-hour PM2.5 standard of 35 micrograms per cubic metre), `manifest.json` (provenance, counts, rules and SHA-256 of both CSV files) |
| Built | 2026-11-24: 40,176 values accepted, none rejected; 828 complete city-days |

## Rules

- A daily mean needs at least 18 of 24 hours (75% completeness); otherwise it is left empty.
- The 35 micrograms per cubic metre standard is a reference cut-off for grouping days in the
  analysis. It is not a clinical threshold and drives no advice.

## Limitations

- Model values on a 45 km grid smooth out local peaks; station data (OpenAQ, EPA Punjab) will be
  added and compared when available (DEC-15). Lahore stations often report higher peaks.
- Every replay shown at the expo is labelled as a replay of model data (gate G4).

Attribution (required by the source): "Air quality data: CAMS ENSEMBLE via Open-Meteo.com".
