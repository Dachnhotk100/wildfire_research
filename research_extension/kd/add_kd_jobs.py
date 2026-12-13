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
  train_A0_s{42,7,2026}  baseline PIDNet-S re-run on THIS machine (RTX 5060 Ti 8 GB): E0IN config with micro-batch 4
                     and a 7 GB cap; every student below uses exactly these settings (fair comparison)
  train_A2_s42 / train_A3_s42 / train_A4b_s42   KD students (kd_student.py), then train_A4b_s7 / _s2026
                     A2 = KD from OOF FoSp, A3 = + box constraint, A4b = + region rule with the adjacency condition.
                     A4a (stability condition) is added only with --with-a4a (needs flipped-image teacher maps).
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
    ap.add_argument("--kd-lambda", default="20", help="weight of L_KD (pre-registered, B7)")
    ap.add_argument("--with-a4a", action="store_true")
    ap.add_argument("--with-a5", action="store_true",
                    help="exploratory arm A5 = A4b + BRRC Tversky (rc-lambda 5), seeds 42, 7, 2026 (amendment 12/12)")
    ap.add_argument("--with-at", action="store_true",
                    help="exploratory control AT = A0 + the same Tversky term (rc-lambda 5), no KD, seeds 42, 7, 2026 "
                         "(amendment 13/12): separates the KD part of A5 from its Tversky part")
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

    def student(arm, seed, kd_flags):
        exp = f"{arm}_mb4_P_pidnet_s_seed{seed}"
        j = json.loads(json.dumps(base).replace("D:/wildfire_research", root))
        cmd = [str(x) for x in j["cmd"]]
        for flag, val in (("--exp", exp), ("--seed", str(seed)), ("--micro-batch", "4"), ("--max-vram-gb", "7")):
            cmd[cmd.index(flag) + 1] = val
        j.update(id=f"train_{arm}_s{seed}", exp=exp, cmd=cmd + kd_flags)
        return j

    maps_dir = f"{root}/data/teacher_maps/fosp_oof_K{a.k}"
    kd = ["--kd-maps-dir", maps_dir, "--kd-lambda", a.kd_lambda, "--kd-tau", "2"]
    arms = {"A0": [], "A2": kd + ["--kd-box", "0", "--kd-region", "none"],
            "A3": kd + ["--kd-box", "1", "--kd-region", "none"],
            "A4b": kd + ["--kd-box", "1", "--kd-region", "adjacency"],
            "A4a": kd + ["--kd-box", "1", "--kd-region", "stability",
                         "--kd-flip-maps-dir", f"{root}/data/teacher_maps/fosp_oof_K{a.k}_flip"],
            "A5": kd + ["--kd-box", "1", "--kd-region", "adjacency", "--rc-lambda", "5"],
            "AT": ["--rc-lambda", "5"]}   # BRRC branch of train_repro with br_rho = 0: Tversky only, no KD
    order = [("A0", 42), ("A2", 42), ("A3", 42), ("A4b", 42)] + ([("A4a", 42)] if a.with_a4a else []) + \
            [("A0", 7), ("A0", 2026), ("A4b", 7), ("A4b", 2026)] + \
            ([("A5", 42), ("A5", 7), ("A5", 2026)] if a.with_a5 else []) + \
            ([("AT", 42), ("AT", 7), ("AT", 2026)] if a.with_at else [])
    rep = "research_extension/kd/kd_val_report.py"
    for arm, s in order:
        jobs.append(student(arm, s, arms[arm]))
        if (arm, s) == ("A4b", 42):
            # interim VALID report as soon as the four seed-42 arms exist (descriptive, prereg B10)
            jobs.append(script("kd_val_report_s42", [rep, "--out", "reports/kd/val_report_s42.json", "--allow-partial",
                                                     "--done-file", "reports/kd/val_report_s42.done.json"],
                               "reports/kd/val_report_s42.done.json", env="wfseg"))
    if a.with_a5:   # exploratory arm A5: its own valid report (the A0/A4b report above is already done)
        jobs.append(script("kd_val_report_a5", [rep, "--out", "reports/kd/val_report_a5.json", "--allow-partial",
                                                "--done-file", "reports/kd/val_report_a5.done.json"],
                           "reports/kd/val_report_a5.done.json", env="wfseg"))
    if a.with_at:   # exploratory control AT: its own valid report
        jobs.append(script("kd_val_report_at", [rep, "--out", "reports/kd/val_report_at.json", "--allow-partial",
                                                "--done-file", "reports/kd/val_report_at.done.json"],
                           "reports/kd/val_report_at.done.json", env="wfseg"))
    jobs += [
        script("kd_val_report_all", [rep, "--out", "reports/kd/val_report_all.json", "--allow-partial",
                                     "--done-file", "reports/kd/val_report_all.done.json"],
               "reports/kd/val_report_all.done.json", env="wfseg"),
        # last: needs an otherwise idle GPU; KD does not change the architecture, so A0 s42 stands for all arms
        script("kd_bench_speed", ["research_extension/kd/bench_speed.py", "--checkpoint",
                                  "experiments/A0_mb4_P_pidnet_s_seed42/checkpoints/A0_mb4_P_pidnet_s_seed42_miou.pt",
                                  "--out", "reports/kd/speed_bench.json", "--done-file", "reports/kd/speed_bench.done.json"],
               "reports/kd/speed_bench.done.json", env="wfseg"),
    ]
    added = [j for j in jobs if j["id"] not in have]
    # paths of already-queued KD jobs are refreshed (the repo may sit on a different drive next session);
    # the KD block is kept together, in the order above, after every non-KD job (whose order is untouched)
    by_id = {j["id"]: j for j in jobs}
    obsolete = {"train_A0rerun", "train_FoSp_oof_f1_r2", "kd_maps_oof_f1_r2", "kd_g0_oof_f1_r2"}
    q["jobs"] = [j for j in q["jobs"] if j["id"] not in obsolete and j["id"] not in by_id] + jobs
    QUEUE.write_text(json.dumps(q, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"queue: {len(added)} KD jobs added, {len(jobs) - len(added)} refreshed; total {len(q['jobs'])}")
    for j in jobs:
        print("  ", j["id"])


if __name__ == "__main__":
    main()
