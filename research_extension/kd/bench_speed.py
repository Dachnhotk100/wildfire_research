"""Speed / size of the PIDNet-S student (for the edge-device section of the report).

  python bench_speed.py --checkpoint experiments/A0_mb4_P_pidnet_s_seed42/checkpoints/A0_mb4_P_pidnet_s_seed42_miou.pt
                        --out reports/kd/speed_bench.json

Measures on the GPU of this machine (a desktop GPU, NOT an edge device; numbers are an upper bound for Jetson-class
boards and are labelled as such): parameters, FLOPs per frame (torch FlopCounterMode, one forward), and latency of the
network forward alone and of forward + sigmoid + bilinear upsample to the input size, batch 1, fp32 and fp16 autocast,
at several input sizes. KD does not change the student architecture, so one checkpoint stands for every arm.
Run it while no training is using the GPU (the queue places it last); the GPU processes seen are recorded.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "research_extension" / "eval"))
sys.path.insert(0, str(ROOT / "research_extension" / "repro"))

SIZES = [(1080, 1920), (720, 1280), (544, 960), (360, 640)]


def gpu_apps():
    try:
        out = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=20).stdout.strip()
        return [l for l in out.splitlines() if l.strip()]
    except Exception as e:  # noqa: BLE001
        return [f"nvidia-smi failed: {e}"]


@torch.no_grad()
def time_it(fn, warmup, iters):
    for _ in range(warmup):
        fn()
    torch.cuda.synchronize()
    ts = []
    for _ in range(iters):
        s, e = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        s.record()
        fn()
        e.record()
        torch.cuda.synchronize()
        ts.append(s.elapsed_time(e))
    ts = np.array(ts)
    return {"mean_ms": float(ts.mean()), "p50_ms": float(np.median(ts)), "p90_ms": float(np.quantile(ts, 0.9)),
            "fps_mean": float(1000 / ts.mean())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--done-file", default="")
    ap.add_argument("--warmup", type=int, default=30)
    ap.add_argument("--iters", type=int, default=200)
    a = ap.parse_args()
    ck = (ROOT / a.checkpoint).resolve()
    out_path = (ROOT / a.out).resolve()
    from evaluator_core import build_model, chdir_repo
    chdir_repo()
    dev = "cuda"
    torch.backends.cudnn.benchmark = True
    apps_before = gpu_apps()
    net = build_model("s", str(ck), dev).model.eval()
    rep = {"created": time.strftime("%Y-%m-%dT%H:%M:%S"), "gpu": torch.cuda.get_device_name(0),
           "torch": torch.__version__, "cuda": torch.version.cuda, "checkpoint": str(ck),
           "n_params": int(sum(p.numel() for p in net.parameters())),
           "gpu_processes_at_start": apps_before,
           "note": "desktop GPU, batch 1; upper bound for edge boards (Jetson etc.), not an edge measurement",
           "sizes": {}}
    try:
        from torch.utils.flop_counter import FlopCounterMode
    except ImportError:
        FlopCounterMode = None
    for h, w in SIZES:
        x = torch.randn(1, 3, h, w, device=dev)
        entry = {}
        if FlopCounterMode is not None:
            with torch.no_grad(), FlopCounterMode(display=False) as fc:
                net(x)
            entry["gflops_forward"] = fc.get_total_flops() / 1e9   # FlopCounterMode counts 1 multiply-add = 2 FLOPs

        def fwd():
            return net(x)

        def full():
            o = net(x)
            o = o[1] if isinstance(o, (list, tuple)) else o
            return torch.sigmoid(torch.nn.functional.interpolate(o, size=(h, w), mode="bilinear", align_corners=True))

        entry["fp32_forward"] = time_it(fwd, a.warmup, a.iters)
        entry["fp32_forward_upsample"] = time_it(full, a.warmup, a.iters)
        with torch.autocast("cuda", dtype=torch.float16):
            entry["fp16_autocast_forward"] = time_it(fwd, a.warmup, a.iters)
            entry["fp16_autocast_forward_upsample"] = time_it(full, a.warmup, a.iters)
        entry["peak_mem_mib"] = round(torch.cuda.max_memory_allocated() / 2**20)
        torch.cuda.reset_peak_memory_stats()
        rep["sizes"][f"{h}x{w}"] = entry
        print(f"{h}x{w}: " + json.dumps(entry), flush=True)
    rep["gpu_processes_at_end"] = gpu_apps()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    L = [f"# PIDNet-S speed on {rep['gpu']} ({rep['created']})", "", f"> {rep['note']}", "",
         f"Parameters: {rep['n_params'] / 1e6:.2f} M", "",
         "| input | GFLOPs | fp32 fwd ms | fp32 fwd+up ms (FPS) | fp16 fwd ms | fp16 fwd+up ms (FPS) | peak MiB |",
         "|---|---|---|---|---|---|---|"]
    for k, e in rep["sizes"].items():
        L.append(f"| {k} | {e.get('gflops_forward', float('nan')):.1f} | {e['fp32_forward']['mean_ms']:.2f} | "
                 f"{e['fp32_forward_upsample']['mean_ms']:.2f} ({e['fp32_forward_upsample']['fps_mean']:.0f}) | "
                 f"{e['fp16_autocast_forward']['mean_ms']:.2f} | {e['fp16_autocast_forward_upsample']['mean_ms']:.2f} "
                 f"({e['fp16_autocast_forward_upsample']['fps_mean']:.0f}) | {e['peak_mem_mib']} |")
    out_path.with_suffix(".md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    if a.done_file:
        (ROOT / a.done_file).write_text(json.dumps({"report": str(out_path)}), encoding="utf-8")


if __name__ == "__main__":
    main()
