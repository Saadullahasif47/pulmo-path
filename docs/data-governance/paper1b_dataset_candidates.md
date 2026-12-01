# Extra chest X-ray datasets for Paper 1b (candidates, 2026-11-30)

**Decided 2026-12-01** (decision log, P1B-1 to P1B-3): training on TBX11K, Shenzhen and
Montgomery; VinDr-CXR, the Pakistani set and TB Portals (sensitivity only) as held-out tests;
TB Portals in training, IN-CXR, PadChest and the compilations not used. The evidence review
found that IN-CXR is labelled normal/abnormal (not TB) and that TB Portals holds TB patients
only; see [the evidence review](../research/tb_xray_generalization_evidence_2026-11-30.md).

Why: Paper 1's models are near-perfect on TBX11K's own internal test but much weaker on Shenzhen
and Montgomery ([summary](../../ml/results/paper1/summary.md)), the pattern of a model that
learned one source's image style as well as TB. More sources in training, and new sources kept
only for testing, are the main remedy. This list was researched on 2026-11-30; every row must be
checked against the source's own terms before download, and entered in the
[source and licence register](source_licence_register.md). **Accounts and data-access requests
are made by Saad**, never by Claude.

## Candidates

| Dataset | Where from | What it has | Access and terms (as found) | Proposed role |
| --- | --- | --- | --- | --- |
| **TBX11K** (have) | China | 11,200 images; TB boxes; active/latent | CC BY-NC-SA 4.0 (register S-entry) | Training |
| **Shenzhen** (have) | China (NLM) | 662 images (336 TB) | Public, NLM; cite | Training in 1b (it was a Paper 1 test set; its Paper 1 result stands) |
| **Montgomery** (have) | USA (NLM) | 138 images (58 TB) | Public, NLM; cite | Training in 1b (as above) |
| **TB Portals** | Belarus, Romania, Georgia, Azerbaijan, India ([NIAID](https://tbportals.niaid.nih.gov/where-do-our-cases-come-from)) | Chest X-rays and CT of TB patients with clinical and lab data | Free; a **Data Access Request** must be approved; citation guidelines ([access](https://tbportals.niaid.nih.gov/access-data)) | Training (TB cases from new scanners and countries) |
| **PadChest** | Spain ([paper](https://arxiv.org/abs/1901.07441)) | 160,000+ images from 67,000 patients; labels include tuberculosis and TB sequelae | Research Use Agreement; **no redistribution**; non-academic use case by case; asks that published models share code and weights ([agreement](https://bimcv.cipf.es/?p=4923)) | Training (TB and many healthy and other-disease images) |
| **VinDr-CXR** | Vietnam ([PhysioNet](https://www.physionet.org/content/vindr-cxr/)) | 18,000 images, 28 findings and diagnoses by radiologists, tuberculosis among them | PhysioNet **credentialed** access: account, CITI human-research training, signed data use agreement; research only; no sharing | **Held-out test** (new country, radiologist labels) |
| **IN-CXR** | India, National TB Prevalence Survey 2019-21 ([NIRT](https://www.nirt.res.in/html/xray.html)) | PA chest X-rays, normal and abnormal; DICOM; stated as usable for machine-learning tools | Registration on the NIRT site; size, labels and licence **to confirm after registration** (the site did not answer automated reading on 2026-11-30) | **Held-out test** (closest population to Pakistan) |
| **Pakistani set** (pending) | Pakistan | As described by its authors | Licence and label confirmation requested (D5, DEC-22) | Held-out test only, if the reply allows |
| **NIH ChestX-ray14** (have) | USA | 112,000 images; no TB label | CC0 (in the register) | Extra healthy images for training, optional |

Also checked: the "TB Chest X-ray Database" on IEEE DataPort and Kaggle is a **compilation of
other public sets** (including Shenzhen, Montgomery and Belarus), so using it would duplicate
images across training and test; it is **not proposed**
([list of TB datasets](https://github.com/vbookshelf/List-of-TB-and-Pneumonia-Datasets)). The
Indian DA and DB sets (78 and 75 images per class, two machines; Chauhan et al., PLoS ONE 2014)
have no download link found; NIRT may hold them.

## Pretrained chest X-ray models

| Model | What | Licence (as found) | Note |
| --- | --- | --- | --- |
| **TorchXRayVision** DenseNet-121 weights ([GitHub](https://github.com/mlmed/torchxrayvision)) | DenseNet-121 pretrained on several public chest X-ray sets (e.g. `densenet121-res224-all`) | Apache-2.0 on the model cards ([model card](https://huggingface.co/torchxrayvision/densenet121-res224-all)) | Trained at 224 px; which of its training sets overlap ours must be checked, so a test set never comes from data the weights saw |

## Before anything is downloaded

1. Saad reads each source's terms and makes the request or account (TB Portals, PadChest,
   PhysioNet with CITI training, NIRT).
2. Each source is added to the source and licence register with its terms and snapshot.
3. Duplicate search (perceptual hash, as in Paper 1) across every source, so no image is in both
   training and test.
4. The supervisor approves which sets are training and which are held-out tests (protocol 1b).
