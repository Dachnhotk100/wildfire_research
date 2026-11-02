"""Inference latency of every compared model on this GPU (validation images only, batch 1, fp32, after warm-up).
PIDNet: forward at 1080x1920 (paper input). Others: their own pipeline via predictors.py (incl. pre/post-processing).
    python bench_inference.py [--n 20]  -> reports/inference_benchmark.json"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
os.environ.setdefault("HF_HOME", str(ROOT / "tools" / "hf_cache"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path.insert(0, str(ROOT / "research_extension" / "repro"))
sys.path.insert(0, str(ROOT / "research_extension" / "compare"))
sys.path.insert(0, str(ROOT / "research_extension" / "eval"))

import numpy as np  # noqa: E402
import torch  # noqa: E402

from evaluator_core import build_model, chdir_repo  # noqa: E402

EXP = ROOT / "experiments"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    a = ap.parse_args()
    imgs = sorted((ROOT / "data" / "protocol_P" / "images" / "valid").iterdir())[:a.n]
    chdir_repo()
    out = {"gpu": torch.cuda.get_device_name(0), "n_images": len(imgs), "models": {}}
    # PIDNet-S: network forward only (what runs on the UAV), 1080x1920
    fm = build_model("s", str(EXP / "E0IN_P_pidnet_s_seed42/checkpoints/E0IN_P_pidnet_s_seed42_miou.pt"), "cuda")
    x = torch.randn(1, 3, 1080, 1920, device="cuda")
    with torch.no_grad():
        for _ in range(5):
            fm.model(x)
        torch.cuda.synchronize()
        t = time.time()
        for _ in range(a.n):
            fm.model(x)
        torch.cuda.synchronize()
    ms = (time.time() - t) / a.n * 1000
    out["models"]["PIDNet-S (also BRRC, same network)"] = {
        "params": sum(p.numel() for p in fm.model.parameters()), "ms_per_image_forward": round(ms, 1),
        "fps": round(1000 / ms, 1), "input": "1080x1920"}
    del fm
    torch.cuda.empty_cache()
    from predictors import make_predictor
    entries = [
        ("FoSp (MiT-B3)", dict(kind="fosp", config=str(ROOT / "configs/fosp_P.py"),
                               checkpoint=str(EXP / "FoSp_P_seed2077/best_mf_beta_iter_75000.pth"))),
        ("SegFormer-B2", dict(kind="segformer", pretrained="nvidia/mit-b2",
                              checkpoint=str(EXP / "SegFormerB2_P_seed42/checkpoints/SegFormerB2_P_seed42_best.pt"))),
        ("Mask2Former Swin-T", dict(kind="mask2former", pretrained="facebook/mask2former-swin-tiny-ade-semantic",
                                    checkpoint=str(EXP / "Mask2FormerSwinT_P_seed42/checkpoints/"
                                                         "Mask2FormerSwinT_P_seed42_best.pt"))),
    ]
    for name, e in entries:
        predict, n_params = make_predictor(e, "cuda")
        for p in imgs[:3]:
            np.random.seed(0)
            predict(p)
        torch.cuda.synchronize()
        t = time.time()
        for p in imgs:
            np.random.seed(0)
            predict(p)
        torch.cuda.synchronize()
        ms = (time.time() - t) / len(imgs) * 1000
        out["models"][name] = {"params": int(n_params), "ms_per_image_pipeline": round(ms, 1),
                               "fps": round(1000 / ms, 1), "input": "512 (own pipeline, incl. image loading)"}
        del predict
        torch.cuda.empty_cache()
    (ROOT / "reports" / "inference_benchmark.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    torch.set_num_threads(2)
    main()
