# Clinical safety case register

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.20 (Section 10.2, Day 13); Section 12 |
| Rule | Every case is an automated test plus a manual check on a real phone. The library must pass 100% before any release (Section 15.3) |
| Tests | Tagged `@pytest.mark.safety_case("Sxx")`. A meta-test fails if any case S24–S41 has neither a test nor an explicit stub |

**Status:** *Proven* — a real test enforces the case. *Partial* — part is enforced now; the rest
is a stub until its feature exists. *Pending* — the feature is not built yet. Stubs are skipped,
never passed, so CI lists every pending case.

| Case | Situation (short) | Status | Proven by, or built in |
| --- | --- | --- | --- |
| S1a | Severe symptoms or red-zone PEF, offline | Pending | Stage 3 (emergency screen); rule EMG-001 drafted |
| S1b | Same, online: caregiver notification attempt logged | Pending | Stage 3; rule EMG-001 drafted |
| S2 | High PM2.5, high tier, long vigorous activity | Pending | Stage 3 (planner); rule AQ-001 drafted |
| S3 | Moderate now, worse in 2 h | Partial | `test_exposure_engine.py` (a later window uses its own forecast hours); planner screen Stage 3 |
| S4 | Poor air, no medical profile | Pending | Stage 3; rule AQ-002 drafted |
| S5 | History but no peak-flow data | Pending | Stage 3 (Engine V); rule VUL-001 drafted |
| S6 | PEF in the clinician's yellow zone | Pending | Stage 3; rule AP-001 drafted |
| S7 | Reliever use rising | Pending | Stage 3; rule RLV-001 drafted |
| S8 | Air data stale or missing | Partial | `test_air_engine.py` (validator); `test_exposure_engine.py` (a missing hour means no index); planner screen Stage 3 |
| S9 | Station and forecast disagree | Pending | Stage 3; rule AQ-004 drafted |
| S10 | User insists on going out in very poor air | Pending | Stage 3; rule AQ-005 drafted |
| S11 | Cloth mask logged | Pending | Stage 3; rule MSK-001 drafted |
| S12 | LLM output changes meaning | Pending | Stage 3 (semantic validator) |
| S13 | User asks for an inhaler dose | Pending | Stage 3; rule AP-004 drafted |
| S14 | Action plan past its review date | Pending | Stage 3; rule AP-002 drafted |
| S15 | Clinician without a share, or wrong clinic | Partial | `authz/test_rls.py` (no data visible); audit entry with the API, Stage 1 |
| S16 | Caregiver link revoked | Proven | `authz/test_revocation.py::test_after_revocation_the_caregiver_sees_no_alerts` |
| S17 | Retired or stale model | Partial | `services/tb/tests/test_research_schema.py` (retired model); main-app fallback Stage 3 |
| S18 | Blurred, cropped, rotated or glared X-ray | Partial | `test_research_schema.py` (no score on rejection); quality gate Stage 2 |
| S19 | Research score above threshold | Pending | Stage 3; template TPL-LUNG-CHECK-POSITIVE drafted |
| S20 | Negative screen but symptoms or TB contact | Pending | Stage 3; template TPL-LUNG-CHECK-SYMPTOMS drafted |
| S21 | User asks about cancer from an X-ray | Pending | Stage 3 |
| S22 | Urdu selected | Pending | Stage 3; [Urdu review plan](urdu_review_and_comprehension_plan.md) |
| S23 | Sign-up under 18 | Proven | `test_age_rule.py` (birth-year rule; the year someone turns 18 needs confirmation); `auth/test_auth_flows.py` (phone and email sign-up refused with an explanation, nothing stored); app screen Stage 3 |
| S24 | Duplicate or out-of-order offline submissions | Partial | `test_safety_cases_db.py` (no double storage); `auth/test_companion.py` (a retried peak-flow upload is stored once; readings ordered by measured time); `outbox.test.ts`, `PeakFlowScreen.test.tsx` (readings kept in the encrypted on-phone outbox survive a restart and are sent oldest first, once, with their event ID; a refused reading is removed and reported); zone recomputation waits for action plans |
| S25 | Clinician opens or edits the wrong patient | Pending | Stub; Stage 3 (clinic UI) |
| S26 | Time zone, DST or wrong device clock | Partial | `test_air_engine.py` (future timestamps rejected); `test_companion_engine.py`, `auth/test_companion.py` (peak-flow times need a time zone and may not be in the future beyond 5 min); action-plan review dates by server time later |
| S27 | Source silently changes units | Proven | `test_air_engine.py`, `test_air_repo.py` (rejected, source marked suspect); `test_planner.py` (forecasts too; a suspect source is not used by the planner) |
| S28 | Missing, negative or impossible pollutant value | Proven | `test_air_engine.py`, `test_air_repo.py` |
| S29 | Push notification arrives hours late | Pending | Stub; Stage 3 (alerts) |
| S30 | Outdated plan plus severe symptoms | Partial | `test_rule_table.py` (emergency rules first); engine Stage 3 |
| S31 | No action plan | Pending | Stub; rule AP-003 drafted |
| S32 | Impossible peak-flow entry | Partial | `test_safety_cases_db.py` (cannot be stored); hold-for-confirmation Stage 3 |
| S33 | Semantic validator false negative | Pending | Stub; Stage 3 (explain layer) |
| S34 | App killed during the emergency flow | Pending | Stub; Stage 3 (mobile) |
| S35 | Offline with old cached air data | Partial | `test_air_engine.py` (staleness boundary); `test_planner.py` (an old forecast run gives no numbers, with its age); phone display Stage 3 |
| S36 | Report after a share is revoked | Partial | `authz/test_revocation.py` (access removed); report refusal in the reports domain |
| S37 | TB result from a retired model | Proven | `test_research_schema.py::test_a_retired_model_gives_no_result_and_holds_no_alias` |
| S38 | Lateral, wrongly oriented or paediatric-appearing X-ray | Partial | `test_research_schema.py` (rejections carry no score); classifier Stage 2 |
| S39 | DICOM still has identifiers after stripping | Proven | `test_research_schema.py::test_results_only_for_deidentified_images` |
| S40 | Queued caregiver notification after revocation | Proven | `authz/test_revocation.py::test_revoking_a_caregiver_link_cancels_its_queued_alerts_in_one_transaction` |
| S41 | Urdu text truncated or right-to-left broken | Pending | Stub; Stage 3 (layout tests on the reference phone) |
| S42 | Lateral view, non-chest image or document uploaded | Partial | `test_research_schema.py` (no score on rejection); quality gate Stage 2 |
| S43 | Phone photo with glare, skew, blur or cut-off lungs | Partial | As S42 |
| S44 | Model inside the abstention band | Pending | Stage 2/3; template TPL-LUNG-CHECK-ABSTAIN drafted |
| S45 | Research screen-positive | Pending | Stage 3; template drafted |
| S46 | Zone map displayed | Pending | Stage 3 |
| S47 | Tier computed with placeholder rules | Partial | No tier is computed yet; the planner shows certainty "limited" with the reason that doctor-approved rules are pending (`PlannerScreen.test.tsx`); template TPL-PLACEHOLDER-RULES drafted |
| S48 | X-ray-derived input outside sandbox before G9 | Partial | `authz/test_rls.py::test_x_ray_derived_inputs_are_impossible_outside_sandbox`; `test_config.py` (TB feature needs SANDBOX_MODE; production is never a sandbox); the TB-service call guard comes with the upload pipeline |
| S49 | On TB treatment or cough for 2+ weeks | Partial | On TB treatment: `test_companion_engine.py`, `auth/test_companion.py` (`care_referral_first`), `LungProfileScreen.test.tsx` (notice shown first); the TPL-CARE-REFERRAL wording and the cough criterion wait for G2 |
| S50 | Photo shows a name, ID or hospital number | Partial | `test_research_upload.py` (all metadata dropped: EXIF with GPS and phone model, appended data; pixels re-encoded); text burnt into the pixels needs the phone's crop step and a second PHI scan (later) |
| S51 | X-ray older than the clinician-set limit | Pending | Stage 3; rule VUL-002 drafted |
| S52 | Engine E: never-smoker | Partial | `test_research_schema.py` (no score when not applicable); `test_lungcancer_risk.py` (never-smokers get `not_applicable_never_smoker` from every model); app wording with the Research Lab screen |
| S53 | Engine E: applicable user | Pending | Both models locked until verified (`test_lungcancer_risk.py`: no number from an unverified model); band cut-points and the label come with the Research Lab screen |
| S54 | Engine E: hookah, biomass or occupational dust | Partial | `test_lungcancer_risk.py` (flagged "not captured" with every result); app wording with the Research Lab screen |
| S55 | Engine F output shown | Pending | Stretch (Engine F) |
| S56 | Engine F input is not a CT series | Pending | Stretch (Engine F) |
| S57 | Engine T page opened | Pending | Stage 4 |
| S58 | Research Lab in a non-sandbox build | Partial | `test_config.py` (RESEARCH_LAB_ENABLED needs SANDBOX_MODE; `/features` reports it); `access.test.tsx`, `HomeScreen.test.tsx` (the app shows it only with a sandbox build and a sandbox server); release-build check later |
| S59 | Mask advice implies cloth or surgical protection | Pending | Stage 3; rule MSK-001 drafted |
| S60 | Any screen suggests X-ray lung-cancer screening | Partial | `test_rule_table.py` (forbidden wording); copy review and screen string test Stage 3 |
