"""Image geometry, dataset-layout readers and the PyTorch boundary (protocol v1 Sections 2 and 4;
ADR-004)."""

import ast
import json
from pathlib import Path, PurePosixPath

import numpy as np
import pytest
from PIL import Image

from xray.data import images, sources
from xray.data.labels import Category, ImageClass
from xray.zones.geometry import Box
from xray.zones.weak_labels import TbBox

XRAY = Path(__file__).resolve().parents[1] / "xray"
PURE_PACKAGES = ("data", "zones", "metrics", "uncertainty", "quality", "analysis")
PURE_MODULES = ("contract.py", "train/protocol.py", "train/records.py")


def test_letterboxing_keeps_aspect_and_maps_masks_boxes_and_crops_consistently() -> None:
    box = images.Letterbox.for_shape((200, 100), size=64)
    assert (box.scale, box.pad_top, box.pad_left) == (0.32, 0, 16)

    pixels = np.ones((200, 100), dtype=np.float32)
    canvas = box.apply(pixels)
    assert canvas.shape == (64, 64)
    assert canvas[:, :16].max() == 0 and canvas[:, 16:48].min() > 0.99

    mask = np.zeros((200, 100), dtype=np.bool_)
    mask[50:150, 25:75] = True
    assert box.apply_mask(mask).sum() == pytest.approx(32 * 16, rel=0.1)
    assert box.apply_boxes([TbBox(25, 50, 50, 100)]) == [TbBox(24.0, 16.0, 16.0, 32.0)]
    assert box.to_source_box(Box(16, 24, 48, 40)) == Box(50, 25, 150, 75)
    assert images.crop(pixels, Box(10, 5, 20, 15)).shape == (10, 10)


def test_grayscale_loading_scales_8_and_16_bit_images(tmp_path: Path) -> None:
    Image.fromarray(np.full((4, 4), 255, dtype=np.uint8)).save(tmp_path / "a.png")
    Image.fromarray(np.full((4, 4), 1000, dtype=np.uint16)).save(tmp_path / "b.png")

    assert images.load_grayscale(tmp_path / "a.png").max() == pytest.approx(1.0)
    assert images.load_grayscale(tmp_path / "b.png").max() == pytest.approx(1.0)


def _coco() -> str:
    return json.dumps(
        {
            "categories": [
                {"id": 1, "name": "ActiveTuberculosis"},
                {"id": 2, "name": "ObsoletePulmonaryTuberculosis"},
            ],
            "images": [{"id": 7, "file_name": "tb0001.png"}, {"id": 8, "file_name": "tb0002.png"}],
            "annotations": [
                {"image_id": 7, "category_id": 2, "bbox": [1, 2, 3, 4]},
                {"image_id": 7, "category_id": 1, "bbox": [5, 6, 7, 8]},
                {"image_id": 8, "category_id": 2, "bbox": [1, 1, 2, 2]},
            ],
        }
    )


def test_tbx11k_lists_and_boxes_are_read_and_checked() -> None:
    listed = sources.tbx11k_images("tb/tb0001.png\ntb/tb0002.png\nhealth/h0001.png\n", _coco(), "x")

    assert [(i.path, i.image_class, i.boxes.count, i.category) for i in listed] == [
        ("tb/tb0001.png", ImageClass.TB, 2, Category.TB_ACTIVE),
        ("tb/tb0002.png", ImageClass.TB, 1, Category.TB_INACTIVE),
        ("health/h0001.png", ImageClass.HEALTHY, 0, Category.HEALTHY),
    ]
    assert [len(listed[0].boxes.active), len(listed[0].boxes.inactive)] == [1, 1]
    assert [sources.box_kind(n) for n in ("InactiveTB", "PulmonaryTuberculosis")] == [
        "inactive",
        "other",
    ]
    with pytest.raises(ValueError, match="expected 6600"):
        sources.read_tbx11k_list("tb/tb0001.png\n", "train")
    with pytest.raises(ValueError, match="non-TB"):
        sources.tbx11k_images("sick/tb0001.png\n", _coco(), "x")


def test_nlm_labels_and_listings_are_parsed() -> None:
    row = "<td class='link'><a href='{n}'>{n}</a></td><td class='size'>{s}</td>"
    html = row.format(n="MCUCXR_0001_0.png", s=5202442) + row.format(n="CHNCXR_0327_1.png", s=9)

    assert sources.nlm_listing(html) == [("MCUCXR_0001_0.png", 5202442), ("CHNCXR_0327_1.png", 9)]
    assert (sources.nlm_label("MCUCXR_0001_0.png"), sources.nlm_label("CHNCXR_0327_1.PNG")) == (
        0,
        1,
    )
    with pytest.raises(ValueError):
        sources.nlm_label("readme.txt")


def test_the_pakistani_set_is_read_by_class_folder_with_its_published_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for folder, count in (("Normal", 2), ("Tuberculosis", 3)):
        (tmp_path / folder).mkdir()
        for i in range(count):
            Image.fromarray(np.zeros((8, 8), dtype=np.uint8)).save(tmp_path / folder / f"{i}.png")

    with pytest.raises(ValueError, match="expected"):
        sources.pakistan_images(tmp_path)
    monkeypatch.setattr(sources, "PAKISTAN_EXPECTED", {1: 3, 0: 2})
    found = sources.pakistan_images(tmp_path)
    assert sorted(label for _, label in found) == [0, 0, 1, 1, 1]
    assert sources.pakistan_label(PurePosixPath("TB images/x.png")) == 1
    with pytest.raises(ValueError, match="unknown class"):
        sources.pakistan_label(PurePosixPath("other/x.png"))


def test_border_blanking_keeps_the_shape() -> None:
    pixels = np.ones((20, 10), dtype=np.float32)
    blanked = images.blank_border(pixels, 0.1)

    assert blanked.shape == (20, 10) and pixels.min() == 1.0
    assert blanked[:2].max() == 0 and blanked[:, -1].max() == 0 and blanked[2:-2, 1:-1].min() == 1
    with pytest.raises(ValueError):
        images.blank_border(pixels, 0.5)


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module.split(".")[0])
    return found


def test_the_analysis_code_never_imports_pytorch() -> None:
    """ADR-004 item 2: every number in Paper 1 comes from code that runs without PyTorch."""
    files = [p for pkg in PURE_PACKAGES for p in (XRAY / pkg).rglob("*.py")]
    files += [XRAY / m for m in PURE_MODULES]
    assert len(files) > 10
    offenders = {p.name for p in files if _imports(p) & {"torch", "torchvision"}}
    assert offenders == set()


def test_the_kaggle_notebook_runs_the_reviewed_code_and_holds_no_secret() -> None:
    notebook = json.loads(
        (XRAY.parent / "notebooks" / "engine_x_kaggle.ipynb").read_text(encoding="utf-8")
    )
    source = "".join("".join(cell["source"]) for cell in notebook["cells"])

    assert 'CODE_TAG = "engine-x-code-v1.0"' in source
    assert 'get_secret("GITHUB_TOKEN")' in source
    assert "ghp_" not in source and "github_pat_" not in source
    # The internal test is scored only by code that holds the committed frozen points (5c);
    # the packing cell only names the file. Nowhere else.
    for cell in notebook["cells"]:
        text = "".join(cell["source"])
        if cell["cell_type"] == "code" and "internal_test" in text:
            assert "ml/results/frozen" in text or "KEEP = (" in text
    assert "!python -m " not in source  # every step runs unbuffered (-u), so progress shows live
    # Bulky data stays out of /kaggle/working (saved output is capped); sessions can resume.
    assert "{WORK}/nlm" not in source and "{WORK}/tbx11k_raw" not in source
    assert "carry.find_saved" in source and "carry.pack" in source


def _as_python(cell_source: str) -> str:
    """IPython shell lines (``!cmd``) as ``pass`` at the same indent, so the cell compiles."""
    out = []
    for line in cell_source.splitlines():
        stripped = line.lstrip()
        out.append(line[: len(line) - len(stripped)] + "pass" if stripped.startswith("!") else line)
    return "\n".join(out)


def test_every_notebook_code_cell_is_valid_python() -> None:
    notebook = json.loads(
        (XRAY.parent / "notebooks" / "engine_x_kaggle.ipynb").read_text(encoding="utf-8")
    )
    for index, cell in enumerate(notebook["cells"]):
        if cell["cell_type"] == "code":
            compile(_as_python("".join(cell["source"])), f"cell {index}", "exec")
    assert all(cell["cell_type"] != "code" or cell["outputs"] == [] for cell in notebook["cells"])
