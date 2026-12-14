"""Queue the extra analyses of the 14/12/2026 amendment (prereg 05_PREREG_KD) and make the test/VN jobs wait for
the human approval file instead of being skipped when it is missing.

Resulting order after kd_val_report_at:
  kd_val_report_all, kd_bench_speed                       (valid only)
  sam_label_error_test     CPU, descriptive (SAM pseudo-labels vs manual masks of the 80 test images)
  sam_pipeline_check_test  GPU, our SAM ViT-H box-prompt pipeline vs the shipped SAM masks on the 80 test images
  wait_approve             polls (no GPU, up to 72 h) for reports/kd/APPROVE_TEST_EVAL, created by the author only
  kd_test_eval, kd_vn_eval, sam_vn_quality, fosp_vn_eval  (each needs wait_approve; each runs once)
Idempotent.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
Q = ROOT / "configs" / "queue.json"
APPROVE = "reports/kd/APPROVE_TEST_EVAL"
VN = "D:/wildfire_vn_test"


def script(i, env, cmd, done, needs=None):
    j = {"id": i, "kind": "script", "env": env, "cmd": cmd, "done_file": done, "log": f"reports/analysis/logs/{i}.log"}
    if needs:
        j["needs"] = needs
    return j


NEW_PRE = [
    script("sam_label_error_test", "wfseg", ["research_extension/analysis/sam_label_error_test.py"],
           "reports/analysis/sam_label_error_test.json"),
    script("sam_pipeline_check_test", "wfseg", ["research_extension/analysis/sam_vn_quality.py", "--check-test"],
           "reports/analysis/sam_pipeline_check_test.json"),
    {"id": "wait_approve", "kind": "wait", "file": APPROVE, "timeout_hours": 72},
]
NEW_POST = [
    script("sam_vn_quality", "wfseg", ["research_extension/analysis/sam_vn_quality.py", "--vn-dir", VN],
           "reports/test_results/sam_vn_quality.json", "wait_approve"),
    script("fosp_vn_eval", "cmp", ["research_extension/analysis/fosp_vn_eval.py", "--vn-dir", VN],
           "reports/test_results/fosp_vn_external.json", "wait_approve"),
]
GATED = ("kd_test_eval", "kd_vn_eval")


def main():
    q = json.loads(Q.read_text(encoding="utf-8-sig"))
    jobs = q["jobs"]
    ids = [j["id"] for j in jobs]
    new_ids = {j["id"] for j in NEW_PRE + NEW_POST}
    jobs = [j for j in jobs if j["id"] not in new_ids]
    gated = [j for j in jobs if j["id"] in GATED]
    later = [j for j in jobs if j["id"] in ("kd_val_report_all", "kd_bench_speed")]
    rest = [j for j in jobs if j["id"] not in GATED and j not in later]
    for j in gated:
        j["needs"] = "wait_approve"
    cut = max(i for i, j in enumerate(rest) if j["id"] == "kd_val_report_at") + 1 if "kd_val_report_at" in ids else len(rest)
    q["jobs"] = rest[:cut] + later + NEW_PRE + gated + NEW_POST + rest[cut:]
    Q.write_text(json.dumps(q, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print([j["id"] for j in q["jobs"]][-12:])


if __name__ == "__main__":
    main()
