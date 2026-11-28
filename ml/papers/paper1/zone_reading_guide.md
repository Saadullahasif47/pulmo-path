# LungGuard-Zone reading guide (RQ3, Study 4)

Status: **draft**. Which images are read is a proposal (decision log, 2026-11-29) and must be
approved and recorded as a dated protocol amendment before any reading. The radiologist's terms
are agreed in writing first (plan tracker row 0.23), and the ethics determination comes before
the RQ3 reading (protocol Amendment 3, DEC-21).

## What is read

| Part | Images | Purpose |
| --- | --- | --- |
| Pilot | 40 (`ZP01`-`ZP40`) | Checks the zone rule used for training labels. It never involves the model. |
| Main | 150 (`ZR001`-`ZR150`) | RQ3: agreement between the radiologist and the model's six zones. |

All images are public TBX11K chest X-rays (internal test split) that passed the lung-mask check.
The two parts share no image. The pilot is read and analysed first: if it shows the rule needs
changing, the change is a dated amendment made **before** the main reading starts.

## Blinding

- The radiologist gets only `display/pilot/` or `display/main/` and the matching blank sheet.
  Images are named by reading ID in a shuffled order.
- Never given: `key.csv` (links each ID to its source file and category), the model's output,
  the TBX11K boxes or labels, and the file names.
- Each part is read in one sitting or several. The radiologist does not discuss images with
  anyone involved in training the model.

## How to read each image

The image is a frontal chest X-ray in radiological convention: the patient's **right lung is on
the left of the image**. Each lung is split into upper, middle and lower thirds of its own
height, from the apex to the lowest point of that lung (the Timika convention, Ralph et al.,
Thorax 2010). That gives six zones:

| Column | Zone |
| --- | --- |
| `RU`, `RM`, `RL` | Patient's right lung: upper, middle, lower third |
| `LU`, `LM`, `LL` | Patient's left lung: upper, middle, lower third |

For each zone, write **1** if it shows findings of **active** tuberculosis, otherwise **0**.
Healed or inactive changes alone (for example calcified nodules or fibrotic scars without signs
of activity) are 0. A finding that crosses a zone border counts in every zone it reaches.

If an image cannot be read (wrong view, cut off, unreadable quality), write `readable` = 0 and
leave the zones empty; such images are counted and left out of the agreement. Otherwise
`readable` = 1 and all six zones are filled.

`reader` is your initials, `read_at` the date (YYYY-MM-DD), and `notes` is optional free text
with no patient information (there is none in these public images).

## Sheet format

One row per image, comma-separated, header exactly:

```text
reading_id,RU,RM,RL,LU,LM,LL,readable,reader,read_at,notes
```

The analysis refuses a sheet with a missing or repeated ID, an ID from the other part, or a
zone that is not 0 or 1. Nothing is computed until the sheet is complete.

## Making the kit and analysing it

```sh
python -m xray.train.cli zone-reading-kit --split-file splits/splits.tsv \
  --records records/records.json --root <TBX11K>/imgs --out zone_kit
python -m xray.analysis.cli zone-agreement --part pilot --key zone_kit/key.csv \
  --sheet pilot_filled.csv --records records/records.json --out pilot_agreement.json
python -m xray.analysis.cli zone-agreement --part main --key zone_kit/key.csv \
  --sheet main_filled.csv --records records/records.json \
  --frozen ml/results/frozen/densenet121-crop.json \
  --scores <the 5 DenseNet-121 crop internal_test score files> --out rq3_agreement.json
```

The pilot reports agreement with the weak-label rule only. The main reading reports agreement
with the model, and with the weak labels alongside. Both give, per zone, Cohen's kappa with a
bootstrap 95% CI (2,000 resamples by image, seed 2027), PABAK and each reading's prevalence. The
mean absolute error of the 0-6 involved-zone count is a secondary measure.
