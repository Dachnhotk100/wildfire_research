"""Remove the FoSp-on-SmokeSeg jobs from configs/queue.json (user decision 2026-10-30: all compared models stay on
Protocol P only). The partial run (experiments/FoSp_SmokeSeg_seed2077, 3000/120000 iterations) is kept on disk and
recorded as aborted; its test split was never evaluated."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
q_path = ROOT / "configs" / "queue.json"
q = json.loads(q_path.read_text(encoding="utf-8-sig"))
before = len(q["jobs"])
q["jobs"] = [j for j in q["jobs"] if j["id"] not in ("train_FoSp_SmokeSeg", "test_FoSp_SmokeSeg")]
q_path.write_text(json.dumps(q, indent=1, ensure_ascii=False), encoding="utf-8")

r_path = ROOT / "configs" / "experiments_registry.json"
reg = json.loads(r_path.read_text(encoding="utf-8-sig"))
reg["FoSp_SmokeSeg_seed2077"]["role"] = "HỦY theo quyết định người dùng 2026-10-30 (dừng ở iter 3000/120000; test chưa chấm)"
reg["FoSp_SmokeSeg_seed2077"].pop("test_lock", None)
r_path.write_text(json.dumps(reg, indent=1, ensure_ascii=False), encoding="utf-8")
print(f"jobs {before} -> {len(q['jobs'])}")
