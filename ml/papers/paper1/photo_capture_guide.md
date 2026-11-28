# LungGuard-Photo capture guide (RQ2)

| Field | Value |
| --- | --- |
| Protocol | Paper 1 protocol Section 7; RQ2 |
| Kit | `python -m xray.train.cli photo-kit` (`ml/xray/data/photo_kit.py`) |
| Status | **Draft.** The split of the 300 images between the three sets is a proposal and needs approval, recorded as a dated amendment, before any photo is taken (decision log, 2026-11-28) |
| Images | Public datasets only. Never a patient's image (gates G3 and G8) |

## 1. What the kit contains

| File | Use |
| --- | --- |
| `capture_list.csv` | The link from each photo ID (P001-P300) to its source image, set, label and SHA-256. Keep it away from the person taking the photos |
| `capture_sheet.csv` | 1,800 rows: every photo ID x 3 phones x 2 lighting conditions, with the expected file name. Fill in `captured_at`, `operator` and `notes` |
| `display/P001.png` ... | The 300 source images, renamed by photo ID, so the screen shows neither the set nor the label |
| `manifest.json` | Seed 2027, the allocation rule, counts per set and label, and the SHA-256 of the list and of the split files it came from |

Proposed allocation: 153 internal test (56 TB, 97 normal), 122 Shenzhen (62 TB, 60 normal),
25 Montgomery (11 TB, 14 normal), proportional to each set's size and then to each label.

## 2. Building the kit on Kaggle (where the images are)

In a separate session, not a training one: attach the latest saved version as usual, set
`CODE_TAG = "engine-x-code-v0.7"` (the first tag with `photo-kit`; it changes nothing in
training), and add this cell after section 1b:

```python
step(
    "photo-kit",
    "--split-file",
    f"{WORK}/splits/splits.tsv",
    "--shenzhen",
    f"{WORK}/external/shenzhen.tsv",
    "--montgomery",
    f"{WORK}/external/montgomery.tsv",
    "--tbx11k-root",
    f"{TBX11K}/imgs",
    "--nlm-root",
    f"{DATA}/nlm",
    "--out",
    f"{WORK}/photo_kit",
)
```

Every copied image is checked against its split-file SHA-256. Download `photo_kit/` from the
version's output.

## 3. Capture

- **Screen:** one calibrated monitor, brightness and contrast fixed for the whole capture, the
  image shown full screen at its native aspect ratio, nothing else visible.
- **Phones:** the reference vivo V20 on Android 11, plus two others. Name the two others in
  `capture_sheet.csv` (replace `phone_2` and `phone_3`) **before** the first photo.
- **Lighting:** `office_overhead` (ceiling lights on, blinds closed) and `daylight_window`
  (daylight from a window, ceiling lights off). Take all of one condition in one session.
- **Each photo:** the whole image inside the frame, the phone roughly parallel to the screen,
  default camera app, no zoom, flash off. Save as the sheet's `expected_file`.
- **Retakes:** a blurred or cut-off photo may be retaken once; write it in `notes`. Never
  delete a photo because the model might find it hard.

## 4. After capture

Copy the photos with the filled-in sheet into one folder, check that every expected file exists,
and keep `capture_list.csv` with them. The photos are scored once, with the frozen model and
thresholds, like every external set (protocol Section 6).
