"""Decision-threshold calibration on the Protocol P VALIDATION split (SAM labels) — never reads test data.
Pre-registration: reports/THRESHOLD_CALIBRATION_PREREG.md.

For each model: per-image metrics (paper Eq. 1 conventions, same as evaluator_core.per_image_metrics) at
t in {0.05..0.95}; t* = argmax mean per-image IoU (ties < 1e-4 -> closest to 0.5).
    python threshold_calibration.py [--device cuda]
Writes reports/threshold_calibration_val.json and .csv.
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(HERE.parents[1] / "tools" / "hf_cache"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path.insert(0, str(HERE.parent / "repro"))
sys.path.insert(0, str(HERE.parent / "compare"))
from common import ROOT, assert_not_test, sha256_file  # noqa: E402
from evaluator_core import build_model, chdir_repo, make_dataset  # noqa: E402

THRESHOLDS = [round(0.05 * i, 2) for i in range(1, 20)]
EXP = ROOT / "experiments"
MODELS = [
    dict(name="PIDNet-S repro (E0-IN) s42", method="PIDNet-S repro", kind="pidnet",
         ckpt=EXP / "E0IN_P_pidnet_s_seed42/checkpoints/E0IN_P_pidnet_s_seed42_miou.pt"),
    *[dict(name=f"Baseline 5GB s{s}", method="Baseline 5GB", kind="pidnet",
           ckpt=EXP / f"E0IN_m3_P_pidnet_s_seed{s}/checkpoints/E0IN_m3_P_pidnet_s_seed{s}_miou.pt") for s in (42, 7, 2026)],
    dict(name="BRRC s42", method="BRRC", kind="pidnet",
         ckpt=EXP / "BRRC_E2b_lam5_P_pidnet_s_seed42/checkpoints/BRRC_E2b_lam5_P_pidnet_s_seed42_miou.pt"),
    *[dict(name=f"BRRC s{s}", method="BRRC", kind="pidnet",
           ckpt=EXP / f"BRRC_best_P_pidnet_s_seed{s}/checkpoints/BRRC_best_P_pidnet_s_seed{s}_miou.pt") for s in (7, 2026)],
    dict(name="FoSp", method="FoSp", kind="fosp", config=ROOT / "configs/fosp_P.py",
         checkpoint=EXP / "FoSp_P_seed2077/best_mf_beta_iter_75000.pth"),
    dict(name="SegFormer-B2", method="SegFormer-B2", kind="segformer", pretrained="nvidia/mit-b2",
         checkpoint=EXP / "SegFormerB2_P_seed42/checkpoints/SegFormerB2_P_seed42_best.pt"),
    dict(name="Mask2Former Swin-T", method="Mask2Former", kind="mask2former",
         pretrained="facebook/mask2former-swin-tiny-ade-semantic",
         checkpoint=EXP / "Mask2FormerSwinT_P_seed42/checkpoints/Mask2FormerSwinT_P_seed42_best.pt"),
]


def metrics_all_thresholds(prob, gt, t):
    """prob [H,W] float, gt [H,W] bool, t [K] -> dict of [K] arrays (per_image_metrics conventions)."""
    pred = prob[None] > t[:, None, None]
    g = gt[None]
    tp = (pred & g).sum((1, 2)).double()
    fp = (pred & ~g).sum((1, 2)).double()
    fn = (~pred & g).sum((1, 2)).double()
    n = float(gt.numel())
    iou = torch.ones_like(tp) if gt.sum() == 0 else tp / (tp + fp + fn)
    safe = lambda a, b: torch.where(b > 0, a / b.clamp(min=1), torch.zeros_like(a))  # noqa: E731
    return {"iou": iou, "precision": safe(tp, tp + fp), "recall": safe(tp, tp + fn),
            "f1": safe(2 * tp, 2 * tp + fp + fn), "accuracy": (n - fp - fn) / n}


def pick(mean_iou):
    best = max(mean_iou.values())
    cands = [t for t, v in mean_iou.items() if best - v < 1e-4]
    return min(cands, key=lambda t: abs(t - 0.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="cuda")
    a = ap.parse_args()
    assert_not_test("valid")
    torch.set_num_threads(2)
    dev = a.device
    t = torch.tensor(THRESHOLDS, device=dev)
    chdir_repo()
    ds, _ = make_dataset(str(ROOT / "data" / "protocol_P"), "valid", manual_masks=False)
    loader = torch.utils.data.DataLoader(ds, batch_size=1, shuffle=False, num_workers=2)
    out = {"split": "valid (701, SAM labels)", "thresholds": THRESHOLDS, "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "prereg": "reports/THRESHOLD_CALIBRATION_PREREG.md", "models": {}}
    for m in MODELS:
        t0 = time.time()
        sums = None
        if m["kind"] == "pidnet":
            fm = build_model("s", str(m["ckpt"]), dev)
            with torch.no_grad():
                for batch in loader:
                    o = fm.model(batch["img"].to(dev))
                    prob = torch.sigmoid(F.interpolate(o[1], size=batch["img"].shape[-2:], mode="bilinear",
                                                       align_corners=True))[0, 0]
                    r = metrics_all_thresholds(prob, (batch["mask"][0, 0] > 0.5).to(dev), t)
                    sums = r if sums is None else {k: sums[k] + r[k] for k in r}
            ck = m["ckpt"]
            del fm
        else:
            from predictors import make_predictor
            predict, _ = make_predictor({**m, "checkpoint": str(m["checkpoint"]),
                                         "config": str(m.get("config", ""))}, dev)
            for i in range(len(ds)):
                gt = (ds[i]["mask"][0] > 0.5).to(dev)
                np.random.seed(0)   # FoSp inference samples np.random.randn; fixed for reproducibility
                prob = predict(Path(ds.img_dir) / ds.img_list[i]).to(dev)
                r = metrics_all_thresholds(prob, gt, t)
                sums = r if sums is None else {k: sums[k] + r[k] for k in r}
            ck = m["checkpoint"]
            del predict
        torch.cuda.empty_cache()
        n = len(ds)
        per_t = {f"{thr:.2f}": {k: float(v[i] / n) for k, v in sums.items()} for i, thr in enumerate(THRESHOLDS)}
        best = pick({thr: per_t[f"{thr:.2f}"]["iou"] for thr in THRESHOLDS})
        out["models"][m["name"]] = {"method": m["method"], "checkpoint": str(Path(ck).relative_to(ROOT)),
                                    "sha256": sha256_file(ck), "t_star": best, "by_threshold": per_t}
        print(f"{m['name']:28s} t*={best:.2f}  val mIoU {per_t[f'{best:.2f}']['iou']:.4f} "
              f"(@0.50 {per_t['0.50']['iou']:.4f})  {time.time() - t0:.0f}s", flush=True)
    # shared threshold per method (argmax of the seed-averaged curve), reference only
    out["method_t_star"] = {}
    for meth in sorted({v["method"] for v in out["models"].values()}):
        runs = [v for v in out["models"].values() if v["method"] == meth]
        curve = {thr: float(np.mean([r["by_threshold"][f"{thr:.2f}"]["iou"] for r in runs])) for thr in THRESHOLDS}
        out["method_t_star"][meth] = pick(curve)
    rep = ROOT / "reports"
    (rep / "threshold_calibration_val.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    with open(rep / "threshold_calibration_val.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "threshold", "val_mIoU", "val_precision", "val_recall", "val_f1", "is_t_star"])
        for name, v in out["models"].items():
            for thr in THRESHOLDS:
                r = v["by_threshold"][f"{thr:.2f}"]
                w.writerow([name, thr, round(r["iou"], 5), round(r["precision"], 5), round(r["recall"], 5),
                            round(r["f1"], 5), int(thr == v["t_star"])])
    print("method t*:", out["method_t_star"])


if __name__ == "__main__":
    main()
