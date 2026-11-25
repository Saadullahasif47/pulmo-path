# Source and licence register

Master Plan v2.1.1, Step 0.8 (Section 4.5; Section 2.3). Every dataset and API is recorded
here before use. Each licence below was checked against the live page on 2026-11-19, and the
page was saved byte-for-byte under [`docs/sources/2026-11-19/`](../sources/2026-11-19/)
(SHA-256 in `SHA256SUMS`). Air-quality providers are later also recorded per value in the
`data_sources` table (Section 8); this file is the human-readable register.

Where a licence page and the plan's decision differ, the plan's more restrictive decision
applies until written confirmation arrives (see the open items in the
[dependency register](../regulatory/dependency_register.md)).

## Register

| ID | Source and owner | Licence (as published) | Commercial use | Modification | Redistribution | Attribution | Version / accessed | Proof file | Plan claims that depend on it |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | **TBX11K** — Media Computing Lab, Nankai University ([project page](https://mmcheng.net/tb/), [licence file](https://github.com/yun-liu/Tuberculosis/blob/master/LICENSE.md)) | Conflicting: project page says the dataset is CC BY 4.0; repository `LICENSE.md` says "The code is released under" CC BY-NC-SA 4.0, commercial use needs permission; Academic Torrents record lists CC BY 4.0 | **No** until written permission (plan decision; D10) | Yes, for research | Not planned | Cite Liu et al., CVPR 2020 | Accessed 2026-11-19 | `tbx11k_project.html`, `tbx11k_licence.md`, `tbx11k_academictorrents.html` | Engine X TB classifier training; weak zone labels; Paper 1 internal test |
| S2 | **Shenzhen and Montgomery** — U.S. National Library of Medicine, LHNCBC ([page](https://lhncbc.nlm.nih.gov/LHC-publications/pubs/TuberculosisChestXrayDatasets.html)) | No licence stated; de-identified, ethics review exempted; users asked to cite two publications | **Not stated** — research evaluation only unless written terms permit (plan) | Not stated | Not stated — do not redistribute | Cite Jaeger et al. 2014 and the companion paper named on the page | Accessed 2026-11-19 | `nlm_tb_datasets.html` | External TB test; lung segmentation training |
| S3 | **Pakistani TB chest X-ray set** — Mendeley Data ([doi:10.17632/8j2g3csprk.3](https://doi.org/10.17632/8j2g3csprk.3)) | CC BY 4.0 on the dataset page. The site footer reserves rights "including for text and data mining, AI training" but states that Creative Commons terms apply to open-access content | Yes under CC BY; plan limits use to **external test only** | Yes | Yes, with attribution (not planned) | Cite the dataset DOI | Version 3; accessed 2026-11-19 | `pakistan_tb_mendeley.html` | External Pakistani test (Paper 1). Label provenance unconfirmed (D5) |
| S4 | **CheXmask** — PhysioNet ([doi:10.13026/3705-zg36](https://doi.org/10.13026/3705-zg36)) | CC BY 4.0 (masks only; source images under their own terms) | Yes (masks) | Yes | Yes, with attribution | Cite the CheXmask database | v1.0.0; a newer version exists (doi:10.13026/6eky-y831); accessed 2026-11-19 | `chexmask_physionet.html` | Lung segmentation training (masks with Dice RCA ≥ 0.7) |
| S5 | **CheXpert / CheXphoto** — Stanford AIMI ([page](https://aimi.stanford.edu/datasets/chexpert-chest-x-rays)) | Stanford research-use terms at download; commercial use through AIMI's separate commercial programme | **No** (plan: research benchmark only; nothing trained on it enters the product) | Per agreement | No | Cite doi:10.71718/y7pj-4v93 | Accessed 2026-11-19 | `chexpert_aimi.html` | Optional photo-robustness benchmark |
| S6 | **LUNA16** — grand-challenge ([data page](https://luna16.grand-challenge.org/Data/)) | CC BY 4.0; underlying LIDC-IDRI is CC BY 3.0 | Yes | Yes | Yes, with attribution | Cite LUNA16 and LIDC-IDRI | Accessed 2026-11-19 | `luna16_data.html` | Engine F1 (stretch) |
| S7 | **LungLocAI-3D candidate patches** — IEEE DataPort ([page](https://ieee-dataport.org/documents/lunglocai-3d-isotropic-3d-lung-nodule-candidate-patches-and-engineered-features-derived)) | CC BY 4.0 | Yes | Yes | Yes, with attribution | Cite the dataset, LUNA16 and LIDC-IDRI | Accessed 2026-11-19 | `lunglocai_ieee.html` | Engine F1 without the 111 GB raw scans |
| S8 | **LUNA25 public development set** — Zenodo ([doi:10.5281/zenodo.14223624](https://doi.org/10.5281/zenodo.14223624)) | CC BY 4.0 | Yes | Yes | Yes, with attribution | Cite the dataset and Peeters et al. 2026 | v1.0.0 (2025-02-28); accessed 2026-11-19 | `luna25_zenodo.json` | Engine F2 (stretch) |
| S9 | **AAMOS-00** — University of Edinburgh DataShare ([doi:10.7488/ds/3775](https://doi.org/10.7488/ds/3775)) | CC BY 4.0, with recommended acknowledgement wording | Yes | Yes | Yes, with attribution | Use the depositors' acknowledgement text recorded in the proof file | Accessed 2026-11-19 | `aamos00_datashare.html`, `aamos00_datashare_api.json` | Paper 2 feasibility check only (Engine C removed from the FYP, DEC-17) |
| S10 | **OpenAQ** — OpenAQ ([licences](https://docs.openaq.org/resources/licenses)) | Per source; the API exposes `commercialUseAllowed`, `attributionRequired`, `modificationAllowed`, `redistributionAllowed`, `shareAlikeRequired`, `sourceUrl` | Per source — drop sources that forbid it | Per source | Per source | Per source | Accessed 2026-11-19 | `openaq_licenses.html` | Air module; exposure research; replay study |
| S11 | **Open-Meteo Air Quality API** — Open-Meteo ([terms](https://open-meteo.com/en/terms), [pricing](https://open-meteo.com/en/pricing)) | Free API: non-commercial only, under 10,000 calls/day, 5,000/hour, 600/minute; data CC BY 4.0. A subscription grants a commercial-use licence | **No** on the free tier; paid plan before any commercial use (D9) | Yes (CC BY 4.0) | Yes, with attribution | Open-Meteo attribution required | Accessed 2026-11-19 | `openmeteo_terms.html`, `openmeteo_pricing.html` | Air module forecasts (development) |
| S12 | **Punjab EPA / ICIMOD air-quality platform** ([press release](https://icimod.org/press-release/punjab-unveils-advanced-air-quality-dashboard-to-strengthen-pollution-monitoring/), 14 Sep 2026) | No data licence published; the platform's 72-hour PM2.5 forecast is confirmed | **Not established** — pending agreement (D8); no scraping | Not established | Not established | — | Accessed 2026-11-19 | `icimod_punjab.html` | Preferred local forecast once an agreement exists |
| S13 | **Asthma Control Test (ACT)** — QualityMetric ([User's Guide, 2009 printing](https://ppopderm.org/app/uploads/2024/09/Asthma-Control-Test-ACT-User27s-Guide_2009.pdf)) | Licence required for any use; non-commercial scholarly research is routinely royalty-free (an administrative fee may apply); other use pays royalties | **No** — not used until written terms arrive (D6) | No | No | — | 2009 printing hosted by a third party; accessed 2026-11-19 | `act_users_guide.pdf` | None in v1 (LungGuard uses its own clinician-written questions) |
| S14 | **GINA 2026 Strategy Report** — Global Initiative for Asthma ([page](https://ginasthma.org/2026-gina-strategy-report/)) | "No additions or changes may be made"; commercial or promotional use requires GINA approval | **No** without approval (D7) | No | No | Cite the report and version | 2026 report; accessed 2026-11-19 | `gina_2026.html` | Evidence source only; GINA wording, tables and figures are never copied |
| S15 | **PLCOm2012 R implementation** — resplab ([source](https://rdrr.io/github/resplab/PLCOm2012/src/R/plcom2012.R)) | GPL-3 | Code not reused | — | — | Cite the package | Accessed 2026-11-19 | `plcom2012_description.txt` | Engine E verification: its published example values only; never copy its code |
| S16 | **EPA Exposure Factors Handbook, Chapter 6** — U.S. Environmental Protection Agency ([PDF](https://www.epa.gov/system/files/documents/2025-01/efh-chapter06_508.pdf)) | U.S. Government work | Yes | Yes | Yes | Cite U.S. EPA Exposure Factors Handbook, Chapter 6 (Table 6-2) | Chapter dated Sep 2011; file published Jan 2025; accessed 2026-11-19 | `epa_efh_chapter06.pdf` | Engine A activity weights (`exposure-pm25-v1`) |
| S17 | **NIH ChestX-ray14** images (for CheXmask segmentation masks) — NIH Clinical Center | To be verified and saved as a dated snapshot before download (ML-1); used only to train lung segmentation | Pending verification | Pending | Not planned | Cite the dataset paper | Not yet accessed | — | Lung-segmentation training (Paper 1 protocol v1, Section 2) |

## Findings from this verification

1. **TBX11K licence conflict (S1).** The dataset's own project page states CC BY 4.0, while the
   repository `LICENSE.md` that the plan treats as canonical opens with "The code is released
   under" CC BY-NC-SA 4.0. Decided 2026-11-24 ([DEC-07](../decisions/decision_log.md)): TBX11K
   is used for the FYP research and Paper 1, which the non-commercial licence allows; commercial
   use of TBX11K-trained models still needs written permission. The D10 email is optional.
2. **Mendeley site footer (S3).** The plan flagged a possible conflict. The saved page shows the
   footer itself defers to Creative Commons terms for open-access content.
3. **ACT source (S13).** The plan's link is a 2009 printing on a third-party site. Current terms
   must come from QualityMetric directly (D6).
4. **PLCOm2012 code (S15).** GPL-3 applies to the code. LungGuard implements the published
   equations itself and uses the package only for its example values.
5. **CheXmask (S4).** A newer version exists than the one the plan cites; the version used must
   be recorded at download.

## Not yet verified (record before use)

| Source | Where the plan uses it | Verify by |
| --- | --- | --- |
| NIH ChestX-ray14 images | Segmentation and out-of-distribution pool (Section 4.1) | ML-1 download (Stage 2) |
| JSRT lung masks | Segmentation training (Section 5.4) | ML-1 download (Stage 2) |
| TorchXRayVision pretrained weights | Research baseline only (Section 2.3) | Before the baseline run |
| CheXphoto dataset page | Optional benchmark (Section 4.1) | Before download |
| Gemini API terms | Non-critical rephrasing (Section 3) | Before first use (Stage 3) |
