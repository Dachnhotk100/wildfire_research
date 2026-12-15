"""Queue the one-off part-B VN-40 scoring after the last part-B training. Idempotent."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
Q = ROOT / "configs" / "queue.json"
JOB = {"id": "vnb_vn_eval", "kind": "script", "env": "wfseg", "needs": "train_VNB1_frameseq_pidnet_s_seed2026",
       "cmd": ["research_extension/vn/vnb_vn_eval.py", "--vn-dir", "D:/wildfire_vn_test"],
       "done_file": "reports/vn_b/vnb_vn_external.json", "log": "reports/vn_b/logs/vnb_vn_eval.log"}
q = json.loads(Q.read_text(encoding="utf-8-sig"))
q["jobs"] = [j for j in q["jobs"] if j["id"] != JOB["id"]] + [JOB]
Q.write_text(json.dumps(q, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print([j["id"] for j in q["jobs"]][-3:])
