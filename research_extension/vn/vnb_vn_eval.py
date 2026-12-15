"""Part B (separate study): score the LORO models on VN-40, once (docs/vn_b/00_PREREG_B.md, 15/12 03:20).

  python research_extension/vn/vnb_vn_eval.py --vn-dir D:/wildfire_vn_test

Each VN-40 frame is predicted by the fold model that did NOT see its recording (fold of rec_of(frame)); B1, B2 and
the stage-2 baseline BASE (E0IN_m3, zero-shot, never trained on WSDataset) are averaged over seeds 42, 7, 2026 per
frame. Metrics and statistics as kd_vn_eval.py (threshold 0.5; primary = 35 smoke frames; cluster bootstrap by
sequence smoke_NN). Contrasts: B2-BASE (primary), B1-BASE, B2-B1. Also per fold. Needs reports/vn_b/APPROVE_B_TEST;
runs once; refuses unless the locked VN masks are untouched and every checkpoint exists.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "research_extension" / "kd"))
from build_vnb import rec_of, strip_seg  # noqa: E402
from build_vnb_loro import FOLDS  # noqa: E402
from kd_stats import cluster_bootstrap_ci, paired_bootstrap_ci, wilcoxon_signed_rank  # noqa: E402
from kd_vn_eval import LOCKED_MANIFEST_SHA256, METRICS, load_locked_masks, predict_frames, sequence_of, sha256  # noqa: E402

SEEDS = (42, 7, 2026)
OUT = ROOT / "reports" / "vn_b" / "vnb_vn_external.json"
APPROVE = ROOT / "reports" / "vn_b" / "APPROVE_B_TEST"
FOLD_OF_REC = {v: k for k, v in FOLDS.items()}


def ckpt(arm, seed, fold=None):
    exp = f"E0IN_m3_P_pidnet_s_seed{seed}" if arm == "BASE" else f"VN{arm}_{fold}_pidnet_s_seed{seed}"
    return ROOT / "experiments" / exp / "checkpoints" / f"{exp}_miou.pt"


def fold_of(stem):
    return FOLD_OF_REC[rec_of(strip_seg(stem))]


def summarise(per_arm, stems, gts):
    """per_arm: {arm: [per-seed list of per-frame metric dicts, frame order]}."""
    smoke = np.array([g.any() for g in gts])
    groups = np.array([sequence_of(s) for s in stems])
    folds = np.array([fold_of(s) for s in stems])
    mean = {a: {k: np.mean([[f[k] for f in seed] for seed in per_arm[a]], axis=0) for k in METRICS + ("pred_frac",)}
            for a in per_arm}
    res = {"n_frames": len(stems), "n_smoke_frames": int(smoke.sum()), "primary_35_smoke_frames": {},
           "secondary_all_frames_eq1": {}, "secondary_empty_frames_pred_frac": {}, "contrasts": {}, "by_fold": {},
           "per_seed_primary_iou": {a: [float(np.mean([f["iou"] for f, s in zip(seed, smoke) if s])) for seed in per_arm[a]]
                                    for a in per_arm}}
    for a in per_arm:
        res["primary_35_smoke_frames"][a] = {k: float(mean[a][k][smoke].mean()) for k in METRICS}
        res["secondary_all_frames_eq1"][a] = float(mean[a]["iou"].mean())
        res["secondary_empty_frames_pred_frac"][a] = float(mean[a]["pred_frac"][~smoke].mean()) if (~smoke).any() else None
    for x, y, kind in (("B2", "BASE", "primary"), ("B1", "BASE", "secondary"), ("B2", "B1", "secondary")):
        out = {"kind": kind}
        for k in METRICS:
            xa, ya, g = mean[x][k][smoke], mean[y][k][smoke], groups[smoke]
            out[k] = {"sequence_cluster_bootstrap": cluster_bootstrap_ci(xa, ya, g),
                      "image_bootstrap": paired_bootstrap_ci(xa, ya), "wilcoxon": wilcoxon_signed_rank(xa, ya)}
        res["contrasts"][f"{x}-{y}"] = out
    for f in FOLDS:
        ix = (folds == f) & smoke
        res["by_fold"][f] = {"n_smoke": int(ix.sum()), **{a: float(mean[a]["iou"][ix].mean()) for a in per_arm}}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vn-dir", default="D:/wildfire_vn_test")
    ap.add_argument("--device", default="cuda")
    a = ap.parse_args()
    if OUT.exists():
        sys.exit(f"already evaluated: {OUT}")
    if not APPROVE.exists():
        sys.exit(f"not approved: {APPROVE} missing")
    need = [ckpt("BASE", s) for s in SEEDS] + [ckpt(arm, s, f) for arm in ("B1", "B2") for s in SEEDS for f in FOLDS]
    missing = [str(p) for p in need if not p.exists()]
    if missing:
        sys.exit("missing checkpoints:\n" + "\n".join(missing))
    frames = load_locked_masks(a.vn_dir)
    stems = [f[0] for f in frames]
    per_arm = {"BASE": [predict_frames(ckpt("BASE", s), frames, a.device) for s in SEEDS]}
    for arm in ("B1", "B2"):
        per_arm[arm] = []
        for s in SEEDS:
            rows = [None] * len(frames)
            for f in FOLDS:
                idx = [i for i, st in enumerate(stems) if fold_of(st) == f]
                for i, m in zip(idx, predict_frames(ckpt(arm, s, f), [frames[i] for i in idx], a.device)):
                    rows[i] = m
            per_arm[arm].append(rows)
    res = summarise(per_arm, stems, [f[2] for f in frames])
    res.update({"evaluated": time.strftime("%Y-%m-%dT%H:%M:%S"), "threshold": 0.5,
                "mask_manifest_sha256": LOCKED_MANIFEST_SHA256, "code_sha256": sha256(Path(__file__)),
                "checkpoints": {str(p.relative_to(ROOT)): sha256(p) for p in need},
                "note": "part B, separate study; LORO by source recording; 3 recordings only"})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "checkpoints"}, indent=1))


if __name__ == "__main__":
    main()
