"""Move the remaining KD-study work to the RTX 5060 Ti (8 GB) -- edits configs/queue.json only.

What it does (idempotent; a timestamped backup of queue.json is written first):
  1. removes the duplicate fold-1 jobs: train_FoSp_oof_f1_r2, kd_maps_oof_f1_r2, kd_g0_oof_f1_r2
     (fold 1 already finished on 2026-12-02; the _r2 copy would cost ~10 GPU hours for nothing)
  2. replaces the single baseline job train_A0rerun (micro-batch 3, 5 GB cap = RTX 3050 settings) by three jobs
     train_A0_s42 / train_A0_s7 / train_A0_s2026 with micro-batch 4 (= 4 x 4 accumulation of upstream) and a 7 GB cap
     Experiment names: A0_mb4_P_pidnet_s_seed<N>. Every later KD arm (A2..A4) must use the SAME settings.
Nothing else is touched. The queue runner re-reads queue.json at every job boundary, so a running runner picks
the change up; if the runner is not running, start it with research_extension/repro/resume_queue.ps1.

Usage (from the repo root):
  <python> research_extension/kd/patch_queue_5060.py --dry-run     # show what would change
  <python> research_extension/kd/patch_queue_5060.py               # apply
"""
import argparse
import copy
import json
import shutil
import time
from pathlib import Path

DUPLICATES = ("train_FoSp_oof_f1_r2", "kd_maps_oof_f1_r2", "kd_g0_oof_f1_r2")
OLD_A0 = "train_A0rerun"
OLD_A0_EXP = "A0rerun_E0IN_m3_P_pidnet_s_seed42"
SEEDS = (42, 7, 2026)
MICRO_BATCH = "4"
MAX_VRAM_GB = "7"


def set_flag(cmd, flag, value):
    if flag not in cmd:
        raise SystemExit("flag %s not found in the baseline command: %s" % (flag, cmd))
    i = cmd.index(flag)
    cmd[i + 1] = value


def make_a0(template, seed):
    job = copy.deepcopy(template)
    exp = "A0_mb4_P_pidnet_s_seed%d" % seed
    job["id"] = "train_A0_s%d" % seed
    job["exp"] = exp
    cmd = [str(x) for x in job["cmd"]]
    set_flag(cmd, "--exp", exp)
    set_flag(cmd, "--seed", str(seed))
    set_flag(cmd, "--micro-batch", MICRO_BATCH)
    set_flag(cmd, "--max-vram-gb", MAX_VRAM_GB)
    job["cmd"] = cmd
    return job


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    root = Path(a.root)
    qpath = root / "configs" / "queue.json"
    q = json.loads(qpath.read_text(encoding="utf-8-sig"))
    jobs = q["jobs"]
    ids = [j["id"] for j in jobs]

    old_dir = root / "experiments" / OLD_A0_EXP
    if old_dir.exists():
        print("WARNING: %s already exists (old A0 run started?). It is left untouched." % old_dir)

    removed = [j for j in DUPLICATES if j in ids]
    jobs = [j for j in jobs if j["id"] not in DUPLICATES]

    new_jobs = []
    template = next((j for j in jobs if j["id"] == OLD_A0), None)
    if template is None:
        template = next((j for j in jobs if j["id"] == "train_A0_s42"), None)
        if template is None:
            raise SystemExit("neither %s nor train_A0_s42 found in queue.json" % OLD_A0)
    for s in SEEDS:
        new_jobs.append(make_a0(template, s))

    out, placed = [], False
    for j in jobs:
        if j["id"] == OLD_A0 or j["id"].startswith("train_A0_s"):
            if not placed:
                out.extend(new_jobs)
                placed = True
            continue
        out.append(j)
    if not placed:
        out.extend(new_jobs)
    q["jobs"] = out

    print("removed duplicates:", removed or "none (already removed)")
    print("baseline jobs now:")
    for j in out:
        if j["id"].startswith("train_A0"):
            c = j["cmd"]
            g = lambda f: c[c.index(f) + 1]
            print("  %-14s exp=%s seed=%s micro-batch=%s max-vram-gb=%s" % (
                j["id"], j["exp"], g("--seed"), g("--micro-batch"), g("--max-vram-gb")))
    print("total jobs: %d -> %d" % (len(ids), len(out)))

    if a.dry_run:
        print("dry run: nothing written")
        return
    bak = qpath.with_name("queue.json.bak_" + time.strftime("%Y%m%d_%H%M%S"))
    shutil.copy2(qpath, bak)
    qpath.write_text(json.dumps(q, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("written %s (backup: %s)" % (qpath, bak.name))


if __name__ == "__main__":
    main()
