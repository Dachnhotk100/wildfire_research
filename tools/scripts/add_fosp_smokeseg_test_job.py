"""Append the one-shot SmokeSeg test of the FoSp reproduction (runs after train_FoSp_SmokeSeg)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
q_path = ROOT / "configs" / "queue.json"
q = json.loads(q_path.read_text(encoding="utf-8-sig"))
assert "test_FoSp_SmokeSeg" not in [j["id"] for j in q["jobs"]]
q["jobs"].append({"id": "test_FoSp_SmokeSeg", "kind": "script", "env": "cmp", "needs": "train_FoSp_SmokeSeg",
                  "cmd": ["research_extension/compare/fosp_smokeseg_test.py"],
                  "done_file": "reports/test_results/SmokeSeg_FoSp.json",
                  "log": "reports/locks/SmokeSeg_FoSp.log"})
q_path.write_text(json.dumps(q, indent=1, ensure_ascii=False), encoding="utf-8")
print(len(q["jobs"]), "jobs; last:", q["jobs"][-1]["id"])
