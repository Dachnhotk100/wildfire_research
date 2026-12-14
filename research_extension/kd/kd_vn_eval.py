"""EXTERNAL test of the KD study on the Vietnam set (WSDataset test split, 40 frames, 10 sequences; prereg B11 and
amendment 12/12/2026). Supplementary generalisation check only: never used to choose anything.

  python research_extension/kd/kd_vn_eval.py --vn-dir D:/wildfire_vn_test
      (refuses unless reports/kd/APPROVE_TEST_EVAL exists and the mask manifest hash equals the locked value)

Rules (fixed before any model was run on these frames):
  * masks: hand-drawn (Labelme, one label `smoke`), no SAM pre-fill; manifest outputs/mask_manifest.csv must hash to
    LOCKED_MANIFEST_SHA256 and every mask file must match its sha256 in the manifest;
  * checkpoints: <exp>_miou.pt of A0 / A4b (seeds 42, 7, 2026); A5 and AT each only if all 3 of their checkpoints exist (exploratory);
    stage-2 models (amendment 14/12/2026, added before any model was run on these frames): BASE = baseline E0-IN-m3
    (seeds 42, 7, 2026) and BRRC = the locked BRRC configuration (E2b lambda=5 seed 42, BRRC-best seeds 7, 2026);
  * preprocessing = the upstream test pipeline: RGB -> resize to 1080x1920 (antialias) -> ImageNet normalisation ->
    main head -> sigmoid -> bilinear resize back to the native frame size -> threshold 0.5 (the 640x640 frames are
    stretched to 16:9 exactly as the deployed model would see them; reported as a limitation);
  * primary: mean smoke IoU over the 35 frames with a non-empty mask (per frame: mean over the 3 seeds of an arm);
  * secondary: IoU over all 40 frames with the convention of [1] (IoU = 1 when the mask is empty) and the predicted
    smoke-pixel fraction on the 5 empty frames;
  * contrasts A4b - A0 (and A5 - A0, A5 - A4b, AT - A0, A5 - AT exploratory; BRRC - BASE stage-2 method):
    sequence-cluster bootstrap 95 % CI (10 000 resamples,
    seed 0; 10 clusters), image bootstrap and Wilcoxon reported beside it; descriptive only.
Runs ONCE: refuses if the result file exists.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from kd_stats import cluster_bootstrap_ci, paired_bootstrap_ci, wilcoxon_signed_rank  # noqa: E402

LOCKED_MANIFEST_SHA256 = "2abfb868008b11e33b8b770477a7a92dbb4baad504a30fe846aed4bf02a86861"
SEEDS = (42, 7, 2026)
CONFIRMATORY = ("A0", "A4b")
EXPLORATORY = ("A5", "AT")
STAGE2 = ("BASE", "BRRC")   # amendment 14/12/2026: stage-2 baseline and BRRC (3 seeds each), required arms
STAGE2_EXP = {"BASE": {s: f"E0IN_m3_P_pidnet_s_seed{s}" for s in (42, 7, 2026)},
              "BRRC": {42: "BRRC_E2b_lam5_P_pidnet_s_seed42", 7: "BRRC_best_P_pidnet_s_seed7",
                       2026: "BRRC_best_P_pidnet_s_seed2026"}}
METRICS = ("iou", "precision", "recall")
OUT = ROOT / "reports" / "test_results" / "kd_vn_external.json"
APPROVE = ROOT / "reports" / "kd" / "APPROVE_TEST_EVAL"
_SEQ = re.compile(r"^(smoke_\d+)")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sequence_of(stem):
    m = _SEQ.match(stem)
    if not m:
        raise ValueError(f"cannot derive sequence for {stem!r}")
    return m.group(1)


def frame_metrics(pred, gt):
    """pred, gt: bool arrays. Same conventions as research_extension/eval/evaluator_core.per_image_metrics."""
    tp = np.logical_and(pred, gt).sum()
    fp = np.logical_and(pred, ~gt).sum()
    fn = np.logical_and(~pred, gt).sum()
    iou = 1.0 if gt.sum() == 0 else tp / (tp + fp + fn)
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    return {"iou": float(iou), "precision": float(prec), "recall": float(rec), "pred_frac": float(pred.mean())}


def load_locked_masks(vn_dir):
    """Returns [(stem, image_path, mask_bool)] after checking the manifest hash and every mask hash."""
    from PIL import Image
    vn = Path(vn_dir)
    man = vn / "outputs" / "mask_manifest.csv"
    got = sha256(man)
    if got != LOCKED_MANIFEST_SHA256:
        sys.exit(f"mask manifest hash {got} != locked {LOCKED_MANIFEST_SHA256}: masks changed after locking")
    rows = []
    for r in csv.DictReader(open(man, encoding="utf-8-sig")):
        stem = Path(r["image"]).stem
        mpath = vn / "masks" / f"{stem}.png"
        if sha256(mpath) != r["sha256_mask"]:
            sys.exit(f"mask {mpath} does not match its locked hash")
        img = vn / "images" / r["image"] if not Path(r["image"]).is_absolute() else Path(r["image"])
        if not img.exists():
            img = vn / "images" / f"{stem}.jpg"
        rows.append((stem, img, np.array(Image.open(mpath).convert("L")) > 127))
    if len(rows) != 40:
        sys.exit(f"expected 40 frames, manifest lists {len(rows)}")
    return rows


def summarise(per_arm, stems, gts):
    """per_arm: {arm: [per-seed list of per-frame metric dicts]} -> result dict (pure numpy, unit-tested)."""
    smoke = np.array([g.any() for g in gts])
    groups = np.array([sequence_of(s) for s in stems])
    arms = list(per_arm)
    mean = {a: {k: np.mean([[f[k] for f in seed] for seed in per_arm[a]], axis=0)
                for k in METRICS + ("pred_frac",)} for a in arms}
    res = {"n_frames": len(stems), "n_smoke_frames": int(smoke.sum()), "n_empty_frames": int((~smoke).sum()),
           "n_sequences": int(len(np.unique(groups))), "arms": arms, "primary_35_smoke_frames": {},
           "secondary_all_frames_eq1": {}, "secondary_empty_frames_pred_frac": {}, "contrasts": {}, "by_sequence": {}}
    for a in arms:
        res["primary_35_smoke_frames"][a] = {k: float(mean[a][k][smoke].mean()) for k in METRICS}
        res["secondary_all_frames_eq1"][a] = float(mean[a]["iou"].mean())
        res["secondary_empty_frames_pred_frac"][a] = (float(mean[a]["pred_frac"][~smoke].mean())
                                                      if (~smoke).any() else None)

    def contrast(x, y):
        out = {}
        for k in METRICS:
            xa, ya, g = mean[x][k][smoke], mean[y][k][smoke], groups[smoke]
            out[k] = {"sequence_cluster_bootstrap": cluster_bootstrap_ci(xa, ya, g),
                      "image_bootstrap": paired_bootstrap_ci(xa, ya), "wilcoxon": wilcoxon_signed_rank(xa, ya)}
        return out
    pairs = [("A4b", "A0", "confirmatory_arms")]
    if "A5" in arms:
        pairs += [("A5", "A0", "exploratory"), ("A5", "A4b", "exploratory")]
    if "AT" in arms:
        pairs += [("AT", "A0", "exploratory")] + ([("A5", "AT", "exploratory")] if "A5" in arms else [])
    if "BASE" in arms and "BRRC" in arms:
        pairs += [("BRRC", "BASE", "stage2_method")]
    for x, y, kind in pairs:
        res["contrasts"][f"{x}-{y}"] = {"kind": kind, **contrast(x, y)}
    for seq in sorted(np.unique(groups)):
        ix = (groups == seq) & smoke
        res["by_sequence"][seq] = {"n_smoke": int(ix.sum()),
                                   **{a: (float(mean[a]["iou"][ix].mean()) if ix.any() else None) for a in arms}}
    return res


def ckpt(arm, seed):
    exp = STAGE2_EXP[arm][seed] if arm in STAGE2_EXP else f"{arm}_mb4_P_pidnet_s_seed{seed}"
    return ROOT / "experiments" / exp / "checkpoints" / f"{exp}_miou.pt"


def predict_frames(ck, frames, device="cuda"):
    import torch
    from PIL import Image
    from torchvision.transforms import v2
    sys.path.insert(0, str(ROOT / "research_extension" / "eval"))
    sys.path.insert(0, str(ROOT / "research_extension" / "repro"))
    from evaluator_core import build_model
    fm = build_model("s", str(ck), device)
    out = []
    with torch.no_grad():
        for stem, img_path, gt in frames:
            im = Image.open(img_path).convert("RGB")
            x = v2.functional.to_dtype(v2.functional.to_image(im), torch.uint8)
            x = v2.functional.resize(x, [1080, 1920], antialias=True)
            x = v2.functional.to_dtype(x, torch.float32, scale=True)
            x = v2.functional.normalize(x, mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
            o = fm.model(x.unsqueeze(0).to(device))
            o = o[1] if isinstance(o, (list, tuple)) else o
            o = torch.nn.functional.interpolate(o, size=(1080, 1920), mode="bilinear", align_corners=True)
            p = torch.nn.functional.interpolate(torch.sigmoid(o), size=gt.shape, mode="bilinear", align_corners=False)
            out.append(frame_metrics((p[0, 0] > 0.5).cpu().numpy(), gt))
    del fm
    torch.cuda.empty_cache()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vn-dir", default="D:/wildfire_vn_test")
    ap.add_argument("--device", default="cuda")
    a = ap.parse_args()
    if OUT.exists():
        sys.exit(f"already evaluated: {OUT} (the external set is scored once)")
    if not APPROVE.exists():
        sys.exit(f"not approved: create {APPROVE} yourself after reading the valid report")
    arms = CONFIRMATORY + tuple(x for x in EXPLORATORY if all(ckpt(x, s).exists() for s in SEEDS)) + STAGE2
    missing = [str(ckpt(x, s)) for x in arms for s in SEEDS if not ckpt(x, s).exists()]
    if missing:
        sys.exit("missing checkpoints:\n" + "\n".join(missing))
    frames = load_locked_masks(a.vn_dir)
    per_arm = {x: [predict_frames(ckpt(x, s), frames, a.device) for s in SEEDS] for x in arms}
    res = summarise(per_arm, [f[0] for f in frames], [f[2] for f in frames])
    res.update({"evaluated": time.strftime("%Y-%m-%dT%H:%M:%S"), "threshold": 0.5,
                "mask_manifest_sha256": LOCKED_MANIFEST_SHA256,
                "checkpoints": {f"{x}_s{s}": sha256(ckpt(x, s)) for x in arms for s in SEEDS},
                "code_sha256": sha256(Path(__file__)),
                "note": "supplementary generalisation check (prereg B11); 10 independent scenes; A5 and AT exploratory; BASE and BRRC = stage-2 models (amendment 14/12)"})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
