"""Append the part-B SAM labelling job (WSDataset train) to configs/queue.json after the part-A jobs. Idempotent."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
Q = ROOT / "configs" / "queue.json"
JOB = {"id": "vnb_sam_labels_train", "kind": "script", "env": "wfseg",
       "cmd": ["research_extension/vn/sam_label_wsdataset.py", "--root", "C:/wsd/data", "--out", "C:/wsd/sam_masks/train",
               "--done-file", "reports/vn_b/sam_labels_train.done.json"],
       "done_file": "reports/vn_b/sam_labels_train.done.json", "log": "reports/vn_b/logs/vnb_sam_labels_train.log"}
q = json.loads(Q.read_text(encoding="utf-8-sig"))
q["jobs"] = [j for j in q["jobs"] if j["id"] != JOB["id"]] + [JOB]
Q.write_text(json.dumps(q, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print([j["id"] for j in q["jobs"]][-6:])
