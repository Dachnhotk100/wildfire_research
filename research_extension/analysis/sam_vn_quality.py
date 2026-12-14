"""Quality of box-prompted SAM pseudo-labels on the Vietnam external set (amendment 14/12/2026, prereg
05_PREREG_KD). Analysis only: the SAM masks are never used as labels, for training or to choose anything.

  python research_extension/analysis/sam_vn_quality.py --check-test     # calibration on the 80 test images
  python research_extension/analysis/sam_vn_quality.py --vn-dir D:/wildfire_vn_test   # once, needs APPROVE

Pipeline (same for both modes): SAM ViT-H (segment_anything, sam_vit_h_4b8939.pth), image in RGB at its native
size, one box prompt per human box, multimask_output=False, union of the per-box masks; frames without a box get
an empty mask. --check-test runs it on the 80 test images of Protocol P with the dataset's own boxes and reports
(i) IoU vs the manual masks and (ii) agreement with the SAM masks shipped with [1], to show how close this
pipeline is to the one that produced the training labels. --vn runs it on the 40 locked frames with the
WSDataset YOLO boxes (labels/<stem>.txt) and reports the same metrics as kd_vn_eval.py (primary: mean IoU on
the frames with a non-empty hand mask; secondary: all frames with IoU = 1 on empty masks, and predicted smoke
fraction on the frames left empty by the annotator). Runs once: refuses if the output exists.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "research_extension" / "kd"))
sys.path.insert(0, str(ROOT / "research_extension" / "data_tools"))
sys.path.insert(0, str(HERE))
from sam_label_error_test import load_mask  # noqa: E402

CKPT = ROOT / "tools" / "sam" / "sam_vit_h_4b8939.pth"
APPROVE = ROOT / "reports" / "kd" / "APPROVE_TEST_EVAL"
OUT_VN = ROOT / "reports" / "test_results" / "sam_vn_quality.json"
OUT_TEST = ROOT / "reports" / "analysis" / "sam_pipeline_check_test.json"


def yolo_boxes(path, w, h):
    out = []
    if Path(path).exists():
        for line in Path(path).read_text().split("\n"):
            p = line.split()
            if len(p) == 5:
                xc, yc, bw, bh = (float(v) for v in p[1:])
                out.append(((xc - bw / 2) * w, (yc - bh / 2) * h, (xc + bw / 2) * w, (yc + bh / 2) * h))
    return out


def check_labels(vn_dir, stems):
    """WSDataset boxes must be the ones listed in vn_test_manifest.csv (if that manifest is present)."""
    import csv
    from kd_vn_eval import sha256
    vn = Path(vn_dir)
    missing = [s for s in stems if not (vn / "labels" / f"{s}.txt").exists()]
    if missing:
        sys.exit(f"missing box labels for {len(missing)} frames, e.g. {missing[0]}")
    man = vn / "vn_test_manifest.csv"
    if not man.exists():
        man = vn / "outputs" / "vn_test_manifest.csv"
    if not man.exists():
        return "vn_test_manifest.csv not present; label hashes not checked"
    n = 0
    for r in csv.DictReader(open(man, encoding="utf-8-sig")):
        stem = Path(r["label"]).stem
        if stem in stems and r.get("sha256_label"):
            if sha256(vn / "labels" / f"{stem}.txt") != r["sha256_label"]:
                sys.exit(f"box label {stem}.txt differs from vn_test_manifest.csv")
            n += 1
    return f"{n} label hashes match vn_test_manifest.csv"


def sam_mask(predictor, rgb, boxes):
    h, w = rgb.shape[:2]
    m = np.zeros((h, w), bool)
    if not boxes:
        return m
    predictor.set_image(rgb)
    for x0, y0, x1, y1 in boxes:
        b = np.array([max(0, x0), max(0, y0), min(w - 1, x1), min(h - 1, y1)], dtype=np.float32)
        masks, _, _ = predictor.predict(box=b, multimask_output=False)
        m |= masks[0].astype(bool)
    return m


def load_predictor(device):
    from segment_anything import SamPredictor, sam_model_registry
    if not CKPT.exists():
        sys.exit(f"missing SAM checkpoint {CKPT}")
    sam = sam_model_registry["vit_h"](checkpoint=str(CKPT)).to(device)
    return SamPredictor(sam)


def check_test(predictor, data_dir):
    from kd_vn_eval import frame_metrics
    from sam_vs_bbox_train_stats import boxes_aifm, boxes_bff
    root = Path(data_dir)
    rows = []
    for mp in sorted((root / "manual_masks" / "test").glob("*.png")):
        stem = mp.stem
        aifm = (root / "images" / "test" / f"{stem}.jpeg").exists()
        img = root / "images" / "test" / (f"{stem}.jpeg" if aifm else f"{stem}.jpg")
        rgb = np.asarray(Image.open(img).convert("RGB"))
        gt = load_mask(mp)
        h, w = rgb.shape[:2]
        lab = root / "labels" / "test" / (f"{stem}.xml" if aifm else f"{stem}.txt")
        bxs = (boxes_aifm(lab, w, h) if aifm else boxes_bff(lab, w, h)) if lab.exists() else []
        ours = sam_mask(predictor, rgb, bxs)
        if gt.shape != ours.shape:
            gt = np.asarray(Image.fromarray(gt.astype(np.uint8) * 255).resize((w, h), Image.NEAREST)) > 127
        shipped = load_mask(root / "sam_masks" / "test" / f"{stem}.png")
        if shipped.shape != ours.shape:
            shipped = np.asarray(Image.fromarray(shipped.astype(np.uint8) * 255).resize((w, h), Image.NEAREST)) > 127
        agree = (ours & shipped).sum() / max((ours | shipped).sum(), 1)
        rows.append({"image": stem, "source": "AIFM" if aifm else "BFF", **frame_metrics(ours, gt),
                     "shipped_iou": frame_metrics(shipped, gt)["iou"], "ours_vs_shipped_iou": float(agree)})
    k = ("iou", "precision", "recall", "shipped_iou", "ours_vs_shipped_iou")
    res = {"n": len(rows), "mean": {x: float(np.mean([r[x] for r in rows])) for x in k},
           "by_source": {s: {x: float(np.mean([r[x] for r in rows if r["source"] == s])) for x in k}
                         for s in ("BFF", "AIFM")}, "per_image": rows}
    return res


def run_vn(predictor, vn_dir):
    from kd_vn_eval import frame_metrics, load_locked_masks, sequence_of
    frames = load_locked_masks(vn_dir)        # refuses unless the locked masks are untouched
    label_check = check_labels(vn_dir, [s for s, _, _ in frames])
    rows = []
    for stem, img_path, gt in frames:
        rgb = np.asarray(Image.open(img_path).convert("RGB"))
        h, w = rgb.shape[:2]
        bxs = yolo_boxes(Path(vn_dir) / "labels" / f"{stem}.txt", w, h)
        pred = sam_mask(predictor, rgb, bxs)
        rows.append({"image": stem, "sequence": sequence_of(stem), "has_smoke": bool(gt.any()), "n_boxes": len(bxs),
                     **frame_metrics(pred, gt)})
    smoke = [r for r in rows if r["has_smoke"]]
    empty = [r for r in rows if not r["has_smoke"]]
    return {"label_check": label_check, "n_frames": len(rows), "n_smoke_frames": len(smoke), "n_empty_frames": len(empty),
            "primary_smoke_frames": {k: float(np.mean([r[k] for r in smoke])) for k in ("iou", "precision", "recall")},
            "secondary_all_frames_eq1": float(np.mean([r["iou"] for r in rows])),
            "empty_frames_pred_frac": float(np.mean([r["pred_frac"] for r in empty])) if empty else None,
            "by_sequence": {s: float(np.mean([r["iou"] for r in smoke if r["sequence"] == s]))
                            for s in sorted({r["sequence"] for r in smoke})},
            "per_frame": rows}


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check-test", action="store_true")
    g.add_argument("--vn-dir")
    ap.add_argument("--data-dir", default=str(ROOT / "data" / "protocol_P"))
    ap.add_argument("--device", default="cuda")
    a = ap.parse_args()
    out = OUT_TEST if a.check_test else OUT_VN
    if out.exists():
        sys.exit(f"already done: {out}")
    if not a.check_test and not APPROVE.exists():
        sys.exit(f"not approved: {APPROVE} missing")
    predictor = load_predictor(a.device)
    res = check_test(predictor, a.data_dir) if a.check_test else run_vn(predictor, a.vn_dir)
    from kd_vn_eval import sha256
    res.update(sam_checkpoint_sha256=sha256(CKPT), evaluated=time.strftime("%Y-%m-%dT%H:%M:%S"), sam="vit_h sam_vit_h_4b8939.pth, box prompts, single mask",
               note="analysis only; SAM masks never used as labels or to choose anything")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k not in ("per_image", "per_frame")}, indent=1))


if __name__ == "__main__":
    main()
