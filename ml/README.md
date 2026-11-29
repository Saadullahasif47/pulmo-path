# ml

Research code for the models (Master Plan Sections 5 and 9). No dataset, image or model weight is
committed here (see `.gitignore`).

| Folder | Purpose |
| --- | --- |
| `data/` | Never committed: DVC pointers and licence manifests only |
| `xray/` | Engine X: `seg/`, `quality/`, `tb/`, `zones/`, `uncertainty/`, `photo/`, `export_onnx/` |
| `lungcancer_risk/` | Engine E: `plcom2012_norace.py`, `bach.py`, `applicability.py`, `test_cases/` |
| `ct_nodule/` | Engine F (stretch): `luna16_fpr/`, `luna25_malignancy/` |
| `tb_progression/` | Engine T: `protocol/` (Study 6 draft), `data_dictionary/`, `sample_size.py` (planning grid; no model) |
| `exposure/` | Engine A research and replay analysis |
| `risk/` | Optional Engine C |
| `protocols/` | Pre-specified evaluation protocols (tagged in git before training) |
| `model_cards/` | Model cards and deployment manifests |
