"""The Engine X pipeline as one command: ``python -m xray.train.cli <step> ...``.

Steps run in this order (ml/notebooks/README.md); each writes files the next one reads, and
every result records the protocol tag, its inputs' digests and the software versions.

1. ``download-nlm``   Shenzhen or Montgomery from NLM, with a SHA-256 manifest.
2. ``tbx11k-splits``  hash and split TBX11K (protocol v1 Section 3); TBX11K images matching a
   Shenzhen or Montgomery image are removed first (Amendment 3 item 3); TB boxes by kind saved
   alongside. ``external-split`` writes the split file of one external set; Pakistani images
   duplicating a TBX11K, Shenzhen or Montgomery image are removed and counted (DEC-22).
3. ``chexmask-pairs`` decode and check CheXmask lung masks for NIH images (Amendment 2).
4. ``seg-train``      train the lung U-Net; ``seg-eval`` measures held-out Montgomery Dice;
   ``seg-predict`` writes mask checks, crop boxes and zone labels.
5. ``cls-train``      train one backbone x input x seed; ``cls-predict`` saves its scores.

PyTorch is imported only inside the training steps (ADR-004).
"""

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from PIL import Image

from xray.data import chexmask, manifest, phash, sources, splits
from xray.data.download import download_nlm
from xray.data.images import IMAGE_SIZE, Letterbox, load_grayscale
from xray.data.labels import Category, binary_label, external_category
from xray.train import protocol1b
from xray.train.protocol import BACKBONES, INPUT_MODES, PROTOCOL_TAG, seeds_for
from xray.train.records import Record
from xray.zones.geometry import Box, check_mask, lung_crop_box, zone_masks
from xray.zones.weak_labels import TbBox, zone_labels

SEG_TRAIN_SIZE = 5000  # Amendment 2
SEG_VAL_SIZE = 500
MAX_LAYOUT_FAILURE_SHARE = 0.05
EXTERNAL_SETS = ("shenzhen", "montgomery", "pakistan")
NLM_PREFIX = {"shenzhen": "CHNCXR_", "montgomery": "MCUCXR_"}
HASH_HEADER = "path\tphash"


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# --- step 1 --------------------------------------------------------------------------------


def cmd_download_nlm(args: argparse.Namespace) -> int:
    out = Path(args.out)
    files = download_nlm(str(args.dataset), out)
    entries = manifest.build_manifest(out, suffixes=[".png"])
    (out / "manifest.tsv").write_text(manifest.render(entries), encoding="utf-8")
    print(f"{args.dataset}: {len(files)} files, manifest digest {manifest.digest(entries)}")
    return 0


# --- step 2 --------------------------------------------------------------------------------


def _tbx11k_items(root: Path, split: str) -> tuple[list[splits.Item], dict[str, dict[str, object]]]:
    listed = sources.tbx11k_images(
        (root / "lists" / f"TBX11K_{split}.txt").read_text(encoding="utf-8"),
        (root / "annotations" / "json" / f"TBX11K_{split}.json").read_text(encoding="utf-8"),
        split,
    )
    items: list[splits.Item] = []
    boxes: dict[str, dict[str, object]] = {}
    for image in listed:
        path = root / "imgs" / image.path
        items.append(
            splits.Item(
                image.path,
                manifest.sha256_file(path),
                binary_label(image.image_class),
                phash.phash_file(path),
            )
        )
        boxes[image.path] = {
            "category": image.category.value,
            "active": [[b.x, b.y, b.width, b.height] for b in image.boxes.active],
            "inactive": [[b.x, b.y, b.width, b.height] for b in image.boxes.inactive],
            "other": [[b.x, b.y, b.width, b.height] for b in image.boxes.other],
        }
    return items, boxes


def _render_hashes(items: Sequence[splits.Item]) -> str:
    rows = sorted(f"{item.path}\t{item.phash:016x}" for item in items)
    return "\n".join([HASH_HEADER, *rows]) + "\n"


def _read_hashes(path: Path) -> list[int]:
    return [int(line.split("\t")[1], 16) for line in path.read_text("utf-8").splitlines()[1:]]


def _nlm_images(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("CXR_png/*.png") if p.is_file())


def cmd_tbx11k_splits(args: argparse.Namespace) -> int:
    root, out = Path(args.root), Path(args.out)
    train, train_boxes = _tbx11k_items(root, "train")
    val, val_boxes = _tbx11k_items(root, "val")
    external = [phash.phash_file(p) for folder in args.external for p in _nlm_images(Path(folder))]
    if not external:
        raise SystemExit("no Shenzhen or Montgomery images found under --external")
    train, train_matches = splits.remove_external_duplicates(train, external)
    val, val_matches = splits.remove_external_duplicates(val, external)
    result = splits.tbx11k_splits(train, val)
    out.mkdir(parents=True, exist_ok=True)
    (out / "splits.tsv").write_text(splits.render_split_file(result.assignments), encoding="utf-8")
    (out / "hashes.tsv").write_text(_render_hashes([*train, *val]), encoding="utf-8")
    removed = {
        "removed": [i.path for i in result.removed],
        "conflicts": result.conflicting_groups,
        "matching_shenzhen_or_montgomery": sorted(i.path for i in train_matches + val_matches),
    }
    _write_json(out / "removed.json", removed)
    _write_json(out / "boxes.json", {**train_boxes, **val_boxes})
    digest = splits.split_digest(result.assignments)
    counts = {k: len(v) for k, v in result.assignments.items()}
    _write_json(out / "splits.json", {"protocol": PROTOCOL_TAG, "digest": digest, "counts": counts})
    matched = len(train_matches) + len(val_matches)
    print(f"splits {counts}; removed {len(result.removed)}; NLM matches {matched}; {digest}")
    return 0


def cmd_external_split(args: argparse.Namespace) -> int:
    """One external set as a split file named after the set (evaluated once, Section 6)."""
    root, out, name = Path(args.root), Path(args.out), str(args.dataset)
    if name == "pakistan":
        listed = [(root / path, label) for path, label in sources.pakistan_images(root)]
    else:
        prefix = NLM_PREFIX[name]  # both NLM sets may sit under one download folder
        listed = [
            (p, sources.nlm_label(p.name)) for p in _nlm_images(root) if p.name.startswith(prefix)
        ]
        if not listed:
            raise SystemExit(f"no {name} images under {root}")
    items = [
        splits.Item(
            path.relative_to(root).as_posix(),
            manifest.sha256_file(path),
            label,
            phash.phash_file(path),
        )
        for path, label in listed
    ]
    removed: dict[str, list[str]] = {}
    within: list[list[str]] = []
    if name == "pakistan":
        if not args.reference_hashes:
            raise SystemExit("the Pakistani set needs --reference-hashes (DEC-22 duplicate check)")
        for reference in args.reference_hashes:
            items, hits = splits.remove_external_duplicates(items, _read_hashes(Path(reference)))
            removed[Path(reference).name] = [i.path for i in hits]
        groups = phash.duplicate_groups([i.phash for i in items])
        within = sorted(sorted(items[i].path for i in group) for group in groups)
    out.mkdir(parents=True, exist_ok=True)
    assignments = {name: items}
    (out / f"{name}.tsv").write_text(splits.render_split_file(assignments), encoding="utf-8")
    (out / f"{name}_hashes.tsv").write_text(_render_hashes(items), encoding="utf-8")
    counts = {str(label): sum(1 for i in items if i.label == label) for label in (0, 1)}
    _write_json(
        out / f"{name}.json",
        {
            "protocol": PROTOCOL_TAG,
            "set": name,
            "digest": splits.split_digest(assignments),
            "counts": counts,
            "removed_as_duplicates_of": removed,
            "duplicate_groups_within_set": within,
        },
    )
    dropped = sum(len(v) for v in removed.values())
    print(f"{name}: {counts}; {dropped} removed as duplicates; {len(within)} groups within")
    return 0


# --- step 3 --------------------------------------------------------------------------------


def cmd_chexmask_pairs(args: argparse.Namespace) -> int:
    images, out = Path(args.images), Path(args.out)
    rows = [
        row
        for row in chexmask.read_rows(Path(args.csv).read_text(encoding="utf-8"))
        if row.dice_rca_mean >= chexmask.MIN_DICE_RCA_MEAN and (images / row.image_id).is_file()
    ]
    rows.sort(key=lambda r: r.image_id)
    wanted = int(args.train) + int(args.val)
    if len(rows) < wanted:
        raise SystemExit(f"only {len(rows)} usable rows, {wanted} needed")
    order = np.random.default_rng(splits.SPLIT_SEED).permutation(len(rows))[:wanted]
    (out / "masks").mkdir(parents=True, exist_ok=True)
    lines, failures = ["split\timage\tmask"], 0
    for rank, index in enumerate(order.tolist()):
        row = rows[index]
        try:
            mask = chexmask.verified_lung_mask(row)
        except chexmask.MaskLayoutError as error:
            failures += 1
            print(f"skipped: {error}", file=sys.stderr)
            continue
        mask_path = out / "masks" / f"{Path(row.image_id).stem}.png"
        Image.fromarray(mask.astype(np.uint8) * 255).save(mask_path)
        split = "train" if rank < int(args.train) else "validation"
        lines.append(f"{split}\t{images / row.image_id}\t{mask_path}")
    if failures > MAX_LAYOUT_FAILURE_SHARE * wanted:
        raise SystemExit(f"{failures} of {wanted} masks failed the layout check: stopping")
    (out / "pairs.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(lines) - 1} mask pairs written; {failures} failed the layout check")
    return 0


# --- step 4 --------------------------------------------------------------------------------


def _pairs(path: Path, split: str) -> list[tuple[Path, Path]]:
    rows = [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()[1:]]
    return [(Path(image), Path(mask)) for name, image, mask in rows if name == split]


def cmd_seg_train(args: argparse.Namespace) -> int:
    import torch

    from xray.seg.unet import LungUNet
    from xray.train import loops
    from xray.train.datasets import SegmentationDataset

    pairs, out = Path(args.pairs), Path(args.out)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    result = loops.train_segmentation(
        LungUNet(pretrained=not args.no_pretrained),
        SegmentationDataset(_pairs(pairs, "train"), size=int(args.size)),
        SegmentationDataset(_pairs(pairs, "validation"), size=int(args.size)),
        device,
        seed=int(args.seed),
        max_epochs=int(args.epochs),
        workers=int(args.workers),
        log=lambda entry: print(json.dumps(entry)),
    )
    out.mkdir(parents=True, exist_ok=True)
    # Our own state dict; every load uses weights_only=True, which runs no pickled code.
    # nosemgrep: pickles-in-pytorch
    torch.save(result.best_state, out / "unet.pt")
    _write_json(
        out / "run.json",
        {
            "protocol": PROTOCOL_TAG,
            "step": "seg-train",
            "seed": int(args.seed),
            "best_epoch": result.best_epoch,
            "validation_dice": result.best_score,
            "history": result.history,
            "environment": loops.environment(),
        },
    )
    return 0


def record_for(
    image_path: str,
    mask: np.ndarray,
    source_shape: tuple[int, int],
    category: Category,
    active: list[TbBox],
    inactive: list[TbBox],
) -> dict[str, object]:
    """Mask check, crop box (source pixels), category and weak zone labels for one image.

    ``zones`` come from active-TB boxes (the zone head's target); ``inactive_zones`` from
    inactive-TB boxes, reported as a separate channel (Amendment 3 item 6).
    """
    letterbox = Letterbox.for_shape(source_shape, IMAGE_SIZE)
    check = check_mask(mask)
    record: dict[str, object] = {
        "path": image_path,
        "category": category.value,
        "mask_ok": check.ok,
        "mask_reason": check.reason,
    }
    if check.ok:
        crop = letterbox.to_source_box(lung_crop_box(mask))
        masks = zone_masks(mask)
        record |= {
            "crop": [crop.top, crop.left, crop.bottom, crop.right],
            "zones": zone_labels(masks, letterbox.apply_boxes(active)),
            "inactive_zones": zone_labels(masks, letterbox.apply_boxes(inactive)),
        }
    return record


def cmd_seg_predict(args: argparse.Namespace) -> int:
    import torch

    from xray.seg.unet import LungUNet
    from xray.train import loops
    from xray.train.datasets import SegmentationDataset

    root, out = Path(args.root), Path(args.out)
    boxes_by_path = json.loads(Path(args.boxes).read_text(encoding="utf-8")) if args.boxes else {}
    rows = [line.split("\t") for line in Path(args.split_file).read_text().splitlines()[1:]]
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = LungUNet(pretrained=False)
    model.load_state_dict(torch.load(Path(args.model), map_location=device, weights_only=True))
    model.to(device)
    blank = out / "_blank.png"
    out.mkdir(parents=True, exist_ok=True)
    records = []
    for _, label, _, path in rows:
        image_path = root / path
        pixels = load_grayscale(image_path)
        if not blank.exists() or Image.open(blank).size != pixels.shape[::-1]:
            Image.fromarray(np.zeros(pixels.shape, dtype=np.uint8)).save(blank)
        dataset = SegmentationDataset([(image_path, blank)], size=IMAGE_SIZE)
        _, masks, _ = loops.predict_masks(model, dataset, device, workers=0)
        found = boxes_by_path.get(path)
        if args.boxes and found is None:
            raise SystemExit(f"{path}: not in --boxes")
        category = Category(found["category"]) if found else external_category(int(label))
        active = [TbBox(*b) for b in found["active"]] if found else []
        inactive = [TbBox(*b) for b in found["inactive"]] if found else []
        shape = (pixels.shape[0], pixels.shape[1])
        records.append(record_for(path, masks[0], shape, category, active, inactive))
    _write_json(out / "records.json", {"protocol": PROTOCOL_TAG, "records": records})
    failed = sum(1 for r in records if not r["mask_ok"])
    print(f"{len(records)} images; {failed} failed the mask check (quality gate)")
    return 0


def cmd_seg_eval(args: argparse.Namespace) -> int:
    """Held-out Dice on Montgomery's manual masks (left and right lung masks joined)."""
    import torch

    from xray.seg.unet import LungUNet
    from xray.train import loops
    from xray.train.datasets import SegmentationDataset
    from xray.train.protocol import SEGMENTATION_DICE_TARGET

    images, left, right, out = Path(args.images), Path(args.left), Path(args.right), Path(args.out)
    joined = out / "joined_masks"
    joined.mkdir(parents=True, exist_ok=True)
    pairs = []
    for image in sorted(images.glob("*.png")):
        mask = (load_grayscale(left / image.name) > 0.5) | (
            load_grayscale(right / image.name) > 0.5
        )
        Image.fromarray(mask.astype(np.uint8) * 255).save(joined / image.name)
        pairs.append((image, joined / image.name))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = LungUNet(pretrained=False)
    model.load_state_dict(torch.load(Path(args.model), map_location=device, weights_only=True))
    model.to(device)
    _, _, dice = loops.predict_masks(model, SegmentationDataset(pairs), device, workers=0)
    summary = {
        "protocol": PROTOCOL_TAG,
        "step": "seg-eval",
        "images": len(pairs),
        "mean_dice": float(dice.mean()),
        "target": SEGMENTATION_DICE_TARGET,
        "target_met": bool(dice.mean() >= SEGMENTATION_DICE_TARGET),
    }
    _write_json(out / "seg_eval.json", summary)
    print(json.dumps(summary))
    return 0


# --- step 5 --------------------------------------------------------------------------------


def _records(split_file: Path, records_file: Path, root: Path, split: str) -> list[Record]:
    by_path = {r["path"]: r for r in json.loads(records_file.read_text("utf-8"))["records"]}
    chosen = []
    for line in split_file.read_text(encoding="utf-8").splitlines()[1:]:
        name, label, _, path = line.split("\t")
        record = by_path.get(path)
        if name != split or record is None or not record["mask_ok"]:
            continue  # images failing the mask check are rejected by the quality gate
        z = record["zones"]
        zones = (int(z["RU"]), int(z["RM"]), int(z["RL"]), int(z["LU"]), int(z["LM"]), int(z["LL"]))
        if not record.get("zones_known", True):
            zones = (-1, -1, -1, -1, -1, -1)  # a source without TB boxes: zone loss skips it
        category = Category(record["category"])
        box = Box(*record["crop"])
        source = str(record.get("source", ""))
        chosen.append(Record(path, root / path, int(label), zones, category, box, source))
    return chosen


def build_parser() -> argparse.ArgumentParser:
    """The command's arguments (also used by the notebook test to check every call)."""
    parser = argparse.ArgumentParser(prog="xray.train.cli", description=__doc__)
    steps = parser.add_subparsers(dest="step", required=True)

    p = steps.add_parser("download-nlm")
    p.add_argument("--dataset", choices=("shenzhen", "montgomery"), required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_download_nlm)

    p = steps.add_parser("tbx11k-splits")
    p.add_argument("--root", required=True, help="TBX11K folder with imgs/, lists/, annotations/")
    p.add_argument(
        "--external", nargs="+", required=True, help="downloaded Shenzhen and Montgomery folders"
    )
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_tbx11k_splits)

    p = steps.add_parser("external-split")
    p.add_argument("--dataset", choices=EXTERNAL_SETS, required=True)
    p.add_argument("--root", required=True)
    p.add_argument(
        "--reference-hashes",
        nargs="*",
        help="Pakistani set: hashes.tsv from tbx11k-splits and the NLM sets' *_hashes.tsv",
    )
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_external_split)

    p = steps.add_parser("chexmask-pairs")
    p.add_argument("--csv", required=True, help="CheXmask CSV for ChestX-ray14")
    p.add_argument("--images", required=True, help="folder holding the NIH images by image ID")
    p.add_argument("--out", required=True)
    p.add_argument("--train", type=int, default=SEG_TRAIN_SIZE)
    p.add_argument("--val", type=int, default=SEG_VAL_SIZE)
    p.set_defaults(run=cmd_chexmask_pairs)

    p = steps.add_parser("seg-train")
    p.add_argument("--pairs", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--seed", type=int, default=splits.SPLIT_SEED)
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument("--size", type=int, default=IMAGE_SIZE)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--no-pretrained", action="store_true", help="tests only")
    p.set_defaults(run=cmd_seg_train)

    p = steps.add_parser("seg-predict")
    p.add_argument("--model", required=True)
    p.add_argument("--split-file", required=True)
    p.add_argument("--root", required=True)
    p.add_argument("--boxes", help="boxes.json from tbx11k-splits")
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_seg_predict)

    p = steps.add_parser("seg-eval")
    p.add_argument("--model", required=True)
    p.add_argument("--images", required=True, help="Montgomery CXR_png folder")
    p.add_argument("--left", required=True, help="Montgomery ManualMask/leftMask folder")
    p.add_argument("--right", required=True, help="Montgomery ManualMask/rightMask folder")
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_seg_eval)

    p = steps.add_parser("cls-train")
    p.add_argument("--split-file", required=True)
    p.add_argument("--records", required=True)
    p.add_argument("--root", required=True)
    p.add_argument("--backbone", choices=BACKBONES, required=True)
    p.add_argument("--mode", choices=INPUT_MODES, required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument("--size", type=int, default=IMAGE_SIZE)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--no-pretrained", action="store_true", help="tests only")
    p.add_argument("--arm", choices=tuple(protocol1b.ARMS), help="Paper 1b arm (protocol 1b v1)")
    p.set_defaults(run=cmd_cls_train)

    p = steps.add_parser("photo-kit", help="LungGuard-Photo capture kit for RQ2 (Section 7)")
    p.add_argument("--split-file", required=True, help="TBX11K splits.tsv (internal_test rows)")
    p.add_argument("--shenzhen", required=True, help="shenzhen.tsv from external-split")
    p.add_argument("--montgomery", required=True, help="montgomery.tsv from external-split")
    p.add_argument("--tbx11k-root", help="TBX11K imgs folder: copy the sources for display")
    p.add_argument("--nlm-root", help="NLM download folder: copy the sources for display")
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_photo_kit)

    p = steps.add_parser("zone-reading-kit", help="radiologist zone reading kit for RQ3")
    p.add_argument("--split-file", required=True, help="TBX11K splits.tsv (internal_test rows)")
    p.add_argument("--records", required=True, help="records.json from seg-predict")
    p.add_argument("--root", help="TBX11K imgs folder: copy the images for display")
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_zone_reading_kit)

    p = steps.add_parser("partition-source", help="Paper 1b: an external set as a training source")
    p.add_argument("--split-file", required=True, help="external split file (one set)")
    p.add_argument("--out", required=True, help="the partitioned split file (.tsv)")
    p.set_defaults(run=cmd_partition_source)

    p = steps.add_parser("combine-sources", help="Paper 1b: one fold's training sources")
    p.add_argument(
        "--config",
        required=True,
        help="JSON: sources with name, prefix, split_file, records and optional zone_labels",
    )
    p.add_argument("--out", required=True, help="folder for splits.tsv and records.json")
    p.set_defaults(run=cmd_combine_sources)

    p = steps.add_parser("quality-measures", help="blur and glare per image of one split")
    p.add_argument("--split-file", required=True)
    p.add_argument("--records", required=True, help="records.json from seg-predict (mask status)")
    p.add_argument("--root", required=True)
    p.add_argument("--split", required=True)
    p.add_argument("--out", required=True, help="a .tsv file")
    p.set_defaults(run=cmd_quality_measures)

    p = steps.add_parser("cls-predict")
    p.add_argument("--model", required=True)
    p.add_argument("--split-file", required=True)
    p.add_argument("--records", required=True)
    p.add_argument("--root", required=True)
    p.add_argument("--split", required=True)
    p.add_argument("--backbone", choices=BACKBONES, required=True)
    p.add_argument("--mode", choices=INPUT_MODES, required=True)
    p.add_argument("--size", type=int, default=IMAGE_SIZE)
    p.add_argument(
        "--border", type=float, default=0.0, help="share of each side blanked (DEC-22 check)"
    )
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_cls_predict)

    p = steps.add_parser("onnx-export", help="ONNX file + manifest, after a parity check (ML-4)")
    p.add_argument("--model", required=True, help="model.pt with its run.json beside it")
    p.add_argument("--split-file", required=True)
    p.add_argument("--records", required=True)
    p.add_argument("--root", required=True)
    p.add_argument("--split", default="selection", help="real images for the parity check")
    p.add_argument("--parity-images", type=int, default=32)
    p.add_argument("--backbone", choices=BACKBONES, required=True)
    p.add_argument("--mode", choices=INPUT_MODES, required=True)
    p.add_argument("--size", type=int, default=IMAGE_SIZE)
    p.add_argument("--out", required=True, help="the .onnx file; the manifest is written beside it")
    p.set_defaults(run=cmd_onnx_export)

    p = steps.add_parser("seg-onnx-export", help="the lung model as ONNX, after a parity check")
    p.add_argument("--model", required=True, help="unet.pt from seg-train")
    p.add_argument("--split-file", required=True)
    p.add_argument("--root", required=True)
    p.add_argument("--split", default="selection", help="real images for the parity check")
    p.add_argument("--parity-images", type=int, default=16)
    p.add_argument("--size", type=int, default=IMAGE_SIZE)
    p.add_argument("--out", required=True, help="the .onnx file; the manifest is written beside it")
    p.set_defaults(run=cmd_seg_onnx_export)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    # Every step loads PyTorch lazily, after this: the CUDA allocator then grows segments
    # instead of fragmenting memory. Allocation only; no effect on any computed value.
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    args = build_parser().parse_args(argv)
    return int(args.run(args))


def _arm_fields(arm: protocol1b.Arm | None) -> dict[str, object]:
    """run.json fields that say how a Paper 1b model was trained, and so how to feed it."""
    if arm is None:
        return {"protocol": PROTOCOL_TAG}
    return {
        "protocol": protocol1b.PROTOCOL_TAG,
        "arm": arm.name,
        "sampling": "balanced" if arm.balanced else "uniform",
        "harmonise": arm.harmonise,
        "scanner_augment": arm.scanner_augment,
        "init": arm.init,
    }


def cmd_cls_train(args: argparse.Namespace) -> int:
    import torch

    from xray.tb.models import TbClassifier
    from xray.train import loops
    from xray.train.datasets import ClassificationDataset

    arm = None if args.arm is None else protocol1b.ARMS[args.arm]
    if arm is not None:
        if (args.backbone, args.mode) != (protocol1b.BACKBONE, protocol1b.MODE):
            raise SystemExit("Paper 1b arms train DenseNet-121 on the lung crop only")
        if int(args.seed) not in protocol1b.SEEDS:
            raise SystemExit(f"seed {args.seed} is not a Paper 1b seed")
    elif int(args.seed) not in seeds_for(str(args.backbone)):
        raise SystemExit(f"seed {args.seed} is not a protocol seed for {args.backbone}")
    split_file, records, root = Path(args.split_file), Path(args.records), Path(args.root)
    train = _records(split_file, records, root, "train")
    selection = _records(split_file, records, root, "selection")
    weights = None
    if arm is not None and arm.balanced:
        weights = protocol1b.balanced_weights([r.source for r in train], [r.label for r in train])
    harmonise = arm is not None and arm.harmonise
    init: protocol1b.Init = "imagenet" if arm is None else arm.init
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = TbClassifier(args.backbone, pretrained=not args.no_pretrained, init=init)
    result = loops.train_classifier(
        model,
        ClassificationDataset(
            train,
            args.mode,
            augment=True,
            size=int(args.size),
            harmonise=harmonise,
            scanner_augment=arm is not None and arm.scanner_augment,
            init=init,
        ),
        ClassificationDataset(
            selection, args.mode, augment=False, size=int(args.size), harmonise=harmonise, init=init
        ),
        device,
        seed=int(args.seed),
        max_epochs=int(args.epochs),
        workers=int(args.workers),
        log=lambda entry: print(json.dumps(entry)),
        sample_weights=weights,
    )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    # Our own state dict; every load uses weights_only=True, which runs no pickled code.
    # nosemgrep: pickles-in-pytorch
    torch.save(result.best_state, out / "model.pt")
    _write_json(
        out / "run.json",
        {
            **_arm_fields(arm),
            "step": "cls-train",
            "backbone": args.backbone,
            "mode": args.mode,
            "seed": int(args.seed),
            "split_file_sha256": manifest.sha256_file(split_file),
            "records_sha256": manifest.sha256_file(records),
            "sources": json.loads(records.read_text(encoding="utf-8")).get("sources", []),
            "best_epoch": result.best_epoch,
            "selection_auroc": result.best_score,
            "history": result.history,
            "environment": loops.environment(),
        },
    )
    return 0


def cmd_photo_kit(args: argparse.Namespace) -> int:
    from xray.data import photo_kit

    files = {
        "internal_test": Path(args.split_file),
        "shenzhen": Path(args.shenzhen),
        "montgomery": Path(args.montgomery),
    }
    by_set = {name: photo_kit.read_split(path, name) for name, path in files.items()}
    selected = photo_kit.sample(by_set)
    digests = {name: manifest.sha256_file(path) for name, path in files.items()}
    roots = None
    if args.tbx11k_root or args.nlm_root:
        if not (args.tbx11k_root and args.nlm_root):
            raise SystemExit("copying the sources needs both --tbx11k-root and --nlm-root")
        nlm = Path(args.nlm_root)
        roots = {"internal_test": Path(args.tbx11k_root), "shenzhen": nlm, "montgomery": nlm}
    found = photo_kit.write_kit(selected, Path(args.out), digests, roots)
    print(json.dumps({"images": found["images"], "counts": found["counts"]}))
    return 0


def cmd_zone_reading_kit(args: argparse.Namespace) -> int:
    from xray.data import zone_reading

    split_file, records_file = Path(args.split_file), Path(args.records)
    by_path = {r["path"]: r for r in json.loads(records_file.read_text("utf-8"))["records"]}
    pool = zone_reading.candidates(split_file.read_text(encoding="utf-8"), by_path)
    chosen = zone_reading.sample(pool)
    digests = {
        "split_file": manifest.sha256_file(split_file),
        "records": manifest.sha256_file(records_file),
    }
    root = Path(args.root) if args.root else None
    found = zone_reading.write_kit(
        chosen, Path(args.out), zone_reading.PROPOSED_COUNTS, digests, root
    )
    print(json.dumps({"images": found["images"], "status": found["status"]}))
    return 0


def cmd_partition_source(args: argparse.Namespace) -> int:
    from xray.data import multisource

    rows = multisource.partition(
        multisource.read_rows(Path(args.split_file).read_text(encoding="utf-8"))
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(multisource.render(rows), encoding="utf-8", newline="\n")
    counts = {name: sum(r.split == name for r in rows) for name in multisource.FIT_PARTITIONS}
    print(json.dumps(counts))
    return 0


def cmd_combine_sources(args: argparse.Namespace) -> int:
    from xray.data import multisource

    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    sources = [
        multisource.Source(
            str(entry["name"]),
            str(entry["prefix"]),
            multisource.read_rows(Path(entry["split_file"]).read_text(encoding="utf-8")),
            json.loads(Path(entry["records"]).read_text(encoding="utf-8"))["records"],
            zone_labels=bool(entry.get("zone_labels", False)),
        )
        for entry in config["sources"]
    ]
    split_text, records_text = multisource.combine(sources)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "splits.tsv").write_text(split_text, encoding="utf-8", newline="\n")
    (out / "records.json").write_text(records_text, encoding="utf-8", newline="\n")
    print(f"{len(split_text.splitlines()) - 1} images from {', '.join(s.name for s in sources)}")
    return 0


def cmd_quality_measures(args: argparse.Namespace) -> int:
    """Every image of the split, mask failures included (they fail the gate on their own)."""
    from xray.quality import measures

    root = Path(args.root)
    by_path = {r["path"]: r for r in json.loads(Path(args.records).read_text("utf-8"))["records"]}
    rows = []
    for line in Path(args.split_file).read_text(encoding="utf-8").splitlines()[1:]:
        name, _, _, path = line.split("\t")
        if name != args.split:
            continue
        record = by_path.get(path)
        if record is None:
            raise SystemExit(f"{path} has no record: run seg-predict first")
        blur, glare = measures.measure(root / path)
        rows.append(
            measures.Measures(
                path, blur, glare, bool(record["mask_ok"]), str(record.get("mask_reason") or "")
            )
        )
    if not rows:
        raise SystemExit(f"no {args.split} images in {args.split_file}")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(measures.render(rows), encoding="utf-8", newline="\n")
    print(f"{len(rows)} {args.split} images measured")
    return 0


def cmd_cls_predict(args: argparse.Namespace) -> int:
    import torch

    from xray.tb.models import TbClassifier
    from xray.train import loops
    from xray.train.datasets import ClassificationDataset

    split_file, records, root = Path(args.split_file), Path(args.records), Path(args.root)
    run = json.loads((Path(args.model).parent / "run.json").read_text(encoding="utf-8"))
    if (run["backbone"], run["mode"]) != (args.backbone, args.mode):
        raise SystemExit("the model's run.json names another backbone or input")
    chosen = _records(split_file, records, root, str(args.split))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    init = run.get("init", "imagenet")  # a Paper 1b model is fed as it was trained
    model = TbClassifier(args.backbone, pretrained=False, init=init)
    model.load_state_dict(torch.load(Path(args.model), map_location=device, weights_only=True))
    model.to(device)
    data = ClassificationDataset(
        chosen,
        args.mode,
        augment=False,
        size=int(args.size),
        border=float(args.border),
        harmonise=bool(run.get("harmonise", False)),
        init=init,
    )
    scores = loops.predict(model, data, device, workers=0)
    order = scores.indices.tolist()
    np.savez_compressed(
        Path(args.out),
        image_ids=np.array([chosen[i].image_id for i in order]),
        categories=np.array([chosen[i].category.value for i in order]),
        seed=np.int64(run["seed"]),
        backbone=np.str_(args.backbone),
        mode=np.str_(args.mode),
        border=np.float64(args.border),
        labels=scores.labels,
        tb_logits=scores.tb_logits,
        zone_logits=scores.zone_logits,
        zone_labels=scores.zone_labels,
        embeddings=scores.embeddings,
    )
    print(f"{len(order)} {args.split} predictions saved")
    return 0


def cmd_onnx_export(args: argparse.Namespace) -> int:
    import torch

    from xray import export_onnx
    from xray.tb.models import TbClassifier
    from xray.train.datasets import ClassificationDataset

    weights = Path(args.model)
    run = json.loads((weights.parent / "run.json").read_text(encoding="utf-8"))
    if (run["backbone"], run["mode"]) != (args.backbone, args.mode):
        raise SystemExit("the model's run.json names another backbone or input")
    if "arm" in run:
        raise SystemExit("Paper 1b models are research-only and are not exported for the app")
    chosen = _records(Path(args.split_file), Path(args.records), Path(args.root), str(args.split))
    chosen = chosen[: int(args.parity_images)]
    if not chosen:
        raise SystemExit("no images for the parity check")
    model = TbClassifier(args.backbone, pretrained=False)
    model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
    data = ClassificationDataset(chosen, args.mode, augment=False, size=int(args.size))
    images = torch.stack([data[i].image for i in range(len(data))])
    out = Path(args.out)
    export_onnx.export(model, images[:1], out)
    found = export_onnx.parity(model, out, images)
    manifest = export_onnx.manifest(out, weights, run, int(args.size), found)
    out.with_suffix(".manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest["parity"]))
    if not found.passed:
        out.unlink()  # never leave a file that disagrees with the trained model
        raise SystemExit(f"ONNX parity failed (tolerance {found.tolerance})")
    return 0


def cmd_seg_onnx_export(args: argparse.Namespace) -> int:
    import torch

    from xray import export_onnx
    from xray.seg.unet import LungUNet
    from xray.train.datasets import normalise, to_model_input

    paths = [
        line.split("\t")[3]
        for line in Path(args.split_file).read_text(encoding="utf-8").splitlines()[1:]
        if line.split("\t")[0] == args.split
    ][: int(args.parity_images)]
    if not paths:
        raise SystemExit("no images for the parity check")
    size = int(args.size)
    images = torch.stack(
        [normalise(to_model_input(load_grayscale(Path(args.root) / p), size)) for p in paths]
    )
    weights = Path(args.model)
    model = LungUNet(pretrained=False)
    model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
    out = Path(args.out)
    export_onnx.export(model, images[:1], out, export_onnx.SEG_OUTPUTS)
    found = export_onnx.seg_parity(model, out, images)
    manifest = export_onnx.seg_manifest(out, weights, size, found)
    out.with_suffix(".manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(manifest["parity"]))
    if not found.passed:
        out.unlink()  # never leave a file that disagrees with the trained model
        raise SystemExit(f"ONNX parity failed (tolerance {found.tolerance})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
