"""CheXmask decoding, the NLM downloader and the data steps of the pipeline command
(protocol v1 Sections 2-3; Amendment 2). Tiny generated files only exercise code paths."""

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from xray.data import chexmask, download, sources
from xray.data.download import NLM_ROOT, download_nlm
from xray.data.labels import Category
from xray.train import cli
from xray.zones.weak_labels import TbBox


def _rle(mask: np.ndarray) -> str:
    """Row-major, 1-based start/length pairs (the layout decode_rle reads)."""
    flat = np.concatenate([[0], mask.ravel().astype(np.int8), [0]])
    edges = np.flatnonzero(np.diff(flat))
    starts, ends = edges[0::2], edges[1::2]
    return " ".join(f"{s + 1} {e - s}" for s, e in zip(starts, ends, strict=True))


def _lungs(size: int = 100) -> tuple[np.ndarray, np.ndarray]:
    """(patient's left lung, patient's right lung); the left one is on the image's right."""
    left = np.zeros((size, size), dtype=np.bool_)
    right = np.zeros((size, size), dtype=np.bool_)
    right[10:70, 10:40] = True
    left[20:80, 60:90] = True
    return left, right


def _row(left: np.ndarray, right: np.ndarray, image_id: str = "00000001_000.png") -> str:
    return f'"{image_id}",0.8,0.9,"[]","{_rle(left)}","{_rle(right)}","",100,100'


# The real first line of ChestX-Ray8.csv on PhysioNet (checked on 2026-11-26).
HEADER = (
    "Image Index,Dice RCA (Mean),Dice RCA (Max),Landmarks,Left Lung,Right Lung,Heart,Height,Width"
)


def test_rle_masks_decode_and_pass_the_layout_check() -> None:
    left, right = _lungs()
    rows = list(chexmask.read_rows(f"{HEADER}\n{_row(left, right)}\n"))

    assert rows[0].image_id == "00000001_000.png" and rows[0].dice_rca_mean == 0.8
    assert np.array_equal(chexmask.decode_rle(rows[0].left_rle, 100, 100), left)
    assert np.array_equal(chexmask.verified_lung_mask(rows[0]), left | right)


def test_a_wrong_layout_or_swapped_lungs_fail_loudly() -> None:
    left, right = _lungs()
    swapped = next(chexmask.read_rows(f"{HEADER}\n{_row(right, left)}\n"))
    transposed = next(chexmask.read_rows(f"{HEADER}\n{_row(left.T, right.T)}\n"))

    with pytest.raises(chexmask.MaskLayoutError, match="right side"):
        chexmask.verified_lung_mask(swapped)
    with pytest.raises(chexmask.MaskLayoutError):
        chexmask.verified_lung_mask(transposed)
    with pytest.raises(ValueError, match="lacks columns"):
        list(chexmask.read_rows("ImageID,Height\nx,1\n"))
    with pytest.raises(ValueError):
        chexmask.decode_rle("1 5 9", 10, 10)
    with pytest.raises(ValueError):
        chexmask.decode_rle("95 10", 10, 10)


def _listing(files: dict[str, bytes]) -> bytes:
    row = "<td class='link'><a href='{n}'>{n}</a></td><td class='size'>{s}</td>"
    return "".join(row.format(n=n, s=len(b)) for n, b in files.items()).encode()


def test_nlm_download_checks_sizes_resumes_and_refuses_other_hosts(tmp_path: Path) -> None:
    files = {"MCUCXR_0001_0.png": b"normal", "MCUCXR_0104_1.png": b"tuberculosis"}
    calls: list[str] = []

    def fetch(url: str) -> bytes:
        calls.append(url)
        if url.endswith("index.html"):
            return _listing(files)
        return files[url.rsplit("/", 1)[1]]

    written = download_nlm("montgomery", tmp_path, fetch)
    assert len(written) == 6  # two files in each of three folders
    assert all(url.startswith(NLM_ROOT) for url in calls)
    before = len(calls)
    download_nlm("montgomery", tmp_path, fetch)
    assert len(calls) - before == 3  # only the three listings: every file was already complete

    with pytest.raises(ValueError, match="listing says"):
        download_nlm(
            "shenzhen", tmp_path / "s", lambda u: _listing(files) if "index" in u else b"x"
        )
    with pytest.raises(ValueError, match="unknown"):
        download_nlm("jsrt", tmp_path)
    with pytest.raises(ValueError, match="outside"):
        download._fetch("https://example.org/x")


def test_a_record_holds_the_mask_check_crop_box_and_zone_labels() -> None:
    # Source image 1024 x 1024, so the 512 letterbox halves every coordinate (no padding).
    mask = np.zeros((512, 512), dtype=np.bool_)
    mask[51:358, 51:205] = True  # patient's right lung (image left)
    mask[102:410, 307:461] = True  # patient's left lung (image right)
    # RU is rows 51-152 x cols 51-204 at 512 (15,708 px). This box is 50 x 50 there: 15.9%.
    box = TbBox(x=110, y=110, width=100, height=100)  # source pixels

    # The same box as inactive TB: it sets the inactive channel only (Amendment 3 item 6).
    record = cli.record_for("tb/x.png", mask, (1024, 1024), Category.TB_ACTIVE, [box], [box])

    assert record["mask_ok"] is True and record["category"] == "tb_active"
    # Crop at 512: rows 25-436, cols 25-487 (5% margin = 26 px); doubled for the source.
    assert record["crop"] == [50, 50, 872, 974]
    assert record["zones"] == {"RU": 1, "RM": 0, "RL": 0, "LU": 0, "LM": 0, "LL": 0}
    assert record["inactive_zones"] == record["zones"]
    inactive_only = cli.record_for("tb/z.png", mask, (1024, 1024), Category.TB_INACTIVE, [], [box])
    zones = inactive_only["zones"]
    assert isinstance(zones, dict) and set(zones.values()) == {0}
    failed = cli.record_for(
        "tb/y.png", np.zeros((512, 512), dtype=np.bool_), (512, 512), Category.HEALTHY, [], []
    )
    assert failed == {
        "path": "tb/y.png",
        "category": "healthy",
        "mask_ok": False,
        "mask_reason": "two_lungs_not_found",
    }


def _tbx11k_tree(root: Path) -> None:
    rng = np.random.default_rng(1)
    names: dict[str, list[str]] = {"train": [], "val": []}
    for split, count in (("train", 20), ("val", 10)):
        for i in range(count):
            folder = ("tb", "health", "sick")[i % 3]
            name = f"{folder}/{split}{i:03d}.png"
            (root / "imgs" / folder).mkdir(parents=True, exist_ok=True)
            pattern = rng.random((32, 32)) * 255
            Image.fromarray(pattern.astype(np.uint8)).resize((128, 128)).save(root / "imgs" / name)
            names[split].append(name)
        (root / "lists").mkdir(exist_ok=True)
        (root / "lists" / f"TBX11K_{split}.txt").write_text("\n".join(names[split]) + "\n")
        tb = [n for n in names[split] if n.startswith("tb/")]
        coco = {
            "categories": [{"id": 1, "name": "ActiveTuberculosis"}],
            "images": [{"id": i, "file_name": n.split("/")[1]} for i, n in enumerate(tb)],
            "annotations": [
                {"image_id": i, "category_id": 1, "bbox": [10, 10, 20, 20]} for i in range(len(tb))
            ],
        }
        (root / "annotations" / "json").mkdir(parents=True, exist_ok=True)
        (root / "annotations" / "json" / f"TBX11K_{split}.json").write_text(json.dumps(coco))


def test_tbx11k_splits_and_chexmask_pairs_steps_write_their_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sources, "TBX11K_EXPECTED", {})  # the real release has 6,600 / 1,800
    _tbx11k_tree(tmp_path / "tbx")
    # A Shenzhen image that is TBX11K's sick/train002.png: that TBX11K image is removed.
    nlm = tmp_path / "nlm" / "Shenzhen-Hospital-CXR-Set" / "CXR_png"
    nlm.mkdir(parents=True)
    copy = Image.open(tmp_path / "tbx" / "imgs" / "sick" / "train002.png")
    copy.save(nlm / "CHNCXR_0001_0.png")
    split_args = ["tbx11k-splits", "--root", str(tmp_path / "tbx"), "--out", str(tmp_path / "s")]
    assert cli.main([*split_args, "--external", str(tmp_path / "nlm")]) == 0

    summary = json.loads((tmp_path / "s" / "splits.json").read_text())
    assert summary["protocol"] == "paper1-protocol-v1.4"
    assert sum(summary["counts"].values()) == 29
    removed = json.loads((tmp_path / "s" / "removed.json").read_text())
    assert removed["matching_shenzhen_or_montgomery"] == ["sick/train002.png"]
    boxes = json.loads((tmp_path / "s" / "boxes.json").read_text())
    assert boxes["tb/train000.png"] == {
        "category": "tb_active",
        "active": [[10.0, 10.0, 20.0, 20.0]],
        "inactive": [],
        "other": [],
    }
    assert len((tmp_path / "s" / "hashes.tsv").read_text().splitlines()) == 30  # header + 29
    with pytest.raises(SystemExit, match="no Shenzhen"):
        cli.main([*split_args, "--external", str(tmp_path / "tbx")])

    # External split files: the NLM label comes from the file name; the Pakistani set is checked
    # for duplicates of every reference set.
    assert (
        cli.main(
            [
                "external-split",
                "--dataset",
                "shenzhen",
                "--root",
                str(tmp_path / "nlm"),
                "--out",
                str(tmp_path / "ext"),
            ]
        )
        == 0
    )
    shenzhen = (tmp_path / "ext" / "shenzhen.tsv").read_text().splitlines()
    assert shenzhen[1].split("\t")[:2] == ["shenzhen", "0"] and len(shenzhen) == 2
    montgomery = ["external-split", "--dataset", "montgomery", "--root", str(tmp_path / "nlm")]
    with pytest.raises(SystemExit, match="no montgomery"):
        cli.main([*montgomery, "--out", str(tmp_path / "ext")])
    pak = tmp_path / "pak"
    (pak / "Normal").mkdir(parents=True)
    (pak / "TB").mkdir()
    noise = np.random.default_rng(9).random((32, 32)) * 255
    Image.fromarray(noise.astype(np.uint8)).resize((128, 128)).save(pak / "Normal" / "0.png")
    for i, name in enumerate(("val000.png", "val003.png")):  # TBX11K TB images
        Image.open(tmp_path / "tbx" / "imgs" / "tb" / name).save(pak / "TB" / f"{i}.png")
    monkeypatch.setattr(sources, "PAKISTAN_EXPECTED", {1: 2, 0: 1})
    pak_args = ["external-split", "--dataset", "pakistan", "--root", str(pak), "--out"]
    with pytest.raises(SystemExit, match="reference-hashes"):
        cli.main([*pak_args, str(tmp_path / "ext")])
    references = [str(tmp_path / "s" / "hashes.tsv"), str(tmp_path / "ext" / "shenzhen_hashes.tsv")]
    assert cli.main([*pak_args, str(tmp_path / "ext"), "--reference-hashes", *references]) == 0
    report = json.loads((tmp_path / "ext" / "pakistan.json").read_text())
    assert report["removed_as_duplicates_of"]["hashes.tsv"] == ["TB/0.png", "TB/1.png"]
    assert report["counts"] == {"0": 1, "1": 0}

    images = tmp_path / "nih"
    images.mkdir()
    left, right = _lungs()
    rows = []
    for i in range(4):
        image_id = f"{i:08d}_000.png"
        Image.fromarray(np.zeros((100, 100), dtype=np.uint8)).save(images / image_id)
        rows.append(_row(left, right, image_id))
    (tmp_path / "chexmask.csv").write_text("\n".join([HEADER, *rows]) + "\n")
    args = ["chexmask-pairs", "--csv", str(tmp_path / "chexmask.csv"), "--images", str(images)]
    assert cli.main([*args, "--out", str(tmp_path / "m"), "--train", "2", "--val", "1"]) == 0
    pairs = (tmp_path / "m" / "pairs.tsv").read_text().splitlines()
    assert [line.split("\t")[0] for line in pairs[1:]] == ["train", "train", "validation"]
    with pytest.raises(SystemExit, match="usable rows"):
        cli.main([*args, "--out", str(tmp_path / "m2"), "--train", "9", "--val", "1"])
