# LungGuard AI — Intended Use v2 (current)

| Field | Value |
| --- | --- |
| Document | Intended Use, version 2 (current) |
| Date | 2026-11-19 |
| Scope | Track A plus the Track B research modules (Master Plan v2.1.1, Sections 2.1 and 5.4–5.10) |
| Relation to v1 | Sections 1–9 of [Intended Use v1](intended_use_v1.md) apply unchanged. v2 adds Sections 10–13 for the research modules. |
| Purpose of this document | Basis for the separate DRAP/MDB pathway question for Track B |
| Regulatory status | Track A: **undetermined — pending a written DRAP/MDB response**. Track B: **research only**; never enabled for the public before intended-use validation and DRAP authorization (gate G9). |

## 10. Track B research modules

Track B is the research core of the final-year project. During the project it runs only on
public, licence-cleared images and is shown only in a clearly labelled research view. Pakistani
patient images are used only after ethics approval and data-use agreements (gates G3 and G8).

### 10.1 Lung Check (Engine X)

- **Input:** a frontal chest X-ray as DICOM, PNG/JPEG or a phone photo of a film or screen.
  Identifiers (DICOM tags, EXIF data) are removed. If a photo shows a name, ID or hospital number,
  the user is warned and asked to crop or blur it before upload.
- **Quality gate:** images that are lateral, not a chest X-ray, blurred, glared, cut off or unlike
  the training data are rejected with the specific reason and a retake guide. No score is given.
- **Outputs:** a research screening score for TB-consistent findings, a map of six lung zones
  (right and left upper, middle and lower) with the count of zones the model marked (0–6), an
  uncertainty value and a decision state: screen-positive (research), screen-negative (research),
  abstain or rejected for quality.
- **Fixed wording:**
  - Screen-positive: "Research screening result — TB is not confirmed here; clinical testing such
    as GeneXpert is needed."
  - Abstain: "Result not reliable; ask a doctor to read this X-ray."
  - Zone map: "Areas the model marked; not a diagnosis; a doctor must interpret the X-ray."
  - A negative screen still recommends clinical evaluation when the person reports a cough for
    2 weeks or more or contact with someone with TB.

### 10.2 X-ray input to the vulnerability tier

The count of marked zones and the X-ray date may be used as an input to the vulnerability tier
only in sandbox mode before gate G9. An X-ray older than the clinician-set limit lowers
reliability. TB status is never inferred from the X-ray alone. Anyone on TB treatment, or with a
cough for 2 weeks or more, sees a care and referral message first and smog guidance second.

### 10.3 Research Lab

A separate area behind the `RESEARCH_LAB_ENABLED` flag, in sandbox builds only. Health screens
never show its outputs.

- **Lung Cancer Risk (Engine E):** published models PLCOm2012noRace and Bach 2003; no new model is
  trained. People who have never smoked, are outside the model's age range or have missing inputs
  get no score. Results are shown as a band (lower, intermediate or higher), never a bare
  percentage, labelled "Research estimate from a model developed in North America; not validated
  in Pakistan; not a diagnosis", with the next step "discuss your lung health and screening
  options with a doctor".
- **CT Nodule research (Engine F):** research on public CT datasets; output reads "nodule research
  score; not a cancer diagnosis".
- **TB Progression (Engine T):** protocol page only — "Research protocol — no risk is calculated".

## 11. What the research modules do not do

- They do not provide a diagnosis of TB, cancer or any other disease, and never state that a
  person has TB.
- They never offer chest X-ray screening for lung cancer and give no cancer result from an X-ray.
- They do not measure smog damage: an X-ray is used only for existing structural changes, mainly
  from TB.
- They give no "percentage" score of lung condition or damage severity.

## 12. Users and exclusions

The same adult users as Track A (Section 2 of v1), in a research or sandbox setting only.
People under 18 are excluded. The quality gate rejects images that look paediatric.

## 13. Change from v1

v2 adds the Track B research modules as the project's research core (Master Plan v2.0 and v2.1).
Track A is unchanged.
