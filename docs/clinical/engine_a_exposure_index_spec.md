# Engine A — ambient exposure index specification

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.9 (Section 10.2, Day 5) |
| Plan sections | 5.1 (Engine A), 8 (`outdoor_sessions`, `recommendations`), 12 (S2, S3, S8, S9, S27, S28, S35), 13.2 |
| Method version | `exposure-pm25-v1`, implemented in [`app/domains/exposure/engine.py`](../../services/api/app/domains/exposure/engine.py) (2026-11-28); the Section 10 test list is in [`test_exposure_engine.py`](../../services/api/tests/test_exposure_engine.py). The relative display is validated in the Stage 4 replay study |
| Clinical status | Not a clinical rule. Guidance bands that use this index are clinician-set (Engine B) and stay `PENDING_CLINICIAN_REVIEW` |

## 1. What the index is, and is not

The exposure index is a **relative ambient exposure proxy** used only to compare outdoor
options for one person and one plan. It is:

- **not** an inhaled dose, and never described as "your dose" (Claims Policy, Section 14);
- **not** a personal breathing-zone measurement: station and forecast values carry spatial
  error, indoor/outdoor transitions, microenvironment and behaviour that the index does not
  capture;
- **not** a clinical threshold or a health-risk score.

## 2. Formula and units

For an outdoor activity split into hourly intervals *h* (piecewise-constant concentration within
each interval):

```math
E = m_{a} \sum_{h} C_{h}\,\Delta t_{h}
```

| Symbol | Meaning | Unit |
| --- | --- | --- |
| *C*ₕ | Ambient PM2.5 concentration for interval *h* (observed or forecast, after validation) | µg/m³ |
| Δ*t*ₕ | Time the activity overlaps interval *h* | h |
| *m*ₐ | Activity weight for activity category *a* (Section 4) | dimensionless |
| *E* | Exposure index | µg·h/m³ × a dimensionless weight |

With a constant concentration this reduces to the plan's form, *E* = *C* × *t* × *m*ₐ.
Partial hours are weighted by their overlap: a 90-minute walk starting at 17:30 uses 0.5 h of
the 17:00 value, 1 h of the 18:00 value and 0 h of 19:00.

## 3. When two values may be compared

Two exposure indices are comparable **only** when all of these match:

1. the same pollutant (v1: PM2.5 only);
2. the same source methodology (the same `data_source_id` and observation-or-forecast model);
3. the same `exposure_method_version`.

Code must refuse to rank, subtract or divide indices that differ in any of these, and the
result is shown as "not comparable" rather than silently mixed. The version string, pollutant
and source are stored with every value (`outdoor_sessions.exposure_method_version`, and inside
each option in `recommendations.options`).

## 4. Activity weights

Weights are never invented (Section 5.1, item 8). They are ratios of inhalation rates to the
resting rate, taken from the U.S. EPA Exposure Factors Handbook, Chapter 6, **Table 6-2,
"Recommended Short-Term Exposure Values for Inhalation (males and females combined)"**, in
m³/minute (source: U.S. EPA 2009a; chapter dated September 2011, file published January 2025).
A dated copy is saved at
[`docs/sources/2026-11-19/epa_efh_chapter06.pdf`](../sources/2026-11-19/epa_efh_chapter06.pdf).

**Mapping.** LungGuard's categories map to the handbook's activity levels: rest → Sedentary/Passive;
light → Light Intensity; moderate → Moderate Intensity; vigorous → High Intensity. "Sleep or Nap"
is not used for outdoor activity.

**Derivation.** For each adult age group (21 to <31 … ≥81, seven groups), weight = mean rate for
the activity ÷ mean Sedentary/Passive rate. The v1 weight is the median across the seven groups.
The 16 to <21 group is not used because it includes people under 18.

Mean rates (m³/minute) and the resulting ratios:

| Age group (years) | Sedentary/Passive | Light | Moderate | High |
| --- | --- | --- | --- | --- |
| 21 to <31 | 4.2E−03 | 1.2E−02 (×2.86) | 2.6E−02 (×6.19) | 5.0E−02 (×11.90) |
| 31 to <41 | 4.3E−03 | 1.2E−02 (×2.79) | 2.7E−02 (×6.28) | 4.9E−02 (×11.40) |
| 41 to <51 | 4.8E−03 | 1.3E−02 (×2.71) | 2.8E−02 (×5.83) | 5.2E−02 (×10.83) |
| 51 to <61 | 5.0E−03 | 1.3E−02 (×2.60) | 2.9E−02 (×5.80) | 5.3E−02 (×10.60) |
| 61 to <71 | 4.9E−03 | 1.2E−02 (×2.45) | 2.6E−02 (×5.31) | 4.7E−02 (×9.59) |
| 71 to <81 | 5.0E−03 | 1.2E−02 (×2.40) | 2.5E−02 (×5.00) | 4.7E−02 (×9.40) |
| ≥81 | 4.9E−03 | 1.2E−02 (×2.45) | 2.5E−02 (×5.10) | 4.8E−02 (×9.80) |

**Weights for `exposure-pm25-v1`, and the ranges for sensitivity analysis:**

| Category | Weight *m*ₐ (median) | Range across adult groups (means) | Range using 95th percentiles |
| --- | --- | --- | --- |
| rest | 1.0 | — | — |
| light | 2.6 | 2.40–2.86 | 2.08–2.46 |
| moderate | 5.8 | 5.00–6.28 | 4.43–5.85 |
| vigorous | 10.6 | 9.40–11.90 | 9.03–11.69 |

The ratios were computed by a script that parsed all 40 adult and 16–21 cells directly from the
PDF text, so no value was retyped by hand. v1 uses one adult weight set for everyone; age-specific
weights (from the person's birth year) are a possible later method version, not v1.

## 5. Display (normalised comparison)

v1 shows options **relative to the person's own planned option** for the same request:

```math
I_{\text{norm}} = 100 \times \frac{E_{\text{option}}}{E_{\text{planned}}}
```

The planned option is 100; "later, same walk" at 62 means about 38% less of this index. This
reference quantity is a mathematical choice, not a clinical threshold. It is versioned with the
method and validated in the Stage 4 replay study before it is called anything but "relative".
When *E*_planned is 0 or cannot be computed, no normalised value is shown.

**Worked example** (illustrative test fixture, not real data; plan Section 2.4 allows labelled
fixtures):

| Option | Inputs | Calculation | *E* | *I*_norm |
| --- | --- | --- | --- | --- |
| Planned: 90-minute moderate walk from 17:30 | 17:00 = 120 µg/m³, 18:00 = 150 µg/m³ | 5.8 × (120 × 0.5 + 150 × 1.0) | 1218 | 100 |
| Alternative: 60-minute light walk from 06:00 | 06:00 = 80 µg/m³ | 2.6 × (80 × 1.0) | 208 | 17 |

"Stay in" has **no outdoor index**: indoor concentrations are not measured, so the app does not
claim zero exposure. It is shown as an option without a number.

## 6. Data validation before any calculation

| Case | Rule | Safety case |
| --- | --- | --- |
| Missing, negative or physically impossible value | Rejected; the interval has no value | S28 |
| Unit differs from the canonical µg/m³ | Converted by a logged, versioned rule, or rejected; source marked suspect | S27 |
| Upper plausibility limit exceeded | Rejected; limit lives in the versioned ingestion validator, not in this engine | S28 |
| Any interval in the activity window has no valid value | No index for that option; certainty `abstain` for it | S8 |

## 7. Certainty inputs

Every result carries a certainty state (`high`, `moderate`, `limited`, `abstain`) and the reasons
that lowered it. Engine A supplies these inputs; the thresholds that turn them into a state are
configurable defaults, validated against local forecast and spatial error in Stage 2 and the
Stage 4 replay study.

| Input | Default from the plan | Effect |
| --- | --- | --- |
| Observation age | `AQ_STALE_AFTER_MIN=120` | Older than the limit: no personal comparison; data age shown (S8, S35) |
| Distance to nearest valid station | `AQ_MAX_STATION_KM=10` | Beyond the limit: no station-based index |
| Forecast horizon | To be set from forecast-error analysis (Stage 2) | Longer horizon lowers certainty |
| Station and forecast disagree widely | Disagreement limit to be set (Stage 2) | Show both, lower certainty, use the more protective option (S9) |

## 8. Measurement error is analysed, not only disclosed

The Stage 4 replay study reports how the **ranking** of options changes with station distance,
forecast error, indoor/outdoor assumptions and the activity-weight range in Section 4. An option
ranking that flips within those ranges is reported as unstable, and certainty is lowered.

## 9. Not in v1

Inhaled mass, *M* = *C* × *IR* × *t* (µg), needs a documented inhalation rate (*IR*, m³/h) and is
a later model only. v1 never reports it.

## 10. Implementation contract (Stage 3)

Engine A is a pure, framework-free function (Engineering Constitution rule 2). Its tests must
cover at least: the constant-concentration case equals *C* × *t* × *m*ₐ; partial-hour overlap;
refusal to compare across pollutant, source or version; abstain on a missing interval; no index
for "stay in"; no normalised value when *E*_planned is 0. Coverage target: 90% branches
(Section 15.4).

## 11. Option comparison (`planner-options-v1`, 2026-11-28)

`compare_options` in [`engine.py`](../../services/api/app/domains/exposure/engine.py) scores the
planned option and its alternatives on one series, so every value has the same basis (Section 3).

| Option | How it is built |
| --- | --- |
| Planned | As the person entered it; its index is the reference (100) |
| Later | Same activity and duration, starting 1, 2, … hours later, while the whole window has data |
| Shorter | Same start and activity, half the duration (whole minutes) |
| Lighter | Same start and duration, each lower activity level, nearest first |
| Stay in | No number (Section 5) |

Halving the duration is a display choice for comparing options, not a clinical limit; the Stage 4
replay study reports how rankings depend on it. Which option is highlighted for a person is the
clinician's guidance band (rule AQ-001, pending G2), so the engine highlights nothing, ranks
nothing as best and never says "safe".

**Certainty.** Data older than `AQ_STALE_AFTER_MIN` remove every number (`abstain`, data age
shown; S8, S35). A planned option without an index also gives `abstain`. Otherwise certainty is
`limited`: there is no signed profile or guidance band yet (Section 5.1: general-population advice
is "limited"), and for forecasts the forecast-error limits are not yet set (Section 7). `high` and
`moderate` become possible only after those are validated.

**Data and endpoint.** The worker stores the latest Open-Meteo forecast (CAMS global, today and tomorrow) at the fixed city points: `python -m app.workers.air_ingest --provider open-meteo --forecast`, run hourly. Open-Meteo gives no model run time, so the retrieval time is stored as `issued_at` and staleness is judged from it. `POST /api/v1/planner/compare` (signed-in users) uses the latest run at the nearest point within `AQ_MAX_STATION_KM` (default 10 km); with none, or with a source marked suspect (S27), it abstains and returns no options. Every response lists its limitations (`relative_comparison_not_a_dose`, `not_a_personal_measurement`) for the app to show in the user's language.
