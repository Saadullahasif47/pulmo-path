# Urdu review and comprehension test plan

| Field | Value |
| --- | --- |
| Step | Master Plan v2.1.1, Step 0.20 (Section 10.2, Day 13); Section 12 "Urdu safety"; S22, S41 |
| Must be met before | Gate G5 (alpha) |
| Languages | Urdu (`ur-PK`, right to left), Roman Urdu (`ur-Latn-PK`), English (`en-PK`) |

A translation existing is not validation (Section 12). Every Urdu and Roman Urdu clinical,
emergency and action-plan string needs a bilingual clinician review **and** a comprehension test
with target users, with pass criteria set in the protocol before testing starts.

## 1. What is reviewed

All 14 templates in [`rule_table_v0.yaml`](../../services/api/rules/rule_table_v0.yaml) (emergency,
referral, action-plan, mask, Lung Check and the others), plus every other patient-facing clinical
string. No English fallback is allowed in an emergency (S22).

## 2. Bilingual clinician review

1. A bilingual clinician (the partner pulmonologist or someone they name) reviews each Urdu and
   Roman Urdu string against the signed English text for meaning, polarity, certainty and tone.
2. Each review is recorded per string: reviewer, date, rule-table version and outcome (approved,
   or changed and re-reviewed).
3. Any change to an approved string goes through clinical change control
   ([`CHANGELOG.md`](../../services/api/rules/CHANGELOG.md)) and is re-reviewed.

## 3. Comprehension test with target users

This involves people, so it runs only under an ethics determination from the partner IRB
(gates G3 and G5; dependency register D2 and D12).

| Item | Plan |
| --- | --- |
| Participants | Adults (18+) with chronic respiratory conditions and adult caregivers, Urdu readers and Roman Urdu readers |
| Materials | The emergency screen, referral message, action-plan zones and smog guidance, shown on the reference phone |
| Method | Participants read each screen and answer short questions on what it tells them to do; answers are scored against the intended action |
| Sample size | Set in the protocol with the supervisor: `PENDING` |
| Pass criteria | Set in the protocol before testing (for example, the share of participants who identify the correct action for each emergency and red-zone screen): `PENDING` |
| Failure handling | A string that fails is rewritten, re-reviewed by the clinician and re-tested |

## 4. Layout checks (S41)

Automated screenshot and layout checks in all three locales, on small and large screens at the
largest system font, on the reference phone. Truncated or reordered emergency text fails the build
(Section 15.4, Localization and accessibility). Built with the mobile screens in Stage 3.

## 5. Open items for the supervisor

- Who performs the bilingual clinical review if the pulmonologist cannot.
- Sample size and pass criteria for the comprehension test (pre-set in the protocol).
- The ethics route for the comprehension test (partner IRB, dependency register D2).
