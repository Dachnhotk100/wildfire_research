"""Descriptive error analysis of the SAM pseudo-labels of [1] against the 80 manual test masks (no model, no
training, nothing selected): where and how SAM misses smoke. Amendment 14/12/2026 (prereg 05_PREG_KD).

  python research_extension/analysis/sam_label_error_test.py [--data-dir data/protocol_P]

Per test image (native resolution, masks > 127):
  iou / precision / recall of the SAM mask vs the manual mask (iou = 1 when the manual mask is empty, as in [1]);
  gt_frac (manual smoke area) -> size bucket (small < 1 %, medium 1-10 %, large > 10 %);
  box_cover_gt  = share of manual smoke pixels inside the human boxes (how much smoke the box prompts even cover);
  fn_edge_share = share of missed smoke pixels (FN) within 8 px of the SAM mask (under-segmentation at the edge)
                  vs. farther away (whole regions missed);
  fp_outside_box_share = share of false-positive pixels outside every human box.
Aggregated overall, by source (BFF UAV / AIFM fixed camera) and by size bucket. Writes
reports/analysis/sam_label_error_test.{json,md}.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "research_extension" / "kd"))
sys.path.insert(0, str(ROOT / "research_extension" / "data_tools"))
from kd_stats import size_bucket  # noqa: E402
from sam_vs_bbox_train_stats import boxes_aifm, boxes_bff  # noqa: E402

EDGE_PX = 8
KEYS = ("iou", "precision", "recall", "gt_frac", "box_cover_gt", "fn_edge_share", "fp_outside_box_share")


def load_mask(p):
    return np.asarray(Image.open(p).convert("L")) > 127


def union_boxes(bxs, h, w):
    m = np.zeros((h, w), bool)
    for x0, y0, x1, y1 in bxs:
        m[max(0, int(round(y0))):max(0, int(round(y1))), max(0, int(round(x0))):max(0, int(round(x1)))] = True
    return m


def image_metrics(sam, gt, box):
    """sam, gt, box: bool arrays of one shape. None where a ratio has an empty denominator."""
    tp, fp, fn = (sam & gt).sum(), (sam & ~gt).sum(), (~sam & gt).sum()
    r = {"iou": 1.0 if gt.sum() == 0 else float(tp / (tp + fp + fn)),
         "precision": float(tp / (tp + fp)) if tp + fp else 0.0,
         "recall": float(tp / (tp + fn)) if tp + fn else 0.0,
         "gt_frac": float(gt.mean()), "sam_frac": float(sam.mean()),
         "box_cover_gt": float((gt & box).sum() / gt.sum()) if gt.sum() else None,
         "fp_outside_box_share": float((sam & ~gt & ~box).sum() / fp) if fp else None}
    if fn:
        d = ndimage.distance_transform_edt(~sam) if sam.any() else np.full(sam.shape, np.inf)
        r["fn_edge_share"] = float(((~sam & gt) & (d <= EDGE_PX)).sum() / fn)
    else:
        r["fn_edge_share"] = None
    return r


def summarise(rows):
    def agg(rs):
        out = {"n": len(rs)}
        for k in KEYS:
            v = [x[k] for x in rs if x[k] is not None]
            out[k] = {"mean": float(np.mean(v)), "median": float(np.median(v)), "n": len(v)} if v else None
        return out
    res = {"all": agg(rows), "by_source": {}, "by_size": {}}
    for s in sorted({r["source"] for r in rows}):
        res["by_source"][s] = agg([r for r in rows if r["source"] == s])
    for b in ("small", "medium", "large", "empty"):
        rs = [r for r in rows if r["size"] == b]
        if rs:
            res["by_size"][b] = agg(rs)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=str(ROOT / "data" / "protocol_P"))
    ap.add_argument("--out", default=str(ROOT / "reports" / "analysis" / "sam_label_error_test"))
    a = ap.parse_args()
    root = Path(a.data_dir)
    rows = []
    for mp in sorted((root / "manual_masks" / "test").glob("*.png")):
        stem = mp.stem
        aifm = (root / "images" / "test" / f"{stem}.jpeg").exists()
        gt = load_mask(mp)
        sam = load_mask(root / "sam_masks" / "test" / f"{stem}.png")
        if sam.shape != gt.shape:
            sam = np.asarray(Image.fromarray(sam.astype(np.uint8) * 255).resize(gt.shape[::-1], Image.NEAREST)) > 127
        h, w = gt.shape
        lab = root / "labels" / "test" / (f"{stem}.xml" if aifm else f"{stem}.txt")
        bxs = (boxes_aifm(lab, w, h) if aifm else boxes_bff(lab, w, h)) if lab.exists() else []
        r = image_metrics(sam, gt, union_boxes(bxs, h, w))
        r.update(image=stem, source="AIFM" if aifm else "BFF", size=size_bucket(r["gt_frac"]), n_boxes=len(bxs))
        rows.append(r)
    if len(rows) != 80:
        sys.exit(f"expected 80 test images, found {len(rows)}")
    res = {"n_images": len(rows), "edge_px": EDGE_PX, "summary": summarise(rows), "per_image": rows}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    f = lambda d, k: "–" if not d or d[k] is None else f"{d[k]['mean']:.3f}"  # noqa: E731
    lines = ["# SAM pseudo-labels vs manual masks, 80 test images (descriptive)", "",
             "| Group | n | IoU | Precision | Recall | Smoke area | Box covers smoke | Missed at edge | FP outside box |",
             "|---|---|---|---|---|---|---|---|---|"]
    groups = [("All", res["summary"]["all"])] + [(k, v) for k, v in res["summary"]["by_source"].items()] + \
             [(f"size {k}", v) for k, v in res["summary"]["by_size"].items()]
    for name, d in groups:
        lines.append(f"| {name} | {d['n']} | " + " | ".join(f(d, k) for k in KEYS) + " |")
    out.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
