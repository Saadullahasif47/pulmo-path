# Smog replay dataset (Step 0.15)

Real historical air quality for the expo replay and the Paper 2 replay evaluation (decision
DEC-15). Built with `python -m app.workers.replay_build --out ml/exposure/replay`; every value
passed the same validator as live ingestion (`aq-validator-0.1.0`).

| Item | Value |
| --- | --- |
| Days | Every day from 1 November to 31 January of 2023-24, 2024-25 and 2025-26, by the calendar in Pakistan (UTC+5): 276 days per city, none hand-picked |
| Places | Lahore, Faisalabad and Multan, at fixed city points (never a user's location) |
| Source | Open-Meteo Air Quality API history: **model data** from the CAMS global atmospheric composition forecasts (0.4 degrees, about 45 km; 3-hourly model time step; archived from August 2022), not station measurements. Pakistan is outside the CAMS Europe domain |
| Licence | Free tier, non-commercial use only, with attribution (source register S11; a paid plan is needed before any commercial use, D9) |
| Files | `hourly.csv` (PM2.5 and PM10 per hour as served by Open-Meteo, UTC; the model's own step is 3 hours), `daily.csv` (daily means, hour counts, comparison with the Punjab 24-hour PM2.5 standard of 35 micrograms per cubic metre), `manifest.json` (provenance, counts, rules and SHA-256 of both CSV files) |
| Built | 2026-11-24: 40,176 values accepted, none rejected; 828 complete city-days |
| Strata | `strata.csv` and `strata.json` (2026-11-25), from `daily.csv` by `python -m studies.replay_strata`: each complete city-day's US AQI PM2.5 category, WHO 2021 interim-target band and season-city tercile, with counts and the share of days above the Punjab standard (DEC-15) |

## Rules

- A daily mean needs at least 18 of 24 hours (75% completeness); otherwise it is left empty.
- Days are grouped for the analysis by US AQI PM2.5 categories (9 / 35.5 / 55.5 / 125.5 /
  225.5 micrograms per cubic metre), WHO 2021 interim targets (75 / 50 / 37.5 / 25) and
  season-city terciles (DEC-15, revised 2026-11-25). The Punjab 35 micrograms per cubic metre
  standard is reported only as the share of exceedance days. None of these is a clinical
  threshold or drives advice.

## Limitations

- Model values on a 45 km grid smooth out local peaks. Where ground data exist (Punjab EPD
  reports, US Consulate Lahore, OpenAQ; PurpleAir only with a published humidity correction),
  CAMS bias and rank agreement are reported per city-season and the primary analysis is repeated
  on bias-corrected series (DEC-15, revised 2026-11-25). Lahore stations often report higher
  peaks.
- **Not a true forecast archive.** Checked on 2026-11-25: Open-Meteo's Previous Runs API lists
  weather variables only, not air quality. The history gives one value per hour, not the
  forecast that was available before that hour, so a replayed "forecast" is close to an
  analysis and forecast-error results are optimistic (DEC-15).
- The 3-hourly model step is shown hourly by Open-Meteo; how the hours in between are filled is
  not documented, so sub-3-hour variation is not interpreted.
- Every replay shown at the expo is labelled as a replay of model data (gate G4).

Attribution (required by the source): "Air quality data: CAMS global atmospheric composition
forecasts (Copernicus Atmosphere Monitoring Service) via Open-Meteo.com". The 2026-11-24
`manifest.json` still records the earlier string ("CAMS ENSEMBLE", the European product); the
code now uses the line above, and the next rebuild records it.
