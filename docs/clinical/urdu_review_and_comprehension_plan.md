# Urdu review and comprehension test plan

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.20 (Section 10.2, Day 13); Section 12 "Urdu safety"; S22, S41 |
| Must be met before | Gate G5 (alpha) |
| Languages | Urdu (`ur-PK`, right to left), Roman Urdu (`ur-Latn-PK`), English (`en-PK`) |
| Decisions | DEC-18 to DEC-21 as revised by the supervisor on 2026-11-25 ([decision log](../decisions/decision_log.md)) |

A translation existing is not validation (Section 12). Every Urdu and Roman Urdu clinical,
emergency and action-plan string needs the translation process below **and** a comprehension test
with target users, with pass criteria set in the protocol before testing starts.

## 1. What is reviewed

All 14 templates in [`rule_table_v0.yaml`](../../services/api/rules/rule_table_v0.yaml) (emergency,
referral, action-plan, mask, Lung Check and the others), plus every other patient-facing clinical
string. No English fallback is allowed in an emergency (S22).

## 2. Translation and clinician review (DEC-20)

The ISPOR translation and cultural adaptation steps (Wild et al., Value in Health 2005):

1. **Two independent forward translations** from the signed English text: one by a clinical
   translator, one by a lay translator.
2. **Reconciliation** of the two into one version, with every disagreement logged.
3. **Blind back-translation** into English by a translator not involved in the forward
   translations.
4. **Clinician review** by the partner pulmonologist against the English text for meaning,
   polarity, certainty and tone. Backup reviewer: a second bilingual doctor at the partner
   hospital, **named in advance** (to be named by the pulmonologist).
5. **Cognitive debriefing** with 5-8 target users per script, before the comprehension test.
6. **Item-by-item decision log:** per string, every version, who changed it, why, the
   rule-table version and the outcome (approved, or changed and re-reviewed).
7. Roman Urdu follows a written **transliteration style guide**, written before the forward
   translation of Roman Urdu starts.

Any change to an approved string goes through clinical change control
([`CHANGELOG.md`](../../services/api/rules/CHANGELOG.md)) and is re-reviewed.

## 3. Comprehension test with target users

This involves people, so it runs only after ethics approval (Section 5; gates G3 and G5;
dependency register D2 and D12).

| Item | Plan |
| --- | --- |
| Participants | Adults (18+) with chronic respiratory conditions and adult caregivers (both represented), Urdu-script readers and Roman Urdu readers |
| Low literacy | At least 30% of each script group, screened by a pre-specified Urdu reading task and years of schooling (DEC-18) |
| Materials | The emergency screen, referral message, action-plan zones and smog guidance, shown on the reference phone |
| Method | Participants read each screen and answer short questions on what it tells them to do; answers are scored against the intended action |
| Sample size | 60 adults: 30 Urdu-script and 30 Roman Urdu readers (DEC-18) |
| Statistic | Two-sided 95% Clopper-Pearson lower bound of the share correct |
| Pass: red-zone and emergency screens | Lower bound above 80% overall (at least 55/60) **and** at least 27/30 in each script group (a consistency check, not an 80% claim) **and** zero dangerous actions, as defined per screen in advance by the pulmonologist (DEC-19) |
| Pass: other screens | Lower bound above 70% (at least 50/60) |
| Failure handling | A failed screen is rewritten, goes through Section 2 again and is retested on new participants who have never seen any version of it |
| Multiplicity | Testing many screens at 95% gives some false passes; this is stated in the report, or a family-wise adjustment is used for the red-zone screens |

Lower bounds at these counts (two-sided 95% Clopper-Pearson, checked 2026-11-25): 55/60 81.6%;
54/60 79.5%; 50/60 71.5%; 48/60 67.7%; 27/30 73.5%; 59/60 91.1%. The pass rules are coded and
tested in `ml/studies/comprehension.py` (`screen_result`), so results are scored the same way
every time.

## 4. Layout checks (S41)

Automated screenshot and layout checks in all three locales, on small and large screens at the
largest system font, on the reference phone. Truncated or reordered emergency text fails the build
(Section 15.4, Localization and accessibility). Built with the mobile screens in Stage 3.

## 5. Ethics (DEC-21)

Before recruitment: approval from the partner hospital IRB (site) and from IUB's ethics committee,
or IUB's written reliance on the hospital IRB; the NBC registration status of both committees is
recorded. Expedited or minimal-risk review is requested, not exemption. Informed consent is in
Urdu, with witnessed verbal consent for low-literacy participants. See the
[ethics route](../regulatory/irb_nbc_request.md).
