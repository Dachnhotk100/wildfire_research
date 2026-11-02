"""Summarize reports/test_results/R2_THRESHOLD.json: test metrics at t=0.5 vs the validation-chosen t*,
3-seed means for Baseline 5GB and BRRC, and the integrity check against the earlier locked 0.5 numbers."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R = json.loads((ROOT / "reports" / "test_results" / "R2_THRESHOLD.json").read_text(encoding="utf-8"))

rows = []
for ds, entry in R["datasets"].items():
    for name, res in entry["models"].items():
        bt = res["by_threshold"]
        ts = sorted(bt, key=float)
        for t in ts:
            m = bt[t]
            rows.append({"dataset": ds, "model": name, "threshold": float(t),
                         "mIoU": round(m["mean_iou"], 4), "precision": round(m["mean_precision"], 4),
                         "recall": round(m["mean_recall"], 4), "f1": round(m["mean_f1"], 4),
                         "upstream_mIoU_at_0.5": round(res["upstream"]["mean_iou"], 4) if "upstream" in res else ""})
out = ROOT / "reports" / "R2_threshold_test_summary.csv"
with open(out, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print("wrote", out)
for r in rows:
    if r["dataset"] == "P_all":
        print(f"{r['model']:26s} t={r['threshold']:.2f}  mIoU {r['mIoU']:.4f}  P {r['precision']:.3f}  R {r['recall']:.3f}"
              f"  F1 {r['f1']:.3f}  {'(upstream@0.5 ' + str(r['upstream_mIoU_at_0.5']) + ')' if r['upstream_mIoU_at_0.5'] != '' and r['threshold'] == 0.5 else ''}")
