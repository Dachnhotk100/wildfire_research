"""Wildfire smoke segmentation demo: run the trained models on your own images and save side-by-side overlays.

    demo.cmd                        -> all images in demo\images
    demo.cmd path\to\img.jpg ...    -> specific images or folders
    demo.cmd --device cpu           -> force CPU (automatic when the GPU is busy with training)

Models (Protocol P checkpoints, test mIoU on the 80 manual masks in brackets):
  PIDNet-S (WACV 2025, reproduced) [0.608] · BRRC (ours, PIDNet-S + Tversky) [0.624, seed 42]
  FoSp [0.613] · SegFormer-B2 [0.485] · Mask2Former Swin-T [0.571]
Outputs: demo\output\<image>_compare.jpg (red = predicted smoke) and demo\output\summary.csv.
The models were trained on UAV / mast-camera wildfire images; other image types may give poor results.
"""
import argparse
import csv
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("HF_HOME", str(ROOT / "tools" / "hf_cache"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

import warnings  # noqa: E402

warnings.filterwarnings("ignore")   # library deprecation notices only; they do not affect predictions
import cv2  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

EXP = ROOT / "experiments"
UPSTREAM = ROOT / "third_party" / "wildfire-real-time-segmentation"
MODELS = [
    dict(name="PIDNet-S (WACV 2025 repro)", kind="pidnet", thr=0.5,
         ckpt=EXP / "E0IN_P_pidnet_s_seed42" / "checkpoints" / "E0IN_P_pidnet_s_seed42_miou.pt"),
    dict(name="BRRC (ours)", kind="pidnet", thr=0.5,
         ckpt=EXP / "BRRC_E2b_lam5_P_pidnet_s_seed42" / "checkpoints" / "BRRC_E2b_lam5_P_pidnet_s_seed42_miou.pt"),
    dict(name="FoSp", kind="fosp", thr=0.4, config=ROOT / "configs" / "fosp_P.py",
         ckpt=next((p for p in (EXP / "FoSp_P_seed2077" / "best_mf_beta_iter_75000.pth",   # full mmcv checkpoint
                                EXP / "FoSp_P_seed2077" / "best_mf_beta_iter_75000_weights_only.pth")  # portable copy
                    if p.exists()), EXP / "FoSp_P_seed2077" / "best_mf_beta_iter_75000.pth")),
    dict(name="SegFormer-B2", kind="segformer", thr=0.5, pretrained="nvidia/mit-b2",
         ckpt=EXP / "SegFormerB2_P_seed42" / "checkpoints" / "SegFormerB2_P_seed42_best.pt"),
    dict(name="Mask2Former Swin-T", kind="mask2former", thr=0.5,
         pretrained="facebook/mask2former-swin-tiny-ade-semantic",
         ckpt=EXP / "Mask2FormerSwinT_P_seed42" / "checkpoints" / "Mask2FormerSwinT_P_seed42_best.pt"),
]
EVAL_SIZE = (1080, 1920)
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}


def pick_device(requested):
    if requested != "auto":
        return requested
    if not torch.cuda.is_available():
        return "cpu"
    free, _ = torch.cuda.mem_get_info()
    if free < 2.5 * 2**30:
        print(f"GPU has only {free / 2**30:.1f} GiB free (training running?) -> using CPU")
        return "cpu"
    return "cuda"


def pidnet_predictor(ckpt, device):
    """Same model and preprocessing as the upstream evaluation (WFSeg 'valid' transform at 1080x1920)."""
    cwd = os.getcwd()
    os.chdir(UPSTREAM)
    sys.path.insert(0, str(UPSTREAM))
    from models.pidnet import get_seg_model
    from pidnet_utils.configs import config
    os.chdir(cwd)
    config.MODEL.NAME = "pidnet_s"
    model = get_seg_model(cfg=config, imgnet_pretrained=True)
    sd = torch.load(ckpt, map_location="cpu")
    sd = {k[len("model."):]: v for k, v in sd.items() if k.startswith("model.")}   # FullModel -> PIDNet weights
    model.load_state_dict(sd, strict=True)
    model.to(device).eval()
    mean = torch.tensor([0.485, 0.456, 0.406]).view(3, 1, 1)
    std = torch.tensor([0.229, 0.224, 0.225]).view(3, 1, 1)

    @torch.no_grad()
    def predict(path):
        rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
        x = torch.from_numpy(rgb).permute(2, 0, 1).float().div(255).unsqueeze(0)
        x = F.interpolate(x, size=EVAL_SIZE, mode="bilinear", align_corners=False, antialias=True)[0]
        x = ((x - mean) / std).unsqueeze(0).to(device)
        out = model(x)
        logit = F.interpolate(out[1], size=EVAL_SIZE, mode="bilinear", align_corners=True)
        return torch.sigmoid(logit)[0, 0].cpu()
    return predict


def fosp_predictor(config, ckpt, device):
    sys.path.insert(0, str(ROOT / "research_extension" / "compare"))
    for p in (ROOT / "third_party" / "FoSp", ROOT / "third_party" / "FoSp" / "inpainter_setting"):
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
    load_checkpoint(model, str(ckpt), map_location="cpu", logger="silent")
    model.to(device).eval()
    pipeline = Compose([LoadImage()] + cfg.data.test.pipeline[1:])
    target = [0] if device == "cuda" else [-1]

    @torch.no_grad()
    def predict(path):
        data = scatter(collate([pipeline(dict(img=str(path)))], samples_per_gpu=1), target)[0]
        prob = model.inference(data["img"][0], data["img_metas"][0], rescale=True)
        return F.interpolate(prob, size=EVAL_SIZE, mode="bilinear", align_corners=False)[0, 0].cpu()
    return predict


def hf_predictor(kind, pretrained, ckpt, device):
    sys.path.insert(0, str(ROOT / "research_extension" / "compare"))
    from transformers.utils import logging as hf_logging
    hf_logging.set_verbosity_error()   # base weights load before the fine-tuned checkpoint replaces every tensor
    from predictors import segformer_or_m2f
    predict, _ = segformer_or_m2f(kind, pretrained, ckpt, device)
    return predict


def build(m, device):
    if m["kind"] == "pidnet":
        return pidnet_predictor(m["ckpt"], device)
    if m["kind"] == "fosp":
        return fosp_predictor(m["config"], m["ckpt"], device)
    return hf_predictor(m["kind"], m["pretrained"], m["ckpt"], device)


def panel(img, mask, title, sub):
    h, w = 360, 640
    base = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    if mask is not None:
        m = cv2.resize(mask.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST).astype(bool)
        over = base.copy()
        over[m] = (0.45 * over[m] + 0.55 * np.array([0, 0, 255])).astype(np.uint8)
        cnts, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(over, cnts, -1, (0, 0, 255), 2)
        base = over
    bar = np.full((44, w, 3), 255, np.uint8)
    cv2.putText(bar, title, (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2, cv2.LINE_AA)
    cv2.putText(bar, sub, (8, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (60, 60, 60), 1, cv2.LINE_AA)
    return np.vstack([bar, base])


def collect(paths):
    out = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            out += sorted(f for f in p.iterdir() if f.suffix.lower() in IMG_EXT)
        elif p.suffix.lower() in IMG_EXT and p.exists():
            out.append(p)
        else:
            print("skip (not an image):", p)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="*", default=[str(Path(__file__).parent / "images")])
    ap.add_argument("--out", default=str(Path(__file__).parent / "output"))
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--no-open", action="store_true", help="do not open the output folder at the end")
    a = ap.parse_args()
    images = collect(a.inputs)
    if not images:
        sys.exit("No images found. Put .jpg/.png files in demo\\images or pass paths.")
    device = pick_device(a.device)
    torch.set_num_threads(2)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    print(f"{len(images)} image(s), device {device}")

    preds = {p: {} for p in images}   # image -> model name -> (mask, ms)
    for m in MODELS:
        if not Path(m["ckpt"]).exists():
            print(f"[{m['name']}] checkpoint missing, skipped: {m['ckpt']}")
            continue
        t0 = time.time()
        predict = build(m, device)
        print(f"[{m['name']}] loaded in {time.time() - t0:.1f}s")
        for p in images:
            t = time.time()
            prob = predict(p).numpy()
            if device == "cuda":
                torch.cuda.synchronize()
            preds[p][m["name"]] = (prob > m["thr"], (time.time() - t) * 1000)
        del predict
        if device == "cuda":
            torch.cuda.empty_cache()

    rows = []
    for p in images:
        img = cv2.imread(str(p))
        tiles = [panel(img, None, "Input", p.name[:60])]
        for m in MODELS:
            if m["name"] not in preds[p]:
                continue
            mask, ms = preds[p][m["name"]]
            pct = 100.0 * mask.mean()
            tiles.append(panel(img, mask, m["name"], f"smoke {pct:.2f}% of image | thr {m['thr']} | {ms:.0f} ms"))
            rows.append({"image": p.name, "model": m["name"], "smoke_percent": round(pct, 3),
                         "threshold": m["thr"], "inference_ms": round(ms, 1), "device": device})
        while len(tiles) % 3:
            tiles.append(np.full_like(tiles[0], 255))
        grid = np.vstack([np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles), 3)])
        dst = out / f"{p.stem}_compare.jpg"
        cv2.imwrite(str(dst), grid, [cv2.IMWRITE_JPEG_QUALITY, 92])
        print("saved", dst)
    with open(out / "summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("summary:", out / "summary.csv")
    if not a.no_open and os.name == "nt":
        subprocess.Popen(["explorer", str(out)])


if __name__ == "__main__":
    main()
