"""The Engine X pipeline as one command: ``python -m xray.train.cli <step> ...``.

Steps run in this order (ml/notebooks/README.md); each writes files the next one reads, and
every result records the protocol tag, its inputs' digests and the software versions.

1. ``download-nlm``   Shenzhen or Montgomery from NLM, with a SHA-256 manifest.
2. ``tbx11k-splits``  hash and split TBX11K (protocol v1 Section 3); TB boxes saved alongside.
3. ``chexmask-pairs`` decode and check CheXmask lung masks for NIH images (Amendment 2).
4. ``seg-train``      train the lung U-Net; ``seg-eval`` measures held-out Montgomery Dice;
   ``seg-predict`` writes mask checks, crop boxes and zone labels.
5. ``cls-train``      train one backbone x input x seed; ``cls-predict`` saves its scores.

PyTorch is imported only inside the training steps (ADR-004).
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from PIL import Image

from xray.data import chexmask, manifest, phash, sources, splits
from xray.data.download import download_nlm
from xray.data.images import IMAGE_SIZE, Letterbox, load_grayscale
from xray.data.labels import binary_label
from xray.train.protocol import BACKBONES, INPUT_MODES, PROTOCOL_TAG
from xray.train.records import Record
from xray.zones.geometry import Box, check_mask, lung_crop_box, zone_masks
from xray.zones.weak_labels import TbBox, zone_labels

SEG_TRAIN_SIZE = 5000  # Amendment 2
SEG_VAL_SIZE = 500
MAX_LAYOUT_FAILURE_SHARE = 0.05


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
            "boxes": [[b.x, b.y, b.width, b.height] for b in image.boxes],
            "active": image.has_active_box,
        }
    return items, boxes


def cmd_tbx11k_splits(args: argparse.Namespace) -> int:
    root, out = Path(args.root), Path(args.out)
    train, train_boxes = _tbx11k_items(root, "train")
    val, val_boxes = _tbx11k_items(root, "val")
    result = splits.tbx11k_splits(train, val)
    out.mkdir(parents=True, exist_ok=True)
    (out / "splits.tsv").write_text(splits.render_split_file(result.assignments), encoding="utf-8")
    removed = {"removed": [i.path for i in result.removed], "conflicts": result.conflicting_groups}
    _write_json(out / "removed.json", removed)
    _write_json(out / "boxes.json", {**train_boxes, **val_boxes})
    digest = splits.split_digest(result.assignments)
    counts = {k: len(v) for k, v in result.assignments.items()}
    _write_json(out / "splits.json", {"protocol": PROTOCOL_TAG, "digest": digest, "counts": counts})
    print(f"splits {counts}; removed {len(result.removed)}; digest {digest}")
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
    image_path: str, mask: np.ndarray, source_shape: tuple[int, int], boxes: list[TbBox]
) -> dict[str, object]:
    """Mask check, crop box (source pixels) and weak zone labels for one image."""
    letterbox = Letterbox.for_shape(source_shape, IMAGE_SIZE)
    check = check_mask(mask)
    record: dict[str, object] = {
        "path": image_path,
        "mask_ok": check.ok,
        "mask_reason": check.reason,
    }
    if check.ok:
        crop = letterbox.to_source_box(lung_crop_box(mask))
        labels = zone_labels(zone_masks(mask), letterbox.apply_boxes(boxes))
        record |= {"crop": [crop.top, crop.left, crop.bottom, crop.right], "zones": labels}
    return record


def cmd_seg_predict(args: argparse.Namespace) -> int:
    import torch

    from xray.seg.unet import LungUNet
    from xray.train import loops
    from xray.train.datasets import SegmentationDataset

    root, out = Path(args.root), Path(args.out)
    boxes_by_path = json.loads(Path(args.boxes).read_text(encoding="utf-8")) if args.boxes else {}
    paths = [line.split("\t")[3] for line in Path(args.split_file).read_text().splitlines()[1:]]
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = LungUNet(pretrained=False)
    model.load_state_dict(torch.load(Path(args.model), map_location=device, weights_only=True))
    model.to(device)
    blank = out / "_blank.png"
    out.mkdir(parents=True, exist_ok=True)
    records = []
    for path in paths:
        image_path = root / path
        pixels = load_grayscale(image_path)
        if not blank.exists() or Image.open(blank).size != pixels.shape[::-1]:
            Image.fromarray(np.zeros(pixels.shape, dtype=np.uint8)).save(blank)
        dataset = SegmentationDataset([(image_path, blank)], size=IMAGE_SIZE)
        _, masks, _ = loops.predict_masks(model, dataset, device, workers=0)
        found = boxes_by_path.get(path, {"boxes": []})
        tb_boxes = [TbBox(*b) for b in found["boxes"]]
        records.append(record_for(path, masks[0], (pixels.shape[0], pixels.shape[1]), tb_boxes))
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
        chosen.append(Record(path, root / path, int(label), zones, Box(*record["crop"])))
    return chosen


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="xray.train.cli", description=__doc__)
    steps = parser.add_subparsers(dest="step", required=True)

    p = steps.add_parser("download-nlm")
    p.add_argument("--dataset", choices=("shenzhen", "montgomery"), required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_download_nlm)

    p = steps.add_parser("tbx11k-splits")
    p.add_argument("--root", required=True, help="TBX11K folder with imgs/, lists/, annotations/")
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_tbx11k_splits)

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
    p.set_defaults(run=cmd_cls_train)

    p = steps.add_parser("cls-predict")
    p.add_argument("--model", required=True)
    p.add_argument("--split-file", required=True)
    p.add_argument("--records", required=True)
    p.add_argument("--root", required=True)
    p.add_argument("--split", required=True)
    p.add_argument("--backbone", choices=BACKBONES, required=True)
    p.add_argument("--mode", choices=INPUT_MODES, required=True)
    p.add_argument("--size", type=int, default=IMAGE_SIZE)
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_cls_predict)

    args = parser.parse_args(argv)
    return int(args.run(args))


def cmd_cls_train(args: argparse.Namespace) -> int:
    import torch

    from xray.tb.models import TbClassifier
    from xray.train import loops
    from xray.train.datasets import ClassificationDataset

    split_file, records, root = Path(args.split_file), Path(args.records), Path(args.root)
    train = _records(split_file, records, root, "train")
    selection = _records(split_file, records, root, "selection")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = TbClassifier(args.backbone, pretrained=not args.no_pretrained)
    result = loops.train_classifier(
        model,
        ClassificationDataset(train, args.mode, augment=True, size=int(args.size)),
        ClassificationDataset(selection, args.mode, augment=False, size=int(args.size)),
        device,
        seed=int(args.seed),
        max_epochs=int(args.epochs),
        workers=int(args.workers),
        log=lambda entry: print(json.dumps(entry)),
    )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    # Our own state dict; every load uses weights_only=True, which runs no pickled code.
    # nosemgrep: pickles-in-pytorch
    torch.save(result.best_state, out / "model.pt")
    _write_json(
        out / "run.json",
        {
            "protocol": PROTOCOL_TAG,
            "step": "cls-train",
            "backbone": args.backbone,
            "mode": args.mode,
            "seed": int(args.seed),
            "split_file_sha256": manifest.sha256_file(split_file),
            "records_sha256": manifest.sha256_file(records),
            "best_epoch": result.best_epoch,
            "selection_auroc": result.best_score,
            "history": result.history,
            "environment": loops.environment(),
        },
    )
    return 0


def cmd_cls_predict(args: argparse.Namespace) -> int:
    import torch

    from xray.tb.models import TbClassifier
    from xray.train import loops
    from xray.train.datasets import ClassificationDataset

    split_file, records, root = Path(args.split_file), Path(args.records), Path(args.root)
    chosen = _records(split_file, records, root, str(args.split))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = TbClassifier(args.backbone, pretrained=False)
    model.load_state_dict(torch.load(Path(args.model), map_location=device, weights_only=True))
    model.to(device)
    data = ClassificationDataset(chosen, args.mode, augment=False, size=int(args.size))
    scores = loops.predict(model, data, device, workers=0)
    ids = np.array([chosen[i].image_id for i in scores.indices.tolist()])
    np.savez_compressed(
        Path(args.out),
        image_ids=ids,
        labels=scores.labels,
        tb_logits=scores.tb_logits,
        zone_logits=scores.zone_logits,
        zone_labels=scores.zone_labels,
        embeddings=scores.embeddings,
    )
    print(f"{len(ids)} {args.split} predictions saved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
