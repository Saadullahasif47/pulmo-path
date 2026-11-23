# Clinical rule specification (draft for the pulmonologist)

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.17 (Section 10.2, Day 13); feeds gate G2 |
| Rule table | [`services/api/rules/rule_table_v0.yaml`](../../services/api/rules/rule_table_v0.yaml), version `0.1.0-draft` |
| Status | **Draft. Not signed.** Every clinical value and every patient-facing text is `PENDING_CLINICIAN_REVIEW` |
| Change control | [`services/api/rules/CHANGELOG.md`](../../services/api/rules/CHANGELOG.md) |

The rule engine (Engine B) decides every recommendation; no language model ever decides,
calculates, doses or diagnoses (Section 3, Architectural Law 2). This draft lists the rules the
plan already requires, so the pulmonologist can set and sign the clinical content. Nothing
clinical is invented here, and a test fails the build if any value is filled in before sign-off.

## How a rule is written

| Field | Meaning |
| --- | --- |
| `id`, `title` | Stable identifier and name |
| `priority` | Order of evaluation; emergency rules are 0 and always run first |
| `plan_refs`, `safety_cases` | Where the requirement comes from |
| `applies_when` | The user state that triggers the rule |
| `action` | What the app does |
| `abstention` | When the rule withholds advice instead |
| `templates` | Fixed clinician-approved texts it may show (English and Urdu) |
| `needs_network`, `uses_llm` | Emergency rules need neither; no rule uses the language model |
| `values` | Clinical values the pulmonologist sets |

## What the pulmonologist is asked to set

| Rule | Values to set |
| --- | --- |
| EMG-001 Emergency signs | Emergency triggers; target time to show the emergency screen |
| REF-001 Referral first | Criteria for suspected active TB |
| AP-001 Yellow zone | How zone boundaries come from the patient's plan |
| AP-002 Plan review due | Review interval |
| AP-003 No action plan | Content of the general guidance |
| RLV-001 Reliever use | One rule per regimen: ICS-formoterol as needed, MART, ICS plus SABA, SABA only, other |
| PEF-001 Implausible peak flow | Plausible range |
| VUL-001 Vulnerability tier | Weights for TB history (and self-reported vs confirmed), chronic conditions, symptoms, peak-flow bands; tier cut-points |
| VUL-002 X-ray input (sandbox) | Weight of the involved-zone count; maximum X-ray age |
| AQ-001 Guidance by tier | PM2.5 bands per tier for later, shorter, lighter or indoor options |
| AQ-002 No profile | General-population bands |
| AQ-004 Sources disagree | Which option counts as more protective |
| AQ-005 Very poor air | Definition of very poor air |
| All templates | English and Urdu text for the 14 templates, including the emergency text |

Rules without values to set (AP-004 dose questions, AQ-003 stale data, MSK-001 mask advice,
LC-001 Lung Check wording) still need their templates approved.

## Rules that are not clinical values

- The air-data staleness limit (`AQ_STALE_AFTER_MIN`) and station distance (`AQ_MAX_STATION_KM`)
  are configurable data-quality defaults (Section 13.2), validated in Stage 2.
- The exposure index and its activity weights are specified in
  [`engine_a_exposure_index_spec.md`](engine_a_exposure_index_spec.md).

## Sign-off

Signing means setting every value and template, recording the reviewer and date in
`sign_off`, writing a regulatory-impact note, running the safety library, and bumping the
version (Section 5.2 item 5). Until then the app shows the sandbox banner `TPL-PLACEHOLDER-RULES`
(S47).
