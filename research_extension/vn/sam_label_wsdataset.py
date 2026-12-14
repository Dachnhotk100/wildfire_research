"""Part B (separate study): box-prompted SAM ViT-H pseudo-labels for the WSDataset TRAIN split.

  python research_extension/vn/sam_label_wsdataset.py --root C:/wsd/data --out C:/wsd/sam_masks/train
         --done-file reports/vn_b/sam_labels_train.done.json

Same pipeline as research_extension/analysis/sam_vn_quality.py (one box prompt per YOLO box, multimask_output=False,
union; empty label -> empty mask). Only the train split; resumable (existing masks are skipped); writes
manifest.csv (stem, n_boxes, mask_frac, sha256). These masks are training labels for part B only: they are never
shown to the annotator and never used as or to pre-fill test masks. Which frames part B actually uses (grouping by
source recording, exclusion of everything related to the VN test frames) is decided separately before training.
"""
import argparse
import csv
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "research_extension" / "analysis"))
sys.path.insert(0, str(ROOT / "research_extension" / "kd"))
sys.path.insert(0, str(ROOT / "research_extension" / "data_tools"))
from sam_vn_quality import load_predictor, sam_mask, yolo_boxes  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--done-file", required=True)
    ap.add_argument("--device", default="cuda")
    a = ap.parse_args()
    done = ROOT / a.done_file
    if done.exists():
        sys.exit(f"already done: {done}")
    split = next(p for p in Path(a.root).rglob("train") if (p / "images").is_dir() and (p / "labels").is_dir())
    imgs = sorted(p for p in (split / "images").iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    man = out / "manifest.csv"
    have = set()
    if man.exists():
        have = {r["stem"] for r in csv.DictReader(open(man, encoding="utf-8")) if (out / f"{r['stem']}.png").exists()}
    predictor = load_predictor(a.device)
    t0, n = time.time(), 0
    with open(man, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if not have and man.stat().st_size == 0:
            w.writerow(["stem", "n_boxes", "mask_frac", "sha256"])
        for p in imgs:
            if p.stem in have:
                continue
            lab = split / "labels" / f"{p.stem}.txt"
            rgb = np.asarray(Image.open(p).convert("RGB"))
            h, wd = rgb.shape[:2]
            bxs = yolo_boxes(lab, wd, h)
            m = sam_mask(predictor, rgb, bxs)
            q = out / f"{p.stem}.png"
            Image.fromarray(m.astype(np.uint8) * 255).save(q)
            w.writerow([p.stem, len(bxs), f"{m.mean():.6f}", hashlib.sha256(q.read_bytes()).hexdigest()])
            f.flush()
            n += 1
            if n % 200 == 0:
                print(f"{n} masks, {(time.time() - t0) / n:.2f} s/img", flush=True)
    done.parent.mkdir(parents=True, exist_ok=True)
    done.write_text(json.dumps({"status": "done", "n_images": len(imgs), "n_new": n, "out": str(out),
                                "seconds": round(time.time() - t0)}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
