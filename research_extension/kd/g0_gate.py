"""Gate G0: is the FoSp teacher different enough from SAM (and soft enough) to be worth distilling?

Compares stored FoSp probability maps p (fosp_prob_maps.py) with the SAM pseudo-labels y on TRAIN images only,
at the training resolution 1080x1920 (SAM mask: nearest-neighbour resize; human boxes scaled likewise).

Reported (overall and per source AIFM / BFF; definitions fixed in docs/kd_ab/05_PREREG_KD.md):
  iou_mean_img   mean over images with |y ∪ [p>0.5]| > 0 of IoU([p>0.5], y)          <- gate quantity 1
  iou_global     pixel IoU pooled over all images
  soft_frac      |0.2 < p < 0.8| / |y ∪ [p>0.5]|  (pooled)                              <- gate quantity 2
  pred_outside_box   share of [p>0.5] pixels outside every human box
  cand_fn_in_box     |y=0 ∧ p>0.5 ∧ inside box| / |y=1|   (where FoSp proposes smoke SAM missed)
  cand_rev           |y=1 ∧ p<0.5| / |y=1|              (where FoSp rejects SAM smoke)
  iou by SAM smoke size: small (<1% of image), medium (1-10%), large (>10%)

Decision rule (applied only with --decide, i.e. to the complete OOF maps):
  GO   if iou_mean_img < 0.95 AND soft_frac >= 0.01
  STOP otherwise (teacher ~ copy of SAM, or almost no soft information)
SAM-vs-FoSp agreement says nothing about which one is right; that needs human masks (not available outside test).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kd_common import EVAL_H, EVAL_W, ROOT, assert_not_test, box_union, boxes_for, source_of  # noqa: E402

IOU_MAX, SOFT_MIN = 0.95, 0.01


def new_acc():
    acc = {k: 0 for k in ("n_img", "inter", "union", "soft", "pred_pos", "pred_out_box", "sam_pos",
                          "cand_fn_in_box", "cand_rev", "n_img_no_sam", "n_img_no_box")}
    acc.update({"ious": [], "size": {}})
    return acc


def add(acc, p, y, box, has_sam, has_box):
    pred = p > 0.5
    inter = int((pred & y).sum())
    union = int((pred | y).sum())
    acc["n_img"] += 1
    acc["inter"] += inter
    acc["union"] += union
    acc["soft"] += int(((p > 0.2) & (p < 0.8)).sum())
    acc["pred_pos"] += int(pred.sum())
    acc["pred_out_box"] += int((pred & ~box).sum())
    acc["sam_pos"] += int(y.sum())
    acc["cand_fn_in_box"] += int((~y & pred & box).sum())
    acc["cand_rev"] += int((y & ~pred).sum())
    acc["n_img_no_sam"] += int(not has_sam)
    acc["n_img_no_box"] += int(not has_box)
    if union > 0:
        iou = inter / union
        acc["ious"].append(iou)
        frac = y.mean()
        b = "none" if frac == 0 else "small" if frac < 0.01 else "medium" if frac < 0.10 else "large"
        acc["size"].setdefault(b, []).append(iou)


def summarise(acc):
    div = lambda a, b: (a / b) if b else None  # noqa: E731
    return {"n_img": acc["n_img"], "n_img_scored": len(acc["ious"]),
            "n_img_without_sam_mask": acc["n_img_no_sam"], "n_img_without_box": acc["n_img_no_box"],
            "iou_mean_img": float(np.mean(acc["ious"])) if acc["ious"] else None,
            "iou_global": div(acc["inter"], acc["union"]),
            "soft_frac": div(acc["soft"], acc["union"]),
            "pred_outside_box": div(acc["pred_out_box"], acc["pred_pos"]),
            "cand_fn_in_box": div(acc["cand_fn_in_box"], acc["sam_pos"]),
            "cand_rev": div(acc["cand_rev"], acc["sam_pos"]),
            "iou_by_sam_size": {b: {"n": len(v), "iou_mean": float(np.mean(v))} for b, v in sorted(acc["size"].items())}}


def load_pair(stem, maps_dirs, data_dir, split):
    from PIL import Image
    mp = next((d / f"{stem}.png" for d in maps_dirs if (d / f"{stem}.png").exists()), None)
    if mp is None:
        return None
    p = np.asarray(Image.open(mp), dtype=np.float32) / 255.0
    assert p.shape == (EVAL_H, EVAL_W), (stem, p.shape)
    sp = data_dir / "sam_masks" / split / f"{stem}.png"
    if sp.exists():
        m = Image.open(sp).convert("L").resize((EVAL_W, EVAL_H), Image.NEAREST)
        y, has_sam = np.asarray(m) > 127, True
    else:
        y, has_sam = np.zeros((EVAL_H, EVAL_W), bool), False   # same convention as the training views
    src = source_of(stem)
    lab = data_dir / "labels" / split / (f"{stem}.xml" if src == "AIFM" else f"{stem}.txt")
    bxs = boxes_for(lab, src, EVAL_W, EVAL_H)
    return p, y, box_union(bxs, EVAL_H, EVAL_W), has_sam, bool(bxs), src


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--maps-dir", nargs="+", required=True)
    ap.add_argument("--data-dir", default=str(ROOT / "data" / "protocol_P"))
    ap.add_argument("--split", default="train")
    ap.add_argument("--stems-file", default=None, help="restrict to these stems (e.g. one fold's holdout list)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="")
    ap.add_argument("--decide", action="store_true", help="apply the pre-registered GO/STOP rule")
    ap.add_argument("--require-all", action="store_true", help="fail if any listed stem has no map")
    a = ap.parse_args(argv)
    assert_not_test(a.split)
    data_dir = Path(a.data_dir)
    maps_dirs = [Path(d) if Path(d).is_absolute() else ROOT / d for d in a.maps_dir]
    if a.stems_file:
        sf = Path(a.stems_file) if Path(a.stems_file).is_absolute() else ROOT / a.stems_file
        stems = [s for s in sf.read_text().split() if s]
    else:
        stems = sorted(p.stem for d in maps_dirs for p in d.glob("*.png"))
    accs = {"ALL": new_acc(), "AIFM": new_acc(), "BFF": new_acc()}
    missing = []
    for s in stems:
        r = load_pair(s, maps_dirs, data_dir, a.split)
        if r is None:
            missing.append(s)
            continue
        p, y, box, has_sam, has_box, src = r
        for k in ("ALL", src):
            add(accs[k], p, y, box, has_sam, has_box)
    if a.require_all and missing:
        sys.exit(f"{len(missing)} stems without a map, e.g. {missing[:3]}")
    res = {"label": a.label, "split": a.split, "maps_dirs": [str(d) for d in maps_dirs],
           "n_requested": len(stems), "n_missing_maps": len(missing),
           "thresholds": {"iou_max": IOU_MAX, "soft_min": SOFT_MIN, "pred": 0.5, "soft_band": [0.2, 0.8]},
           **{k: summarise(v) for k, v in accs.items()}}
    if a.decide:
        al = res["ALL"]
        reasons = []
        if al["iou_mean_img"] is None or al["iou_mean_img"] >= IOU_MAX:
            reasons.append(f"iou_mean_img={al['iou_mean_img']} >= {IOU_MAX}: teacher ~ copy of SAM")
        if al["soft_frac"] is None or al["soft_frac"] < SOFT_MIN:
            reasons.append(f"soft_frac={al['soft_frac']} < {SOFT_MIN}: almost no soft information")
        res["decision"] = "STOP" if reasons else "GO"
        res["decision_reasons"] = reasons
    out = Path(a.out) if Path(a.out).is_absolute() else ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    brief = {k: res[k] for k in res if k in ("label", "n_requested", "n_missing_maps", "decision")}
    brief["ALL"] = {k: res["ALL"][k] for k in ("iou_mean_img", "soft_frac", "cand_fn_in_box")}
    print(json.dumps(brief))
    return res


if __name__ == "__main__":
    main()
