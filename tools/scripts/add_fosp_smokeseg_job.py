"""Append the FoSp reproduction on its original dataset (SmokeSeg, official splits) to configs/queue.json and
register it in configs/experiments_registry.json. Test evaluation is run separately (fosp_smokeseg_test.py)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXP = "FoSp_SmokeSeg_seed2077"

q_path = ROOT / "configs" / "queue.json"
q = json.loads(q_path.read_text(encoding="utf-8-sig"))
assert "train_FoSp_SmokeSeg" not in [j["id"] for j in q["jobs"]]
q["jobs"].append({"id": "train_FoSp_SmokeSeg", "kind": "fosp", "env": "cmp", "exp": EXP,
                  "cmd": ["research_extension/compare/run_fosp.py", "--config",
                          "D:/wildfire_research/configs/fosp_SmokeSeg.py", "--seed", "2077",
                          "--max-vram-gb", "5", "--cpu-threads", "2"]})
q_path.write_text(json.dumps(q, indent=1, ensure_ascii=False), encoding="utf-8")

r_path = ROOT / "configs" / "experiments_registry.json"
reg = json.loads(r_path.read_text(encoding="utf-8-sig"))
reg[EXP] = {"method": "FoSp (AAAI 2024, code chính thức) trên SmokeSeg (dữ liệu gốc của paper)",
            "role": "tái thực nghiệm FoSp theo paper gốc (so với Bảng 3 của paper)", "epochs": 40,
            "val_key": "mf_beta", "test_lock": "SmokeSeg_FoSp"}
r_path.write_text(json.dumps(reg, indent=1, ensure_ascii=False), encoding="utf-8")
print(len(q["jobs"]), "jobs; last:", q["jobs"][-1]["id"])
