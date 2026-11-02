"""Integrity check of the SmokeSeg release (FoSp, AAAI 2024): every image listed in the official splits
(third_party/FoSp/data/SmokeSeg/SmokeSeg_ImageSets/Segmentation/*.txt) exists with a mask, splits are disjoint,
and mask value sets. Writes a manifest CSV with SHA-256 per file. Images are not displayed or modified."""
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "raw" / "smokeseg" / "extracted" / "SmokeSeg"
SPLITS = ROOT / "third_party" / "FoSp" / "data" / "SmokeSeg" / "SmokeSeg_ImageSets" / "Segmentation"
OUT = ROOT / "data" / "manifests" / "smokeseg_manifest.csv"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    splits = {f.stem: [l.strip() for l in f.read_text().splitlines() if l.strip()] for f in sorted(SPLITS.glob("*.txt"))}
    for k, v in splits.items():
        print(f"{k}: {len(v)} ids, {len(set(v))} unique")
    main_sets = [set(splits[k]) for k in ("train", "val", "test")]
    print("disjoint train/val/test:", not (main_sets[0] & main_sets[1] or main_sets[0] & main_sets[2] or
                                          main_sets[1] & main_sets[2]))
    print("small+medium+large == test:", set(splits["test_small"]) | set(splits["test_medium"]) |
          set(splits["test_large"]) == main_sets[2])
    values, missing, rows = Counter(), [], []
    for split in ("train", "val", "test"):
        for i in splits[split]:
            img, msk = DATA / "JPEGImages" / f"{i}.jpg", DATA / "SegmentationClass" / f"{i}.png"
            if not (img.exists() and msk.exists()):
                missing.append(i)
                continue
            if split != "test":   # mask statistics only on train/val (test masks are not inspected)
                values.update(np.unique(np.array(Image.open(msk))).tolist())
            rows.append({"split": split, "id": i, "image_sha256": sha(img), "mask_sha256": sha(msk)})
    print("missing:", len(missing), missing[:5])
    print("mask values (train/val):", dict(values))
    OUT.write_text("", encoding="utf-8")
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["split", "id", "image_sha256", "mask_sha256"])
        w.writeheader()
        w.writerows(rows)
    print("manifest:", OUT, len(rows), "rows; sha256", sha(OUT))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
