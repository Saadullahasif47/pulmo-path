# Clinical rule table change log

Clinical change control (Master Plan Section 5.2 item 5). Every change to a rule table needs, in
this order:

1. the pulmonologist's sign-off (name and date in the table's `sign_off`);
2. a full run of the clinical safety test library (Section 12);
3. a version bump of the table;
4. a regulatory-impact note in `sign_off.regulatory_impact_note`.

Rule tables are never changed by an over-the-air update (Section 15.2 item 4).

| Version | Date | Change | Signed by |
| --- | --- | --- | --- |
| 0.1.0-draft | 2026-11-23 | First draft (Step 0.17): 17 rules and 14 templates restating the plan's requirements. Every clinical value and patient-facing text is `PENDING_CLINICIAN_REVIEW`. | Not signed (gate G2 open) |
