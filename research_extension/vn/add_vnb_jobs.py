"""Queue part B (LORO, docs/vn_b/00_PREREG_B.md 15/12 03:20): the 3-fold build after the SAM labels, then
B2 (from the stage-2 baseline E0IN_m3 of the same seed) and B1 (ImageNet) per fold, seed 42 first, then 7, 2026.
Recipe = E0-IN-m3 (lr 1e-4, wd 1e-2, pos-weight 2.5, 50 epochs, batch 16, micro-batch 4). Idempotent; removes the
superseded single-split jobs."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
Q = ROOT / "configs" / "queue.json"
R = "C:/wildfire_research"
IMNET = f"{R}/checkpoints/pidnet_imagenet_converted/PIDNet_S_ImageNet_official_keys.pt"
FOLDS = ("cam16", "cam4", "frameseq")
jobs = [{"id": "vnb_loro_build", "kind": "script", "env": "wfseg", "needs": "vnb_sam_labels_train",
         "cmd": ["research_extension/vn/build_vnb_loro.py", "--ws", "C:/wsd/data", "--sam", "C:/wsd/sam_masks/train",
                 "--root", "C:/wsd/vnb_loro", "--vn-dir", "D:/wildfire_vn_test",
                 "--report", "reports/vn_b/loro_build_summary.json"],
         "done_file": "reports/vn_b/loro_build.done.json", "log": "reports/vn_b/logs/vnb_loro_build.log"}]
for seed in (42, 7, 2026):
    for arm in ("B2", "B1"):
        for fold in FOLDS:
            exp = f"VN{arm}_{fold}_pidnet_s_seed{seed}"
            data = f"C:/wsd/vnb_loro/fold_{fold}"
            cmd = ["research_extension/repro/train_repro.py", "--exp", exp, "--protocol", "P", "--data-dir", data,
                   "--manifest", f"{data}/manifest.csv", "--model-size", "s", "--init-imagenet", IMNET, "--lr", "1e-4",
                   "--weight-decay", "1e-2", "--pos-weight", "2.5", "--epochs", "50", "--batch-size", "16",
                   "--micro-batch", "4", "--num-workers", "2", "--val-num-workers", "1", "--prefetch-factor", "1",
                   "--seed", str(seed), "--max-vram-gb", "7", "--cpu-threads", "2"]
            if arm == "B2":
                cmd += ["--init-checkpoint",
                        f"{R}/experiments/E0IN_m3_P_pidnet_s_seed{seed}/checkpoints/E0IN_m3_P_pidnet_s_seed{seed}_miou.pt"]
            jobs.append({"id": f"train_{exp}", "kind": "pidnet", "env": "wfseg", "exp": exp,
                         "needs": "vnb_loro_build", "cmd": cmd})
q = json.loads(Q.read_text(encoding="utf-8-sig"))
drop = {j["id"] for j in jobs} | {"vnb_build"} | {j["id"] for j in q["jobs"] if j["id"].startswith("train_VNB")}
q["jobs"] = [j for j in q["jobs"] if j["id"] not in drop] + jobs
Q.write_text(json.dumps(q, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(len(jobs), [j["id"] for j in q["jobs"]][-4:])
