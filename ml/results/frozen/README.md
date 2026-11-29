# Frozen operating points (Paper 1)

Fitted on the calibration split only, from the results zip checked by `check-incoming` (code
`engine-x-code-v0.8`, 22 runs, 72 files verified), with
`python -m xray.analysis.cli freeze`, on 2026-11-30, **before any internal-test or external image
was scored**. The commit that adds these files is the proof of that order (protocol Sections
5-6). They are never refitted; evaluation reads them as they are.

Each file holds the temperature, the six zone temperatures, the operating threshold (highest
threshold with at least 90% sensitivity for active TB on calibration) and the abstention band,
with the calibration statistics it was chosen on. These are fitted parameters, not results.

| File | Seeds averaged | Calibration images | Active-TB definition images | Band guarantee met | SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `densenet121-crop.json` | 5 | 533 | 517 | no (pre-specified fallback) | `2b5ebb2022d35fb9d3f28835b9677b6833366a43c5f19e7ab72f43ec30c17ced` |
| `densenet121-full.json` | 5 | 533 | 517 | no (pre-specified fallback) | `a122f1944498e0204428593ca7eaf2db6c15e6393eeb4655cf2b39a4db4aa02e` |
| `efficientnet_b0-crop.json` | 3 | 533 | 517 | no (pre-specified fallback) | `456570784b0e93dec55c6fa97bdbcbec949d209dc6ed2814efda2f18ffcc7dbc` |
| `efficientnet_b0-full.json` | 3 | 533 | 517 | no (pre-specified fallback) | `356cadce63155f3daee848cb1575b14cd5b253e4a8be6dc2cb05a1144e2048d0` |
| `mobilenet_v3_large-crop.json` | 3 | 533 | 517 | no (pre-specified fallback) | `7d719ba7887c5556d86a10300a1ccb511095df81ec38444585a19fc8a9e9e5a4` |
| `mobilenet_v3_large-full.json` | 3 | 533 | 517 | no (pre-specified fallback) | `d7dd1d86f22ca214b5a65df55fe205da0be996657edd6c7f8703db6b35da077c` |

**Band guarantee not met for any model (reported as is).** For no candidate band with coverage
of at least 50% was the one-sided 95% Clopper-Pearson upper bound of missed TB among answered TB
cases at most 10%, so the pre-specified fallback was used: the band with the lowest upper bound,
narrowest on ties (protocol Section 4 item 7; Amendment 1 item 6; Amendment 3 item 4; `xray.uncertainty.selective`).
The frozen band is therefore narrow and refers few images; the risk it leaves is reported under
RQ4 and is not adjusted.

The quality gate is not frozen yet: which split fits its out-of-distribution model waits for
the supervisor (decision log, 2026-11-29).
