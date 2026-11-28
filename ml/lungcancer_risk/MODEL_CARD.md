# Engine E model card: published lung-cancer risk models (research only)

| Field | Value |
| --- | --- |
| Plan | Master Plan v2.1.1 Section 5.8; safety cases S52-S54; schema `research.risk_estimates` |
| Purpose | Show how established North-American risk models behave for Pakistani users and where they do not apply. No model is trained |
| Status | **No model gives a number yet** (both locked, see below) |
| Output when unlocked | A probability over the model's horizon; the app shows only a band with the label "Research estimate from a model developed in North America; not validated in Pakistan; not a diagnosis" and the next step "discuss your lung health and screening options with a doctor". Never "you need a CT" |

## Models

| Model | Horizon | Source of the implementation | Verification | Status |
| --- | --- | --- | --- | --- |
| PLCOm2012noRace (Pasquinelli, Tammemagi et al., J Thorac Oncol 2020) | 6 years | Formula and coding from the open R reference `resplab/PLCOm2012` (GPL-3), which the plan names | The shared PLCOm2012 formula reproduces the reference example (0.01750922) to 4 decimals | **Locked: coefficients pending.** The no-race coefficients are not in the reference code; the publisher and Brock University pages refused automated access |
| Bach 2003 (Bach et al., J Natl Cancer Inst 2003; CARET) | 10 years, competing non-lung-cancer death | Line-for-line port of NCI `lcmodels::risk.bach.10` (GPL-2), quirks kept | Needs reference outputs: run `test_cases/bach_reference.R` in R and commit `bach_reference_outputs.csv`; the test then checks 12 cases to 4 decimals | **Locked: reference outputs pending**; population age range also to be taken from Bach et al. 2003 |

The race-specific PLCOm2012 in `plcom2012.py` exists only to verify the shared formula. It is
not offered to anyone: the plan chose the no-race model.

## Applicability layer (runs first)

| Situation | Result |
| --- | --- |
| Never smoked | `not_applicable_never_smoker`, no score (S52) |
| Outside the development population's age range (PLCOm2012: 55-74, the PLCO enrolment ages) | `not_applicable_age`, no score |
| An input the model needs is missing, or the model's age range is not yet sourced | `missing_inputs`, the missing items listed, no score |
| Hookah, household biomass smoke or occupational dust reported | Flagged "not captured by this model" with any result (S54) |

## To unlock

1. **PLCOm2012noRace:** obtain the published coefficients (Pasquinelli et al. 2020 or the Brock
   University calculator documentation), add them as `PLCOM2012_NORACE`, add a published or
   Brock-calculator example to `test_cases/`, and set `verified=True` once it matches to 4
   decimals.
2. **Bach:** run `Rscript bach_reference.R` in `test_cases/`, commit the outputs, take the CARET
   age range from the paper, and set `verified=True` once the test passes.
3. **Bands:** set each model's cut-points from published programme thresholds (for example
   PLCOm2012 1.51% over 6 years) before any band is shown.
4. Calibration for Pakistan waits for Study 7 (outside the FYP).

## Known limits

Developed in North-American cohorts; Asian-refitted models do better for low-intensity smokers
and long-term quitters; never-smokers (about 30% of lung-cancer patients in Asia) are not covered;
local recalibration is required before any clinical use.
