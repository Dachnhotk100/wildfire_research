"""Queue part B: build the leak-free set (after the SAM labels), then 6 trainings, paired by seed (B2 first).
Recipe = E0-IN-m3 (lr 1e-4, wd 1e-2, pos-weight 2.5, 50 epochs, batch 16, micro-batch 4); B1 from ImageNet,
B2 from the stage-2 baseline E0IN_m3 checkpoint of the same seed. Idempotent."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
Q = ROOT / "configs" / "queue.json"
R = "C:/wildfire_research"
DATA, MAN = "C:/wsd/protocol_VB", "C:/wsd/protocol_VB/manifest.csv"
IMNET = f"{R}/checkpoints/pidnet_imagenet_converted/PIDNet_S_ImageNet_official_keys.pt"
jobs = [{"id": "vnb_build", "kind": "script", "env": "wfseg", "needs": "vnb_sam_labels_train",
         "cmd": ["research_extension/vn/build_vnb.py", "--ws", "C:/wsd/data", "--sam", "C:/wsd/sam_masks/train",
                 "--out", DATA, "--vn-dir", "D:/wildfire_vn_test", "--new60", "C:/wsd/vn_new60",
                 "--report", "reports/vn_b/build_summary.json"],
         "done_file": "reports/vn_b/build.done.json", "log": "reports/vn_b/logs/vnb_build.log"}]
for seed in (42, 7, 2026):
    for arm in ("B2", "B1"):
        exp = f"VN{arm}_pidnet_s_seed{seed}"
        cmd = ["research_extension/repro/train_repro.py", "--exp", exp, "--protocol", "P", "--data-dir", DATA,
               "--manifest", MAN, "--model-size", "s", "--init-imagenet", IMNET, "--lr", "1e-4",
               "--weight-decay", "1e-2", "--pos-weight", "2.5", "--epochs", "50", "--batch-size", "16",
               "--micro-batch", "4", "--num-workers", "2", "--val-num-workers", "1", "--prefetch-factor", "1",
               "--seed", str(seed), "--max-vram-gb", "7", "--cpu-threads", "2"]
        if arm == "B2":
            cmd += ["--init-checkpoint",
                    f"{R}/experiments/E0IN_m3_P_pidnet_s_seed{seed}/checkpoints/E0IN_m3_P_pidnet_s_seed{seed}_miou.pt"]
        jobs.append({"id": f"train_{exp}", "kind": "pidnet", "env": "wfseg", "exp": exp, "needs": "vnb_build",
                     "cmd": cmd})
q = json.loads(Q.read_text(encoding="utf-8-sig"))
ids = {j["id"] for j in jobs}
q["jobs"] = [j for j in q["jobs"] if j["id"] not in ids] + jobs
Q.write_text(json.dumps(q, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print([j["id"] for j in q["jobs"]][-8:])
