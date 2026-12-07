"""One-shot test of the FoSp reproduction on SmokeSeg (official test split + small/medium/large subsets).

The checkpoint is the one selected on the SmokeSeg *validation* split by the official EvalHook
(best_mf_beta_iter_*.pth). A lock file records SHA-256 of the checkpoint, config, manifest and this script before
any test mask is read; the script refuses to run twice.

Metrics (per image, averaged over images = the released FoSp code's `*_by_image` formulas; threshold 0.4 from the
FoSp config): mIoU (smoke-class IoU), F-beta with beta=1 (released code) and beta^2=0.3 (common smoke/SOD convention,
reported for reference), precision, recall; M = mean squared error between the sigmoid map and the binary mask
(paper: "mMse"), MAE also reported. Pixel-pooled IoU is reported as well.
    python fosp_smokeseg_test.py [--checkpoint PATH]
"""
import os
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

# torch>=2.6 defaults torch.load(weights_only=True); our own mmcv/PIDNet checkpoints pickle numpy scalars
# (iter/epoch meta, RNG state), so resume fails with UnpicklingError. All loaded files are produced by this
# repo or by the official upstream releases, so restore the pre-2.6 default for this process.
os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")

import numpy as np
import torch
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONFIG = ROOT / "configs" / "fosp_SmokeSeg.py"
WORK = ROOT / "experiments" / "FoSp_SmokeSeg_seed2077"
VIEW = ROOT / "data" / "views" / "fosp_smokeseg"
MANIFEST = ROOT / "data" / "manifests" / "smokeseg_manifest.csv"
LOCK = ROOT / "reports" / "locks" / "SmokeSeg_FoSp.json"
RESULT = ROOT / "reports" / "test_results" / "SmokeSeg_FoSp.json"
SPLITS = ("test", "test_small", "test_medium", "test_large")
THR = 0.4
PAPER = {  # FoSp paper, Table 3 (SmokeSeg test): F-beta, mIoU (%), M
    "test": (72.05, 59.03, 0.0079), "test_small": (66.03, 52.68, 0.0010),
    "test_medium": (75.90, 62.99, 0.0037), "test_large": (74.98, 62.24, 0.0208)}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def per_image(prob, gt):
    pred = prob > THR
    inter = float(np.logical_and(pred, gt).sum())
    union = float(np.logical_or(pred, gt).sum())
    p_area, g_area = float(pred.sum()), float(gt.sum())
    precision = inter / max(1.0, p_area)
    recall = inter / max(1.0, g_area)
    f1 = 2 * precision * recall / max(precision + recall, 0.001)
    fb03 = 1.3 * precision * recall / max(0.3 * precision + recall, 0.001)
    return {"iou": inter / union if union > 0 else float("nan"), "f1": f1, "fbeta_0.3": fb03,
            "precision": precision, "recall": recall, "mse": float(((prob - gt) ** 2).mean()),
            "mae": float(np.abs(prob - gt).mean()), "inter": inter, "union": union}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint", default="")
    a = ap.parse_args()
    if RESULT.exists():
        sys.exit(f"refusing to re-run: {RESULT} already exists (one-shot test)")
    ckpt = Path(a.checkpoint) if a.checkpoint else max(WORK.glob("best_mf_beta_iter_*.pth"),
                                                       key=lambda p: p.stat().st_mtime)
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    lock = {"lock_id": "SmokeSeg_FoSp", "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "checkpoint": str(ckpt.relative_to(ROOT)), "checkpoint_sha256": sha(ckpt),
            "config_sha256": sha(CONFIG), "manifest_sha256": sha(MANIFEST), "script_sha256": sha(__file__),
            "threshold": THR, "splits": list(SPLITS), "selection": "best val mF-beta (official EvalHook, val 300)"}
    LOCK.write_text(json.dumps(lock, indent=1), encoding="utf-8")

    predict, n_params = fosp_native(CONFIG, ckpt)
    results = {"lock": lock, "n_params": int(n_params), "paper_table3": PAPER, "splits": {}}
    for split in SPLITS:
        ids = [l.strip() for l in (VIEW / "ImageSets" / "Segmentation" / f"{split}.txt").read_text().splitlines()
               if l.strip()]
        rows = []
        for i in ids:
            img = VIEW / "JPEGImages" / f"{i}.jpg"
            gt = np.array(Image.open(VIEW / "SegmentationClass" / f"{i}.png")) > 0
            prob = predict(img)
            assert prob.shape == gt.shape, (i, prob.shape, gt.shape)
            rows.append(per_image(prob, gt))
        agg = {k: float(np.nanmean([r[k] for r in rows])) for k in ("iou", "f1", "fbeta_0.3", "precision",
                                                                      "recall", "mse", "mae")}
        agg["iou_pixel_pooled"] = sum(r["inter"] for r in rows) / max(1.0, sum(r["union"] for r in rows))
        agg["n_images"], agg["n_empty_union"] = len(rows), int(sum(np.isnan(r["iou"]) for r in rows))
        results["splits"][split] = agg
        pf, pm, pM = PAPER[split]
        print(f"{split:12s} n={len(rows):3d}  F1 {100 * agg['f1']:.2f} (paper Fb {pf})  mIoU {100 * agg['iou']:.2f} "
              f"(paper {pm})  M(mse) {agg['mse']:.4f} (paper {pM})  Fb0.3 {100 * agg['fbeta_0.3']:.2f}", flush=True)
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(results, indent=1), encoding="utf-8")
    print("wrote", RESULT)


def fosp_native(config, checkpoint):
    """Official FoSp inference (mmseg test pipeline, model.inference(rescale=True)) -> sigmoid probability at the
    image's own resolution, as in predictors.fosp but without resampling to the Protocol P evaluation size."""
    for p in (ROOT / "third_party" / "FoSp", ROOT / "third_party" / "FoSp" / "inpainter_setting", HERE):
        sys.path.insert(0, str(p))
    from run_fosp import patch_fosp_plugins, patch_mmcv_scatter
    patch_mmcv_scatter()
    patch_fosp_plugins()
    from mmcv import Config
    from mmcv.parallel import collate, scatter
    from mmcv.runner import load_checkpoint
    from mmseg.apis.inference import LoadImage
    from mmseg.datasets.pipelines import Compose
    from mmseg.models import build_segmentor
    cfg = Config.fromfile(str(config))
    cfg.model.pretrained = None
    cfg.model.train_cfg = None
    model = build_segmentor(cfg.model, test_cfg=cfg.get("test_cfg"))
    load_checkpoint(model, str(checkpoint), map_location="cpu")
    model.cuda().eval()
    pipeline = Compose([LoadImage()] + cfg.data.test.pipeline[1:])

    @torch.no_grad()
    def predict(path):
        data = scatter(collate([pipeline(dict(img=str(path)))], samples_per_gpu=1), [0])[0]
        prob = model.inference(data["img"][0], data["img_metas"][0], rescale=True)
        return prob[0, 0].cpu().numpy()
    return predict, sum(p.numel() for p in model.parameters() if p.requires_grad)


if __name__ == "__main__":
    torch.set_num_threads(2)
    main()
