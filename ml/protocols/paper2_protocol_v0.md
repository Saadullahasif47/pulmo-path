# Paper 2 protocol: smog guidance replay evaluation (draft v0)

| Field | Value |
| --- | --- |
| Status | **Draft v0, 2026-11-29. Not frozen.** It becomes v1, tagged `paper2-protocol-v1` in git and deposited, only when every item in Section 9 is settled, and **before the replay of arms A-E is run**. After that, changes are dated amendments |
| Sources | Plan Section 5.1 item 7; [outcome definitions v0](outcome_definitions_v0.md) Section 2; decisions DEC-14 and DEC-15 as revised by the supervisor on 2026-11-25 ([decision log](../../docs/decisions/decision_log.md)); [Engine A specification](../../docs/clinical/engine_a_exposure_index_spec.md); [replay dataset](../exposure/replay/README.md) |
| Claims | Research only. Paper 2 compares advice strategies on a relative ambient exposure proxy. It makes no health-outcome claim: never "fewer asthma attacks", never a dose, never "safe" (Claims Policy, Section 14) |

Items marked **[proposed]** are my suggestions for the supervisor. Items marked **[pending]** need
a person named in Section 9. Neither is decided until it is recorded in the decision log.

## 1. Question

On real Punjab smog days, does profile-personalised advice with uncertainty (arm E) lower a
person's estimated outdoor PM2.5 exposure proxy compared with the AQI category alone (arm A),
without asking people to give up more of their planned activity than arm A does?

## 2. Data

- **Days:** all 828 complete city-days, 1 November to 31 January of 2023-24, 2024-25 and
  2025-26, for Lahore, Faisalabad and Multan, by the Pakistan calendar (DEC-15). None is
  hand-picked.
- **Air data:** the CAMS global forecast archive served by Open-Meteo (0.4 degrees, 3-hourly
  model step, PM2.5 in micrograms per cubic metre), validated by `aq-validator-0.1.0`, with
  SHA-256 digests in the replay manifest. These are **model data**, not station measurements.
- **Strata (analysis groups only, never advice thresholds):**
  - US AQI PM2.5 category: moderate 2 days, unhealthy for sensitive groups 25, unhealthy 406,
    very unhealthy 352, hazardous 43;
  - WHO 2021 interim-target band: above IT-1 717, IT-2 to IT-1 95, IT-3 to IT-2 13, IT-4 to IT-3 3;
  - season-city tercile.

  The Punjab 35 µg/m³ standard is reported only as the share of days above it (Faisalabad 100%,
  Lahore 99.6%, Multan 99.6%).
- **Known limitation, checked 2026-11-25:** Open-Meteo's previous-runs endpoint has no air
  quality, so the "forecast available at advice time" is close to an analysis, and
  forecast-error results are optimistic. The paper says so.
- **Ground data, where they exist:** Punjab EPD reports, US Consulate Lahore and OpenAQ, plus
  PurpleAir only with a published humidity correction. These give CAMS bias and rank agreement
  per city-season, and the primary analysis is repeated on bias-corrected series (DEC-15).
  **[pending]** Which ground series are available for which city-seasons, from the licence
  requests (tracker 0.7).

## 3. Planned activities

Each city-day gets 27 planned outdoor activities, the same grid as the groundwork stability
analysis (pre-specified 2026-11-28):

- start at 07:00, 12:00 or 17:00 Pakistan time;
- last 30, 60 or 90 minutes;
- at light, moderate or vigorous intensity.

Each plan sees only its own calendar day of hourly PM2.5, so "later" options end at midnight.
That gives 22,356 person-day scenarios. They are hypothetical plans, not people's records, and
no participant data are used.

## 4. Arms

Every arm sees the same air data for the same scenario. An arm's advice maps to one of the
Engine A options ([spec Section 11](../../docs/clinical/engine_a_exposure_index_spec.md)):
planned, later, shorter, lighter, or stay in.

| Arm | Advice | Needs |
| --- | --- | --- |
| A | The AQI category only; no change of plan is advised | US AQI PM2.5 breakpoints (published) |
| B | The AQI category plus the generic advice for sensitive groups published with the US AQI | **[pending]** a pre-specified mapping from each generic message to an Engine A option, written before the replay |
| C | LungGuard rules without uncertainty | **[pending]** rule values AQ-001, AQ-002, AQ-004 and AQ-005 from the pulmonologist (gate G2) |
| D | Arm C with the uncertainty layer: abstain on stale, missing or conflicting data; certainty shown | As C, plus the staleness limit `AQ_STALE_AFTER_MIN` |
| E | Arm D personalised by the lung profile's tier | As D, plus **[pending]** the tiers and the hypothetical profiles each scenario is run for |

Arm E's advice is computed from the forecast series as it stood at advice time (subject to the
limitation in Section 2). It is scored against the best-available observed concentrations for
the same hours: CAMS, and bias-corrected series where ground data exist.

## 5. Outcomes (DEC-14, revised 2026-11-25)

**Primary.** The difference, arm E minus arm A, in the exposure proxy per person-day
(`exposure-pm25-v1`: the sum over hours of PM2.5 times hours outdoors times the activity weight).
It is computed under three adherence scenarios: 100%, 31% and 10% of advice followed.
**[proposed]** At adherence *p*, a scenario's proxy is *p* times the advised option's index plus
(1 − *p*) times the planned option's index: an expected value, with no random draws. "Stay in"
counts as 0 ambient outdoor exposure for that activity, and this is labelled as a boundary of
the proxy, not as zero exposure.

**Co-primary (burden constraint).** Two measures, each per person-day:

- activity-hours advised away;
- the share of days with "stay indoors" advice.

Arm E must be non-inferior to arm A on both, within a margin.
**[pending]** The margin, set by the supervisor **before** the replay (DEC-14).

**Secondary:**

1. **Abstention correctness:** the share of scenarios where an arm abstains exactly when inputs
   are stale, missing or conflicting under the pre-set rules. **[proposed]** These conditions
   are created by perturbing copies of the replay inputs (ageing the data past the staleness
   limit, deleting hours, adding a disagreeing second source), with the perturbation list fixed
   in v1.
2. **Recommendation stability:** the share of recommendations unchanged when inputs vary within
   their error ranges: activity weights, forecast error, station distance and indoor/outdoor
   assumptions. The activity-weight part is already computed (groundwork, Section 8).
3. **Data-freshness error:** the share of advice made on data older than the staleness limit.
   The target is none.
4. **Appropriateness:** a blinded pulmonologist rating on a 5-point scale. The sample is a
   stratified random sample of at least 100 advice instances per arm. **[proposed]** Strata are
   the US AQI category; the arm label is hidden; the order is randomised at seed 2027.
5. **Comprehension:** from the ethics-approved comprehension test only (DEC-18 to DEC-21), not
   from the replay.

## 6. Analysis

- **Estimates:** each outcome overall and by stratum (US AQI category, WHO band, city,
  activity), at each adherence level.
- **Intervals [proposed]:** 95% percentile bootstrap, 2,000 resamples, seed 2027, resampling
  city-days (all 27 plans of a day together), within city-season.
- **Non-inferiority:** the upper 95% bound of arm E minus arm A, in each burden measure, is
  compared with the margin.
- **Multiplicity:** the primary and co-primary outcomes are the paper's claims. Secondary
  outcomes are estimates with intervals, labelled secondary.
- **Bias-corrected repeat:** the primary analysis is repeated on bias-corrected series where
  ground data exist, reported beside the CAMS-only result, whatever it shows.
- **Report everything:** every arm is reported, unfavourable results included.

## 7. AAMOS-00 feasibility check (no model)

Engine C was removed (DEC-17). Paper 2 reports the
[AAMOS-00 audit](../risk/aamos00_audit.md) as a feasibility check:

- event counts by definition;
- the per-participant distribution and missingness;
- the `pmsampsize` requirement against what is available.

It concludes that model development is not supported.

## 8. Groundwork already run

Before this protocol existed, one analysis that needs no arm or rule value was pre-specified on
2026-11-28 and run on all 22,356 scenarios ([result](../results/paper2/weight_stability.md)).
Across the activity-weight ranges, the option with the lowest index stayed the same in 97.7%
(range of means) and 93.8% (95th-percentile range) of scenarios. The whole ranking stayed the
same in 28.5% and 23.5%. It is reported under secondary outcome 2. It informs which options can
be ranked confidently, and it was not used to choose any arm's rule.

## 9. To settle before v1 is frozen

| Item | Who | Section |
| --- | --- | --- |
| Non-inferiority margin for both burden measures | Supervisor | 5 |
| Rule values AQ-001, AQ-002, AQ-004, AQ-005 and profile tiers (gate G2) | Pulmonologist | 4 |
| Arm B mapping from generic messages to options | Supervisor (proposal to be drafted from the published AQI messages) | 4 |
| Hypothetical profiles for arm E | Supervisor and pulmonologist | 4 |
| Adherence formula, bootstrap unit, perturbation list, rating strata | Supervisor ([proposed] items) | 5, 6 |
| Available ground series per city-season | Saad (licence replies, tracker 0.7) | 2 |
| Pulmonologist rating time for at least 500 advice instances | Pulmonologist | 5 |
