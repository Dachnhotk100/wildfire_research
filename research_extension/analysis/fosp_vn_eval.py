"""The FoSp KD teachers on the Vietnam external set. Amendment 14/12/2026 (prereg 05_PREREG_KD). Exploratory;
answers "does the teacher itself transfer to VN?".

Teachers = the three cross-fitted FoSp models that produced the KD targets (experiments/FoSp_P_oof_f{1,2,3}_seed2077,
checkpoint SHA-256 checked against reports/kd/maps_oof_f{k}.json). The full-train FoSp checkpoint behind the Protocol
P test row (iter 75000) is no longer available, so it is not used. Reported: each fold model and the fold ensemble
(mean probability); the ensemble at threshold 0.5 is the headline number.

  python research_extension/analysis/fosp_vn_eval.py --vn-dir D:/wildfire_vn_test

Inference = research_extension/compare/predictors.py:fosp (same recipe as the locked Protocol P test), RNG fixed
per frame (np.random.seed(0), torch.manual_seed(0)) as in fosp_prob_maps.py; probability resized bilinear to
the hand-mask size; threshold 0.5 (same as the students in kd_vn_eval.py; 0.4, the FoSp config value, is also
reported). Metrics as kd_vn_eval.py. Needs reports/kd/APPROVE_TEST_EVAL; runs once.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "research_extension" / "kd"))
sys.path.insert(0, str(ROOT / "research_extension" / "compare"))
sys.path.insert(0, str(ROOT / "research_extension" / "repro"))
sys.path.insert(0, str(ROOT / "research_extension" / "data_tools"))

APPROVE = ROOT / "reports" / "kd" / "APPROVE_TEST_EVAL"
OUT = ROOT / "reports" / "test_results" / "fosp_vn_external.json"
FOLDS = (1, 2, 3)
CONFIG = "configs/fosp_P_oof_f{k}.py"


def summarise(rows, key):
    smoke = [r[key] for r in rows if r["has_smoke"]]
    empty = [r[key] for r in rows if not r["has_smoke"]]
    return {"primary_smoke_frames": {k: float(np.mean([x[k] for x in smoke])) for k in ("iou", "precision", "recall")},
            "secondary_all_frames_eq1": float(np.mean([x["iou"] for x in smoke + empty])),
            "empty_frames_pred_frac": float(np.mean([x["pred_frac"] for x in empty])) if empty else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vn-dir", required=True)
    a = ap.parse_args()
    if OUT.exists():
        sys.exit(f"already done: {OUT}")
    if not APPROVE.exists():
        sys.exit(f"not approved: {APPROVE} missing")
    from common import sha256_file
    cks = {}
    for k in FOLDS:
        rec = json.loads((ROOT / "reports" / "kd" / f"maps_oof_f{k}.json").read_text(encoding="utf-8"))
        ck = ROOT / rec["checkpoint"]
        if not ck.exists():
            sys.exit(f"missing teacher checkpoint {ck}")
        if sha256_file(ck) != rec["checkpoint_sha256"]:
            sys.exit(f"teacher checkpoint {ck} does not match reports/kd/maps_oof_f{k}.json")
        cks[k] = ck
    import torch
    import torch.nn.functional as F
    from kd_vn_eval import frame_metrics, load_locked_masks, sequence_of
    from predictors import fosp
    frames = load_locked_masks(a.vn_dir)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    probs = {}
    for k, ck in cks.items():
        predict, _ = fosp(ROOT / CONFIG.format(k=k), ck, device)
        for stem, img, gt in frames:
            np.random.seed(0)
            torch.manual_seed(0)
            p = predict(img)[None, None].float()
            probs[(k, stem)] = F.interpolate(p, size=gt.shape, mode="bilinear", align_corners=False)[0, 0].numpy()
        del predict
        torch.cuda.empty_cache() if device == "cuda" else None
    res = {"teachers": {f"f{k}": os.path.relpath(ck, ROOT) for k, ck in cks.items()}, "n_frames": len(frames)}
    per_frame = {}
    for name, ks in [("ensemble", FOLDS)] + [(f"f{k}", (k,)) for k in FOLDS]:
        rows = []
        for stem, img, gt in frames:
            prob = np.mean([probs[(k, stem)] for k in ks], axis=0)
            rows.append({"image": stem, "sequence": sequence_of(stem), "has_smoke": bool(gt.any()),
                         "t0.5": frame_metrics(prob >= 0.5, gt), "t0.4": frame_metrics(prob >= 0.4, gt)})
        res[name] = {"threshold_0.5": summarise(rows, "t0.5"), "threshold_0.4_fosp_config": summarise(rows, "t0.4")}
        per_frame[name] = rows
    res.update(evaluated=time.strftime("%Y-%m-%dT%H:%M:%S"), per_frame=per_frame)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "per_frame"}, indent=1))


if __name__ == "__main__":
    main()
