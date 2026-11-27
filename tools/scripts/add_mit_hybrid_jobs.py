"""Insert the H1 (PIDNet-S + MiT-B1 hybrid I-branch, baseline loss) and H2 (H1 architecture + BRRC's
recall-calibrated Tversky loss, rc-lambda=5) jobs into configs/queue.json.

STATUS (2026-11-27): the pidnet_mit_hybrid architecture (research_extension/methods/pidnet_mit_hybrid.py) is
NEW CODE written this session. No H1/H2 run has ever completed in this repository -- there is no prior
queue.json entry, experiments/ directory, or run_meta.json for anything named H1/H2/hybrid/MiT. Any "0.709
mIoU" / "14.9M params" / "32 FPS" figures from an outside document are UNVERIFIED until a real run on real
hardware produces experiments/<exp>/summary.json. Treat this script as scheduling the FIRST attempt, not a
continuation of prior work.

Env: "cmp" (not "wfseg"), because pidnet_mit_hybrid.py imports `transformers`, which is only in the
cmp_py38 lock (configs/requirements_lock_cmp_py38.txt). kind stays "pidnet": queue_runner.py's do_train()
is architecture-agnostic (it just runs the given --exp/--resume cmd with the given env's interpreter), so no
runner changes are needed.

VRAM WARNING: MiT-B1 (~13.7M extra params) plus a second full forward pass (on a 0.5x-downsampled copy of
the image) use noticeably more VRAM than plain PIDNet-S. --micro-batch/--max-vram-gb below are conservative
starting guesses, NOT measured on real hardware (this sandbox has no GPU). Before queuing the full grid on
the rented machine, run ONE job by hand with --max-train-batches 2 --max-val-batches 2 and watch
`nvidia-smi`/the script's own peak_vram_gib log column; raise --micro-batch if there's headroom, lower it
(and/or --max-vram-gb) if it OOMs.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
Q = ROOT / "configs" / "queue.json"
q = json.loads(Q.read_text(encoding="utf-8-sig"))

BASE = ["research_extension/repro/train_repro.py", "--protocol", "P",
        "--data-dir", "D:/wildfire_research/data/protocol_P", "--manifest", "D:/wildfire_research/data/manifests/protocol_P_manifest.csv",
        "--model-size", "s", "--init-imagenet", "D:/wildfire_research/checkpoints/pidnet_imagenet_converted/PIDNet_S_ImageNet_official_keys.pt",
        "--arch", "pidnet_mit_hybrid", "--mit-variant", "nvidia/mit-b1", "--mit-lr", "5e-5", "--mit-warmup-epochs", "3",
        "--lr", "1e-4", "--weight-decay", "1e-2", "--pos-weight", "2.5", "--epochs", "50", "--batch-size", "16", "--micro-batch", "2",
        "--num-workers", "2", "--val-num-workers", "1", "--prefetch-factor", "1", "--max-vram-gb", "0", "--cpu-threads", "2"]


def job(jid, exp, seed, extra, select=None):
    j = {"id": jid, "kind": "pidnet", "env": "cmp", "exp": exp,
         "cmd": [BASE[0], "--exp", exp] + BASE[1:] + ["--seed", str(seed)] + extra}
    if select:
        j["select"] = select
    return j


# H1: hybrid architecture, baseline loss (plain BCE + boundary, same as E0IN) -- 3 seeds for the headline
# mIoU comparison against PIDNet-S (E0IN) and the other 4 benchmarked methods.
h1 = [
    job("train_H1_MiT_seed42", "H1_MiT_P_pidnet_s_seed42", 42, []),
    job("train_H1_MiT_seed7", "H1_MiT_P_pidnet_s_seed7", 7, []),
    job("train_H1_MiT_seed2026", "H1_MiT_P_pidnet_s_seed2026", 2026, []),
]
# H2: H1 architecture + BRRC's recall-calibrated Tversky loss only (rc-lambda=5; br-rho left at 0, matching
# this repo's existing finding that the boundary-reliability (BR) component underperformed -- see
# reports/BRRC_DESIGN_PREREGISTRATION.md). Run seed 42 first; seeds 7/2026 are queued directly after it
# rather than gated behind a manual check (queue.json has no "skip unless prior job looks good" mechanism),
# so PRUNE them (delete the two job dicts, or move reports/QUEUE_PAUSE in before they start) if H1/H2 seed42
# results don't look promising enough to justify the extra 2 runs.
h2 = [
    job("train_H2_MiT_Tversky_seed42", "H2_MiT_Tversky_P_pidnet_s_seed42", 42,
        ["--rc-lambda", "5", "--rc-alpha", "0.3", "--rc-beta", "0.7"]),
    job("train_H2_MiT_Tversky_seed7", "H2_MiT_Tversky_P_pidnet_s_seed7", 7,
        ["--rc-lambda", "5", "--rc-alpha", "0.3", "--rc-beta", "0.7"]),
    job("train_H2_MiT_Tversky_seed2026", "H2_MiT_Tversky_P_pidnet_s_seed2026", 2026,
        ["--rc-lambda", "5", "--rc-alpha", "0.3", "--rc-beta", "0.7"]),
]

new_jobs = h1 + h2
ids = [j["id"] for j in q["jobs"]]
assert not any(j["id"] in ids for j in new_jobs), "H1/H2 MiT-hybrid jobs already present"
pos = ids.index("eval_FINAL")  # insert before the final locked evaluation, like every other training job
q["jobs"] = q["jobs"][:pos] + new_jobs + q["jobs"][pos:]
q["description"] += (" H1 (PIDNet-S+MiT-B1 hybrid I-branch) and H2 (H1 + Tversky rc-lambda=5) jobs added "
                      "2026-11-27 -- NEW architecture, no prior run in this repo; verify seed42 before "
                      "letting seed7/2026 run.")
Q.write_text(json.dumps(q, indent=1, ensure_ascii=False), encoding="utf-8")
print([j["id"] for j in q["jobs"]])
