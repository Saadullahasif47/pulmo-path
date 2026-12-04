# Decision log

Decisions taken by Saad on items the Master Plan leaves open. Each entry names where it is recorded
or enforced. Clinical items still need the pulmonologist's sign-off at gate G2, and data-handling
items the ethics and legal review the plan requires; a decision here does not replace either.

## 2026-11-24

| ID | Topic | Decision | Recorded or enforced in |
| --- | --- | --- | --- |
| DEC-01 | Reference Android phone (Step 0.22) | Saad's own phone: **vivo V20, Android 11** (API level 30). Used for performance targets, Urdu layout checks (S41) and Maestro flows. | Tracker row 0.22 |
| DEC-02 | Staging for CI item 10 (Section 15.4) | For now, CI builds the API Docker image and smoke-tests it; no hosted server and no account. A free hosted staging server is chosen before gate G5. Staging never holds real patient data. | Tracker row 0.22 |
| DEC-03 | OpenAQ API key | Saad creates a free key and stores it only as the GitHub secret `OPENAQ_API_KEY` and in a local `.env`, never in the repository or in chat. Open-Meteo is used until then. | `infra/.env.example` (`OPENAQ_API_KEY`) |
| DEC-04 | Replay data source (Step 0.15, part of D-6) | Open-Meteo historical air quality (CAMS model data), labelled as model data. OpenAQ or EPA Punjab station data is added when available, and the two are compared. The replay days are still to be chosen. | [Outcome definitions](../../ml/protocols/outcome_definitions_v0.md) D-6 |
| DEC-05 | Clinician access after a deletion request | Access ends at once: once `users.status` is `deletion_requested`, no clinician share allows reading or writing. | Migration 0005; `authz/test_rls.py::test_a_deletion_request_ends_clinician_access_at_once`; [isolation matrix](../security/isolation_matrix.md) |
| DEC-06 | Proposed privacy controls P1–P5 | All five confirmed, with two clarifications. (1) Rounding the location to about 100 m does not change air-quality values, which come from stations and model grids kilometres apart. (3) Notifications are delivered while the app is closed, like any messaging app. Air-quality alerts may state the smog level and general advice, but never the user's condition or health values; those appear only inside the app. | [Privacy data map](../data-governance/privacy_data_map.md) |
| DEC-07 | TBX11K licence | Used for the FYP research and Paper 1. The CC BY-NC-SA 4.0 licence allows non-commercial research, so no permission is needed for that. Commercial use of models trained on TBX11K still needs written permission. The D10 email is optional. | [Source register](../data-governance/source_licence_register.md); [dependency register](../regulatory/dependency_register.md) D10 |
| DEC-08 | Who enters the action plan and personal best | Patients may enter their own (for example from their doctor's written plan). Such values are marked patient-entered until a clinician confirms them. How the app words its advice for unconfirmed values is a clinical rule for the pulmonologist (G2). | Migration 0005 provenance trigger; `authz/test_rls.py` provenance tests; [schema design](../data-governance/schema_design.md) |
| DEC-09 | Caregivers after a deletion request | Caregiver access also ends at once: caregivers can no longer read the patient's alerts, no new caregiver alert can be created, and queued caregiver alerts are cancelled and audited in the same transaction. Alerts already sent stay as history. Only the patient can request their own deletion through the app. | Migration 0006; `authz/test_revocation.py` deletion tests; [isolation matrix](../security/isolation_matrix.md) |

## 2026-11-24 — research decisions delegated by Saad

Saad asked Claude to research and decide the items meant for the supervisor ("decide yourself
after doing research"). They are recorded as decided so the Paper 1 protocol can be frozen
(Step 0.25). The supervisor may still ratify or change them; a change after the freeze becomes a
dated protocol amendment, never a silent edit. Clinical items (DEC-16, DEC-17) are provisional
research definitions for the optional Engine C and need the pulmonologist's confirmation before
any Engine C data are collected (which also needs G3).

| ID | Topic | Decision | Basis |
| --- | --- | --- | --- |
| DEC-10 | D-1: TBX11K positive class | Active and latent TB together are positive; healthy and sick-but-not-TB are negative. Active-only is a secondary analysis. | Shenzhen and Montgomery label only TB versus normal; published TBX11K binary protocols differ (some active-only), so the choice is stated and the alternative reported. |
| DEC-11 | D-2: primary outcome of Paper 1 | RQ1: AUROC difference, lung crop minus full image, DenseNet-121, on the pooled external sets (DeLong, two-sided, alpha 0.05). RQ2-RQ4 are secondary. | The core claim; needs only public data, so it does not depend on Study 4 or the photo set. |
| DEC-12 | D-3: operating point and abstention | The operating threshold is the highest score threshold with at least 90% sensitivity on the calibration split (WHO screening target). The abstention band around it is the narrowest band whose selective error (misclassification among answered images) is at most 10% on the calibration split, with coverage not below 50%; if 10% is not reachable, the 50%-coverage band is used and that is reported. Results are also reported at a fixed 80% coverage, with the full risk-coverage curve and AURC. | WHO target product profile (sensitivity above 90%, specificity above 70%), as already cited in the plan. |
| DEC-13 | D-4: zone-overlap grid | 5, 10 (primary), 20, 30 and 50%. | Brackets the protocol value on both sides. |
| DEC-14 | D-5: Paper 2 outcomes | The draft operational definitions are confirmed; the primary outcome is the relative exposure-proxy reduction of arm E against arm A. Abstention correctness, stability and data freshness are secondary. | The paper's main claim; the others are safety properties. |
| DEC-15 | D-6: replay days | Every day from 1 November to 31 January of 2023-24, 2024-25 and 2025-26, for Lahore, Faisalabad and Multan, from Open-Meteo (CAMS) history; results are grouped by daily PM2.5 with the Punjab 24-hour standard of 35 micrograms per cubic metre as one cut-off. All days are used, none hand-picked. | Open-Meteo global history starts in August 2022; using whole seasons avoids selection bias. |
| DEC-16 | D-7: Engine C attack window (provisional) | An exacerbation (systemic steroids for at least 3 days, or an emergency visit or admission needing them; ATS/ERS) counts when it starts within 7 days after a reading; courses at least 7 days apart are separate events. | ATS/ERS severe-exacerbation definition; the 7-day window needs the pulmonologist. |
| DEC-17 | D-8: symptom-worsening day (provisional) | At least 2 consecutive days in the yellow zone or worse on the patient's clinician-signed action plan, without systemic steroids or an emergency visit. No thresholds are set by LungGuard. | Mirrors the moderate-exacerbation concept; the zones come from the clinician. |
| DEC-18 | Urdu comprehension sample | 60 adults: 30 Urdu-script and 30 Roman Urdu readers (people with chronic respiratory conditions and adult caregivers). | With 60, 55 correct gives a 95% Wilson lower bound of about 82%. |
| DEC-19 | Urdu pass criteria | Emergency and red-zone screens pass with at least 55 of 60 correct and at least 27 of 30 in each script group; other screens with at least 48 of 60. Any screen where a participant chooses a dangerous action is rewritten and re-tested regardless of the score. | Confidence-bound approach of the FDA label-comprehension guidance. |
| DEC-20 | Backup bilingual reviewer | A second bilingual physician from the partner hospital, named by the pulmonologist. | — |
| DEC-21 | Comprehension test ethics route | The partner hospital's IRB (D2) before any participant takes part. | Plan gates G3 and G5. |
| DEC-22 | Non-reply from dataset authors (D5) | Reminders at 2 and 4 weeks; with no reply, Paper 1 states that label confirmation is unknown as a limitation and the set stays external-test only. | Plan Section 2.3 (external test only). |

## 2026-11-25 — supervisor review of DEC-10 to DEC-22

The supervisor reviewed the delegated decisions and approved none of them as written: DEC-11 was
rejected and replaced, the other twelve were approved with changes, and Engine C was dropped. The
decisions below are the supervisor's final wording and **supersede** the 2026-11-24 versions. They
enter Paper 1 protocol v1 as Amendment 3 (tag `paper1-protocol-v1.3`); the earlier tag
`paper1-protocol-v1.2` is the submitted draft. Before any external image is scored, v1.3 is to be
deposited on OSF or Zenodo for an independent timestamp (Saad's account).

Checked by Claude on 2026-11-25: the Clopper-Pearson bounds (55/60: 81.6%; 27/30: 73.5%; 48/60:
67.7%; 50/60: 71.5%; 59/60: 91.1%; 54/60 is 79.5%, not 78.9%), and that the Open-Meteo data for
Pakistan are the 3-hourly CAMS global forecast archive. Facts about TBX11K's splits, the Pakistani
set's preprint findings and the NBC portals are recorded as the supervisor gave them and are
checked against the data and sources when they are used.

| ID | Verdict | Final decision |
| --- | --- | --- |
| DEC-10 | Approved with changes | Primary (RQ1) positive class: any TBX11K image with an active or inactive TB label ("latent" in TBX11K means inactive or healed TB lesions, not latent TB infection, and is called that in every paper); negative: healthy plus sick-but-not-TB. Key secondary: active TB (active-only plus active-and-inactive) against all negatives, inactive-only images left out. Every clinical operating-point claim (DEC-12) uses the active-TB definition. Internal metrics are also reported with healthy-only negatives, to mirror the external sets. Only the 8,400 labelled trainval images are used; the bundled `imgs/extra/` images and any image matching Shenzhen or Montgomery by perceptual hash are excluded from training. |
| DEC-11 | Rejected, replaced | Primary estimand: paired AUROC difference (lung crop minus full image), DenseNet-121, estimated separately on Shenzhen and Montgomery, with a pre-specified fixed-effect inverse-variance combination of the two site-level differences (no random effects with two sites). Each arm is trained with 5 seeds; the primary statistic is the mean paired difference across seeds, with a 95% CI from a two-level bootstrap (seeds and images). Per-seed paired DeLong tests are supporting analyses. Secondary: difference-in-differences (internal minus external AUROC drop, crop versus full). The Pakistani set is a secondary, separately reported external test with a label-provenance caveat. EfficientNet-B0 and MobileNetV3 are exploratory. RQ2-RQ4 are secondary, Holm-adjusted within each RQ family or labelled exploratory. A simulation-based power check goes into the protocol. |
| DEC-12 | Approved with changes | Threshold and abstention band are fitted on a calibration split of TBX11K trainval disjoint from model-selection data, using the active-TB definition, and frozen (hash recorded) before any external image is scored. Abstention means "refer for confirmatory testing". Primary selective risk: false-negative rate among answered TB cases; also reported: overall error among answered, sensitivity counting referrals as positive, specificity and referral rate. Target: selective false-negative rate of at most 10% at coverage of at least 50%, with a finite-sample upper confidence bound (Learn-then-Test, delta 0.05); if unattainable, the 50%-coverage band with the lowest bound is reported. Guarantees assume exchangeability and are not expected to hold under external shift; how far they break is a reported RQ4 finding. External results at the frozen threshold are primary; site-recalibrated results are secondary. The WHO comparison is to the 2014 community triage TPP (sensitivity above 90%, specificity above 70%), descriptive only: not WHO approval and not measured against the TPP's bacteriological reference standard. |
| DEC-13 | Approved with changes | Each lung mask is split into upper, middle and lower thirds by mask height (Timika convention, Ralph et al., Thorax 2010). A zone is involved when **active-TB boxes intersected with the lung mask** cover at least 10% of the zone's mask area; sensitivity analyses at 5, 20, 30 and 50%. Inactive boxes form a separate channel. A 40-image radiologist pilot, disjoint from the RQ3 test set, only checks the rule; any change is a dated amendment before RQ3 reading. RQ3 reports per-zone Cohen's kappa with bootstrap CIs, PABAK and prevalence per zone, on at least 150 images read blind to model output. |
| DEC-14 | Approved with changes | Primary: difference (arm E minus arm A) in the estimated exposure proxy per person-day, computed from forecasts available at advice time and evaluated against the best-available observed concentrations, under adherence scenarios of 100%, 31% and 10%. Co-primary burden constraint: activity-hours advised away and the share of days with "stay indoors" advice, with a non-inferiority margin set before the replay. Secondary: correct abstention when inputs are stale, missing or conflicting; stability under small perturbations; share of advice on stale data (target none); a blinded pulmonologist appropriateness rating (5-point) on a stratified random sample of at least 100 advice instances per arm. No health-outcome claims. |
| DEC-15 | Approved with changes | All 828 city-days (1 November-31 January, 2023-24 to 2025-26; Lahore, Faisalabad, Multan). Exposure input: the CAMS global forecast archive via Open-Meteo (0.4 degrees, 3-hourly, labelled model data). Days are stratified by US AQI PM2.5 categories (9 / 35.5 / 55.5 / 125.5 / 225.5 micrograms per cubic metre) and WHO 2021 interim targets (75 / 50 / 37.5 / 25), plus season-city terciles; the Punjab 35 micrograms per cubic metre standard is reported only as the share of exceedance days. Where ground data exist (Punjab EPD reports, US Consulate Lahore, OpenAQ; PurpleAir only with a published humidity correction), CAMS bias and rank agreement are reported per city-season, and the primary analysis is repeated on bias-corrected series. Whether Open-Meteo's previous-runs endpoint covers air quality is checked; if not, the "forecast" is near-analysis and forecast-error results are optimistic. |
| DEC-16 | Approved with changes (moot: Engine C dropped) | Severe attack per ATS/ERS 2009; events at least 7 days apart counted separately; primary horizon 7 days after a reading (the "seek review" action), sensitivity horizons 1 and 3 days; labels derived retrospectively only. |
| DEC-17 | Approved with changes; **Engine C removed from the FYP** | The 2-consecutive-day rule follows the ATS/ERS 2009 moderate exacerbation. Paper 2 reports an AAMOS-00 feasibility check: event counts by definition (severe; moderate at least 2 days; peak-flow proxy), per-participant event distribution, missingness, and the `pmsampsize`-required sample size against what is available (not the 10-events-per-variable rule), concluding that model development is not supported. |
| DEC-18 | Approved with changes | n = 60 (30 Urdu script, 30 Roman Urdu), with at least 30% low-literacy participants in each script group (screened by a pre-specified Urdu reading task and years of schooling), and both patients and caregivers represented. Targets and success criteria use the two-sided 95% Clopper-Pearson lower bound. |
| DEC-19 | Approved with changes | Red-zone screens pass if the lower bound exceeds 80% overall (at least 55/60) AND each script group has at least 27/30 (a consistency check, not an 80% claim) AND there are zero pulmonologist-defined dangerous actions (defined per screen in advance). Other screens pass if the lower bound exceeds 70% (at least 50/60). A failed screen is rewritten and retested on new participants never shown any version. Many screens tested at 95% means some false passes; this is acknowledged or a family-wise adjustment is used for red-zone screens. |
| DEC-20 | Approved with changes | Urdu text follows the ISPOR translation steps (Wild et al., Value in Health 2005): two independent forward translations (one clinical, one lay), reconciliation, blind back-translation by a translator not involved in the forward translation, review by the pulmonologist (backup: a second bilingual doctor at the partner hospital, named in advance), cognitive debriefing with 5-8 target users per script, and an item-by-item decision log. Roman Urdu follows a written transliteration style guide. |
| DEC-21 | Approved with changes | Before recruitment: approval from the partner hospital IRB (site) and IUB's ethics committee (or IUB's written reliance on the hospital IRB); both committees' NBC registration status recorded (NBC: nbcpakistan.org.pk; IRB registration through the NIRB portal). Expedited or minimal-risk review, not exemption. Urdu informed consent, with witnessed verbal consent for low-literacy participants. A written IUB determination that Paper 1 (public de-identified datasets, radiologist reading) is not human-subjects research or is exempt. |
| DEC-22 | Approved with changes | Reminders at 2 and 4 weeks; with no reply, Paper 1 states: "The label source and reference standard of this dataset are undocumented." The set is a secondary external test only, never used for training or threshold setting. Pre-specified checks: perceptual-hash duplicate search against TBX11K, Shenzhen and Montgomery; image size, border and intensity distributions by class; a shortcut probe (a classifier on border and intensity features only) whose AUROC is reported; results with and without border cropping. The 2026 preprint is cited correctly: frozen-feature probe AUROC 0.569, purpose-built classifier 0.761, label-only probe 1.000, intensity-only probe 0.988 (medRxiv, not peer reviewed). Prevalence is 82.9%, so AUPRC is inflated and specificity rests on 514 normals. |

## 2026-11-25 — implementing the review (Claude, under Saad's delegation)

Writing the code for the supervisor's decisions (`engine-x-code-v0.3`) needed details the review
left open. Each is in protocol Amendment 4 (tag `paper1-protocol-v1.4`), fixed before any
classifier was trained, for the supervisor to see and change if needed:

- the two extra DenseNet-121 seeds are 7 and 99; the exploratory backbones keep 13, 42 and 2027;
- TBX11K TB images with boxes of unstated type count as TB for RQ1 and are left out of the
  active-TB analyses;
- the TB temperature uses every calibration image; the threshold and band use active TB only;
- the Pakistani border check blanks the outer 5% of each side; the shortcut-probe features,
  model and cross-validation are fixed;
- the power-check scenarios and simulation settings.

## Open

- Deposit protocol v1.3 on OSF or Zenodo before any external image is scored (Saad).
- Pulmonologist: define the "dangerous action" for each red-zone screen (DEC-19); name the backup
  bilingual reviewer (DEC-20).
- IUB ethics committee: determination for Paper 1 and approval or written reliance for the
  comprehension test (DEC-21).
- Pulmonologist: what change in AAMOS-00's daily symptom and reliever items counts as a moderate
  event (DEC-17; not counted until then), and whether the peak-flow proxy's 80%-of-best cut-off
  (NAEPP EPR-3 yellow zone) stands.
- Paper 2: the non-inferiority margin for the advice-burden co-primary outcome, before the
  replay is run (DEC-14).
- Supervisor: which embeddings fit the quality gate's out-of-distribution model (2026-11-29
  entry), before the gate is frozen and before any external image is scored.
- Supervisor: which images the radiologist reads for the zone pilot and RQ3 (2026-11-29
  entry, LungGuard-Zone), before any reading.
- Supervisor: Paper 1b, the training pool and held-out test sites, and the arms
  ([protocol draft](../../ml/protocols/paper1b_protocol_v1.md)); Saad: access requests for the
  new datasets ([candidates](../data-governance/paper1b_dataset_candidates.md)).

## 2026-11-28 — DenseNet-121 memory on the Kaggle T4 (implementation, no protocol change)

The first classifier run (DenseNet-121, crop, seed 13) stopped with CUDA out of memory on a 16 GB
T4: the protocol's batch 32 at 512 px does not fit at full precision with stored activations.

- **Change:** torchvision's `memory_efficient=True` for DenseNet-121, which recomputes each dense
  layer's concatenation in the backward pass instead of storing it, and the CUDA allocator setting
  `expandable_segments:True`. Code tag `engine-x-code-v0.6`.
- **Why it is not a protocol change:** the same network, weights, batch size, image size,
  optimiser and precision; outputs and gradients are identical (test
  `test_memory_efficient_densenet_computes_exactly_what_the_plain_one_does`). Only memory use
  and run time change.
- **Not chosen:** a smaller batch, a smaller image, two GPUs splitting the batch (changes the
  batch-norm statistics) or mixed precision (changes the numbers): each would need an amendment.
- Data, splits, records and the lung model from version 1 (`engine-x-code-v0.5`) are unchanged and
  are reused.

## 2026-11-28 — LungGuard-Photo allocation (proposed, needs approval before capture)

Protocol Section 7 fixes 300 source images at seed 2027, stratified by label, from the TBX11K
internal test, Shenzhen and Montgomery, but not how the 300 are shared between the three sets.

- **Proposal:** proportional to each set's image count after duplicate removal, then to each
  label within the set, by largest remainders: 153 internal test (56 TB, 97 normal), 122
  Shenzhen (62 TB, 60 normal), 25 Montgomery (11 TB, 14 normal). Implemented in
  `ml/xray/data/photo_kit.py`; the kit's manifest is marked draft until approved.
- **Alternative:** 100 per set (equal), which weights Montgomery more heavily than its size.
- **To decide:** Saad or the supervisor approves one rule; it is then recorded as a dated
  protocol amendment before any photo is taken.

## 2026-11-29 — quality gate: how it is measured and fitted (ML-4)

Protocol Section 4 item 8 and Amendment 1 item 5 fix the gate's rules: blur fails below the 1st
percentile of the variance of the Laplacian, glare above the 99th percentile of the share of
saturated pixels, out-of-distribution above the 99th percentile of the Mahalanobis distance of
the embedding (validation covariance plus a ridge of 0.001 times its mean variance), and a failed
lung-mask check fails the gate. Thresholds come from the model-selection split and are frozen
before any external image is scored. Writing the code needed two details.

**1. Where blur and glare are measured (implementation detail, fixed now).** On the grayscale
image (0 to 1) resized so that its longer side is 512 pixels, the model's input size, with the
same resize as the model but **without** the letterbox padding. The padding adds flat black
borders to every image: they would raise the blur measure (the border edge looks like detail) and
lower the glare share by an amount that depends only on the image's shape. Tested in
`ml/ml_tests/test_gate_fit.py`; code `ml/xray/quality/measures.py`. Images that failed the
lung-mask check are measured and kept in the file, but left out of the threshold fit (they fail
the gate anyway).

**2. Which embeddings fit the out-of-distribution model (needs the supervisor).** "Validation
covariance" read literally means the model-selection split: 580 images, fewer after the lung-mask
check, while a DenseNet-121 embedding has 1,024 numbers. With fewer images than dimensions the
covariance is singular; the ridge makes it invertible, but then every selection image sits at
almost the same distance from the mean (the distance mostly measures the ridge, not the data),
so a 99th percentile taken on those same images says little, and new images are pushed far out.
The code refuses to fit on fewer images than dimensions instead of producing such a threshold.

- **Recommendation:** fit the mean and covariance on the **training** split's embeddings (5,215
  images, more than 1,024) and set the 99th-percentile threshold on the **selection** split, which
  the fit has not seen, so the threshold is an honest held-out percentile. The rule, ridge and
  percentile stay as written.
- **Alternatives:** (a) reduce the embedding to fewer dimensions first (for example principal
  components), which needs a number of components nobody has fixed; (b) fit on selection with a
  much larger ridge, which needs a new ridge value. Both add a number the protocol does not have.
- **Per seed:** the five DenseNet-121 lung-crop seeds' embeddings live in different spaces, so
  each seed gets its own mean and covariance and the five distances are averaged per image
  (Amendment 3 item 2: the deployed model is the mean of the five seeds).
- **What is built:** `python -m xray.analysis.cli freeze-gate` takes the measures file, the five
  selection score files and the five files to fit on, and records which split was used
  (`--fit-on-name`) and every input's SHA-256 in the frozen JSON. Notebook code tag
  `engine-x-code-v0.8` keeps both options open: it measures the selection images once and has
  each finished DenseNet-121 crop run also score the training split (`train.npz`), so no extra
  Kaggle session is needed whichever is chosen. Training, data, splits and the lung model do not
  change, so a version saved with v0.6 resumes with v0.8.
- **To decide:** the supervisor approves the fit split; it is then recorded as a dated protocol
  amendment before the gate is frozen.

## 2026-11-29 — LungGuard-Zone reading images (proposed, needs approval before reading)

Amendment 3 item 6 fixes a 40-image radiologist pilot, which only checks the weak-label zone
rule, and an RQ3 reading of at least 150 different images, blind to the model's output. It does
not fix which images.

- **Proposal:** both parts from the TBX11K internal test, only images that passed the lung-mask
  check (the zones are defined on the mask), drawn at seed 2027 within two strata. The pilot
  (30 with any TB category, 10 without TB) is drawn first; the main reading (100 with TB, 50
  without) is drawn from the rest, so the parts share no image. TB images are enriched because a
  zone is rarely involved otherwise, and kappa says little for a zone with almost no positives.
  Images without TB stay in so that the reader cannot assume disease. Implemented in
  `ml/xray/data/zone_reading.py`; the kit's manifest is marked draft until approved.
- **Alternative:** proportional to the internal test's own TB share (about one image in three),
  which matches the test population but leaves fewer involved zones.
- **The radiologist marks active TB only**, per zone, matching the zone head's target (active-TB
  boxes); healed changes alone are 0 (reading guide `ml/papers/paper1/zone_reading_guide.md`).
  A separate inactive channel is not read, so the reading stays short. Adding it is possible if
  the supervisor wants it.
- **To decide:** the supervisor approves the image rule and the counts. They are then recorded
  as a dated protocol amendment before any reading.

## 2026-11-29 — published smog guidance in the Smog Planner (Saad's decision)

Saad asked for the app to give concrete smog precautions now instead of waiting for the partner
pulmonologist, using published sources found by research. The rule table (gate G2) stays
unsigned and untouched; this is a separate, clearly sourced layer the pulmonologist can later
replace or extend.

- **What the planner now shows** (`published-guidance-v1`, `app/domains/exposure/guidance.py`):
  the EPA AQI category for the planned hours, the actions the US EPA *Air Quality Guide for
  Particle Pollution* (EPA-452/F-23-002, February 2023; dated copy in
  `docs/sources/2026-11-29/`) gives for that category, for sensitive groups (people with heart or
  lung disease, among others) and for everyone else, its asthma and heart-disease notes and its
  exposure-reduction and indoor tips, and the WHO mask and indoor-air points (*Air pollution:
  personal interventions and risk communication*, Q&A, 4 October 2024).
- **Category:** EPA 2024 PM2.5 breakpoints (9.0 / 35.4 / 55.4 / 125.4 / 225.4 µg/m³, truncated
  to 0.1), applied to the highest hourly forecast during the planned activity. The AQI is defined
  on a 24-hour average; using the worst forecast hour is a protective reading and the app says so.
- **Interpretations made here:** the EPA guide gives the asthma and heart notes at "unhealthy for
  sensitive groups"; they are kept at every worse level, since the guide's actions only grow
  stricter. The WHO mask note is shown from "unhealthy" up and says what WHO says: masks are not
  recommended as a general measure, only a certified tight-fitting N95/KN95/FFP2 filters fine
  particles, and they can make breathing harder with heart or lung disease.
- **Wording:** English follows the EPA text closely. The Urdu and Roman Urdu texts are draft
  translations pending the bilingual review, like the rest of the app. Every screen names the
  sources and says the advice is not yet reviewed by the partner doctor and does not replace the
  user's own doctor. No text says "safe", diagnoses, or doses.
- **Still for the pulmonologist (G2):** confirm or replace this layer, and set the personal
  bands (AQ-001) that would let the app highlight one option for a given person.

## 2026-11-29 — the full respiratory profile (Saad's decision)

The lung profile now also asks, as self-reports (migration 0008, `GET/PUT /me/respiratory-profile`):
conditions (asthma, COPD, bronchiectasis, lung damage after TB, interstitial lung disease, other
lung disease, heart disease, diabetes), smoking, smoke at home (second-hand smoke, cooking with
wood, dung or coal), triggers, inhaler kinds (reliever, preventer; never a dose) and current
symptoms. Every list is limited to the app's codes by a database check.

- **Sensitive group:** any lung or heart condition, the US EPA's definition (EPA-452/F-23-002).
  Diabetes alone does not count.
- **TB-test advice:** any WHO TB symptom (a cough for two weeks or more, coughing blood, fever,
  night sweats, weight loss; WHO consolidated guidelines on tuberculosis, Module 2: screening,
  2021) shows advice to get a TB test, noting that tests and treatment are free at government TB
  centres. The app never says that a person has or does not have TB.
- **For the pulmonologist (G2):** confirm or replace both rules and the wording; they do not
  change the unsigned rule table.

## 2026-11-29 — "My X-rays" and the Lung Check result screen (Saad's decision)

- **Upload from the gallery** as well as the camera (sandbox only, X-ray consent as before); the
  file type is kept (JPEG or PNG), and the server still sniffs, cleans and encrypts every image.
- **Who uploaded what** (migration 0009, `research_xray_uploads`): owner-only RLS (no clinician
  read: research data), sandbox rows only, no DELETE for the runtime role, research retention
  class. `GET /research/xray-uploads` lists the person's own uploads; each is `awaiting_model`
  until the released research model scores it through the TB service (ADR-002). **No result is
  ever made up**: until then the list shows no result.
- **Result view** built to the output contract (`xray.contract.Prediction`): the decision state,
  what to do next, the research score, a six-zone map (patient's right lung on the left, as on
  an X-ray; a zone counts at a calibrated 0.5 per Amendment 1) and the gate's reasons for a
  rejected photo. Wording follows the purposes of the plan's templates (LC-001; S19, S20, S44,
  S45): never a diagnosis; a positive or unclear result points to a confirmatory test (such as
  GeneXpert, free at government TB centres) or a doctor's reading; symptoms need a doctor
  whatever the result. The partner doctor may replace it (G2).
- **Example screen:** "My X-rays" can show the result screen with made-up values, always under an
  "EXAMPLE ONLY: this is not your result" banner, for demonstrations. It is never stored or shown
  as anyone's result.

## 2026-11-30 — the daily health check (Saad's decision)

The plan's tracker had the symptom log waiting for clinician-written questions and a scale (G2).
Saad asked for it now, from published sources; the partner doctor can replace it.

- **Questions** (`POST /me/symptoms`, the existing `symptom_logs` table; migration 0010 adds the
  ranges): wheeze, cough, shortness of breath and chest tightness, each none, mild, moderate or
  severe (0-3); night waking; activity limitation; times the reliever was used for symptoms
  (never a dose). Stored once per client event (S24), saved offline first on the phone.
- **Trend** (`GET /me/symptoms`): the average daily score (0-12) of the last 7 days against the 7
  before; only the direction is stated, with the averages; no clinical cut-off.
- **Asthma symptom control**, only for people who report asthma: the four symptom-control
  questions of the Global Initiative for Asthma over the past 4 weeks (GINA 2026 Strategy Report,
  cited, not copied: source register S14): daytime symptoms more than twice a week, any night
  waking, reliever needed for symptoms more than twice a week, any activity limitation; none:
  well controlled, one or two: partly, three or four: uncontrolled. Weekly rates come from the
  logged days; fewer than 14 logged days in 4 weeks gives no answer. When not well controlled the
  app advises seeing the doctor to review treatment and not changing medicines alone.

## 2026-12-01 — Paper 1b design (decided under Saad's delegation)

Saad asked Claude to research and decide the Paper 1b design. The evidence review
([report](../research/tb_xray_generalization_evidence_2026-11-30.md), four parallel searches with
sources) supports these decisions; the university supervisor reviews them before the protocol is
frozen as v1 ([protocol, now v1](../../ml/protocols/paper1b_protocol_v1.md)).

| ID | Decision | Basis |
| --- | --- | --- |
| P1B-1 | Training sources: TBX11K, Shenzhen, Montgomery, in leave-one-source-out folds | All free and already checked; each has TB and normal images; no published TB study has measured multi-source training on an unseen site with CIs |
| P1B-2 | Held-out tests: VinDr-CXR (primary new site), the Pakistani set (exploratory), TB Portals (sensitivity only) | Never trained on; different countries |
| P1B-3 | Not used: Rahman/Kaggle compilations (leakage, source shortcut), TB Portals in training (TB only), IN-CXR (no TB label), PadChest (text-mined labels) | Evidence review, datasets section |
| P1B-4 | Arms: multi-source training; + histogram equalisation and photometric augmentation (no CLAHE); + TorchXRayVision initialisation (conditional); exploratory frozen RAD-DINO embeddings | Ranked evidence: clean evaluation, multi-source, cropping, CXR pretraining, normalisation; CLAHE harmed external AUROC in one study |
| P1B-5 | Not done: domain-generalisation algorithms | No consistent gain over plain training on chest X-rays |
| P1B-6 | Hygiene: test-side duplicate sensitivity analysis, shortcut audit, 3 seeds per arm | The 2026 study's leakage effect (up to +0.10) exceeded our crop effect |
| P1B-7 | WHO terms for any clinical statement: at least 90% sensitivity and 70% specificity against a bacteriological reference, threshold calibrated locally | WHO 2021 Module 2; 2025 CAD policy statement |

Open: the TBX11K licence differs between the register (CC BY-NC-SA 4.0) and the evidence review
(CC BY 4.0). Re-checked on 2026-12-01: the dataset page states CC BY 4.0 and the code repository
CC BY-NC-SA 4.0; the register keeps the stricter non-commercial reading.

## 2026-12-01 — security fix allowed before the two-week rule (Saad's decision)

`npm audit` reported a critical advisory in `cross-spawn` 7.0.6 (command injection on Windows when
spawning batch files; [GHSA-ghv9-86vm-4v8m](https://github.com/advisories/GHSA-ghv9-86vm-4v8m)),
reached only through development tools (the OpenAPI client generator, ESLint, Expo build helpers),
and failing the required `mobile-quality` check on every pull request. The fixed release, 7.1.2,
was published on 2026-11-29, newer than the `.npmrc` two-week cut-off. Saad chose to take the fix
now as a recorded one-time exception: the lockfile pins `cross-spawn` 7.1.2 by its registry
integrity hash (verified by `npm ci`), and an override lets `@hey-api/shared`, which asks for
exactly 7.0.6, use it. The `.npmrc` cut-off itself is unchanged. Same helper dependencies and Node
range as 7.0.6; generated API client unchanged; app tests pass.

## 2026-12-01 — Paper 1b protocol frozen as v1

[Protocol v1](../../ml/protocols/paper1b_protocol_v1.md) replaces draft v0.1 the same day, before
any Paper 1b model is trained, and is tagged `paper1b-protocol-v1`. It fixes the arm settings
(balanced sampling; histogram equalisation of the lung crop with gamma, blur and noise
augmentation; the TorchXRayVision `densenet121-res224-all` start), seeds 13, 42 and 2027, and the
arm A comparison on seed-averaged scores. Arm D's condition is met: Apache-2.0 code and no test
set among the pretraining data. The TorchXRayVision package (1.5.7, published 2026-10-18, older
than the two-week rule) is installed only in the Kaggle notebook to fetch its weights file, which
it loads with Python pickling; that file comes from the library's own GitHub release, and our
models are saved and loaded as plain state dicts. Models trained on the NLM sets are research
only and are never exported for the app.

## 2026-12-04 — demo-only glare limit for the expo (Saad's decision)

All eight Montgomery X-rays tried on the deployed bundle were rejected for glare: the frozen limit
(0.14% saturated pixels, the 99th percentile on TBX11K's selection split) is far below what real
films from another hospital show (0.7% to 6.5%, from white labels, borders and the diaphragm).
For the Venture Spark demo, a sandbox server may set `TB_DEMO_GLARE_MAX` (0.08 on the demo
laptop), which replaces only the glare limit of the loaded bundle. The frozen gate file, blur and
out-of-distribution limits, every Paper 1 number and the protocol are unchanged; without the
setting the server uses the frozen gate. This is itself a finding for Paper 1b: the quality gate
needs refitting on more than one source before it can serve other hospitals.
