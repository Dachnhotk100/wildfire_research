"""Append the KD-study jobs (directions a + b) to configs/queue.json -- idempotent, paths for THIS machine.

Order (each job is skipped automatically once its output exists; FoSp/PIDNet jobs resume from their last
checkpoint after a crash or a machine shutdown):
  kd_maps_insample   FoSp checkpoint of the earlier study on ALL train images (only if that checkpoint is present)
  kd_g0_insample     G0 statistics for those in-sample maps (informative only, not the decision)
  for k = 1..K:
    train_FoSp_oof_f{k}  FoSp, official config, trained on the other folds (configs/fosp_P_oof_f{k}.py)
    kd_maps_oof_f{k}     its maps for the held-out fold k
    kd_g0_oof_f{k}       early G0 read on fold k
  kd_g0_oof          G0 on all OOF maps + pre-registered GO/STOP decision
  train_A0rerun      baseline PIDNet-S (same config as E0IN_m3 seed 42) re-run on THIS machine/library stack,
                     so that later KD students are compared with a baseline from the same hardware/software
Usage: python research_extension/kd/add_kd_jobs.py [--k 3] [--max-vram-gb 6]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kd_common import ROOT  # noqa: E402

QUEUE = ROOT / "configs" / "queue.json"
SETS = "data/views/fosp_P_trainval/ImageSets/Segmentation"


def script(jid, cmd, done, needs=None, env="cmp"):
    j = {"id": jid, "kind": "script", "env": env, "cmd": cmd, "done_file": done, "log": f"reports/kd/logs/{jid}.log"}
    if needs:
        j["needs"] = needs
    return j


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--max-vram-gb", default="6")
    a = ap.parse_args()
    root = ROOT.as_posix()
    q = json.loads(QUEUE.read_text(encoding="utf-8-sig"))
    have = {j["id"] for j in q["jobs"]}
    maps, g0 = "research_extension/kd/fosp_prob_maps.py", "research_extension/kd/g0_gate.py"
    jobs = [
        script("kd_maps_insample", [maps, "--config", "configs/fosp_P.py",
                                    "--checkpoint", "GLOB:experiments/FoSp_P_seed2077/best_mf_beta_iter_*.pth",
                                    "--stems-file", f"{SETS}/train.txt", "--out-dir", "data/teacher_maps/fosp_insample",
                                    "--tag", "insample", "--done-file", "reports/kd/maps_insample.json",
                                    "--max-vram-gb", a.max_vram_gb, "--skip-if-missing"],
               "reports/kd/maps_insample.json"),
        script("kd_g0_insample", [g0, "--maps-dir", "data/teacher_maps/fosp_insample", "--label", "insample",
                                  "--out", "reports/kd/G0_insample.json"],
               "reports/kd/G0_insample.json", needs="kd_maps_insample"),
    ]
    for k in range(1, a.k + 1):
        exp = f"FoSp_P_oof_f{k}_seed2077"
        jobs += [
            {"id": f"train_FoSp_oof_f{k}", "kind": "fosp", "env": "cmp", "exp": exp,
             "cmd": ["research_extension/compare/run_fosp.py", "--config", f"{root}/configs/fosp_P_oof_f{k}.py",
                     "--seed", "2077", "--max-vram-gb", a.max_vram_gb, "--cpu-threads", "2"]},
            script(f"kd_maps_oof_f{k}", [maps, "--config", f"configs/fosp_P_oof_f{k}.py",
                                         "--checkpoint", f"GLOB:experiments/{exp}/best_mf_beta_iter_*.pth",
                                         "--stems-file", f"{SETS}/holdout_f{k}.txt",
                                         "--out-dir", f"data/teacher_maps/fosp_oof_K{a.k}", "--tag", f"oof_f{k}",
                                         "--done-file", f"reports/kd/maps_oof_f{k}.json",
                                         "--max-vram-gb", a.max_vram_gb],
                   f"reports/kd/maps_oof_f{k}.json", needs=f"train_FoSp_oof_f{k}"),
            script(f"kd_g0_oof_f{k}", [g0, "--maps-dir", f"data/teacher_maps/fosp_oof_K{a.k}",
                                       "--stems-file", f"{SETS}/holdout_f{k}.txt", "--require-all",
                                       "--label", f"oof_f{k}", "--out", f"reports/kd/G0_oof_f{k}.json"],
                   f"reports/kd/G0_oof_f{k}.json", needs=f"kd_maps_oof_f{k}"),
        ]
    jobs.append(script("kd_g0_oof", [g0, "--maps-dir", f"data/teacher_maps/fosp_oof_K{a.k}",
                                     "--stems-file", f"{SETS}/train.txt", "--require-all", "--decide",
                                     "--label", f"oof_K{a.k}_all", "--out", "reports/kd/G0_oof.json"],
                       "reports/kd/G0_oof.json", needs=f"kd_g0_oof_f{a.k}"))
    base = next(j for j in q["jobs"] if j["id"] == "train_E0IN_m3")
    rerun = json.loads(json.dumps(base).replace("D:/wildfire_research", root)
                       .replace("E0IN_m3_P_pidnet_s_seed42", "A0rerun_E0IN_m3_P_pidnet_s_seed42"))
    rerun["id"] = "train_A0rerun"
    jobs.append(rerun)
    added = [j for j in jobs if j["id"] not in have]
    # paths of already-queued KD jobs are refreshed (the repo may sit on a different drive next session)
    by_id = {j["id"]: j for j in jobs}
    q["jobs"] = [by_id.get(j["id"], j) for j in q["jobs"]] + added
    QUEUE.write_text(json.dumps(q, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"queue: {len(added)} KD jobs added, {len(jobs) - len(added)} refreshed; total {len(q['jobs'])}")
    for j in jobs:
        print("  ", j["id"])


if __name__ == "__main__":
    main()
