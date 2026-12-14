"""Leak check of WSDataset (Kaggle gloryvu/wildfire-smoke-detection) before any use for training (part B).

  python research_extension/vn/wsdataset_leak_check.py --root C:/wsd/data --out reports/analysis/wsdataset_leak_check.json

Per split: images, label files, non-empty labels, segments (smoke_NN / nonsmoke_NN prefix) and source recordings
(camera id + start date/time in the file name; names without one fall back to the segment). Reports recordings and
segment ids shared between splits, the recordings of the 10 VN-40 sequences, and near-duplicates by a 64-bit
difference hash (dHash) between every test frame and every train frame (Hamming distance).
"""
import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

VN40 = ("smoke_01", "smoke_02", "smoke_08", "smoke_14_1", "smoke_30", "smoke_45", "smoke_60", "smoke_65", "smoke_66",
        "smoke_67")
IMG = (".jpg", ".jpeg", ".png")


def segment_of(stem):
    m = re.match(r"^((?:non_?)?smoke_\d+(?:_\d+)?)(?=_|$)", stem)
    if m and re.match(r"^(?:non_?)?smoke_\d+_\d+_", stem) and not re.match(r"^(?:non_?)?smoke_\d+_\d+_frame", stem):
        return re.match(r"^((?:non_?)?smoke_\d+)", stem).group(1)
    return m.group(1) if m else stem.split("_frame")[0]


def recording_of(stem):
    m = re.search(r"camera.*", stem)
    if not m:
        return None
    rec = m.group(0)
    if re.search(r"\d{4}_\d{2}_\d{2}_\d+$", rec) or re.search(r"_\d{2}_\d{2}_\d{4}_\d{2}_\d{2}_\d{2}_\d+$", rec):
        rec = re.sub(r"_\d+$", "", rec)
    return rec


def dhash(path):
    im = Image.open(path)
    im.draft("L", (160, 90))
    a = np.asarray(im.convert("L").resize((9, 8), Image.BILINEAR), dtype=np.int16)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    return int(np.packbits(bits).view(">u8")[0])


POP = np.array([bin(i).count("1") for i in range(256)], np.uint8)


def hamming(a, B):
    x = np.bitwise_xor(B, np.uint64(a)).view(np.uint8).reshape(len(B), 8)
    return POP[x].sum(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    root = Path(a.root)
    files = defaultdict(list)          # split -> [(stem, path)]
    labels = defaultdict(dict)         # split -> stem -> nonempty
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        parts = [x.lower() for x in p.parts]
        split = next((s for s in ("train", "valid", "val", "test") if s in parts), None)
        if split is None:
            continue
        if p.suffix.lower() in IMG and "images" in parts:
            files[split].append((p.stem, p))
        elif p.suffix.lower() == ".txt" and "labels" in parts:
            labels[split][p.stem] = p.stat().st_size > 0
    res = {"root": str(root), "splits": {}}
    seg_split, rec_split = defaultdict(set), defaultdict(set)
    seg_rec = {}
    for split, lst in files.items():
        segs, recs = Counter(), Counter()
        no_rec = 0
        for stem, _ in lst:
            s = segment_of(stem)
            r = recording_of(stem)
            segs[s] += 1
            if r is None:
                no_rec += 1
                r = "seg:" + s
            recs[r] += 1
            seg_split[s].add(split)
            rec_split[r].add(split)
            seg_rec.setdefault((split, s), set()).add(r)
        res["splits"][split] = {
            "images": len(lst), "label_files": len(labels[split]),
            "nonempty_labels": int(sum(labels[split].values())),
            "segments_smoke": sum(1 for s in segs if not s.startswith("non")),
            "segments_nonsmoke": sum(1 for s in segs if s.startswith("non")),
            "recordings": len(recs), "images_without_camera_in_name": no_rec,
            "frames_per_recording": dict(sorted(recs.items()))}
    res["segment_ids_in_several_splits"] = sorted(s for s, v in seg_split.items() if len(v) > 1)
    res["recordings_in_several_splits"] = {r: sorted(v) for r, v in rec_split.items() if len(v) > 1}
    res["vn40_sequences"] = {s: {"recordings_in_test": sorted(seg_rec.get(("test", s), [])),
                                 "segment_id_in_splits": sorted(seg_split.get(s, [])),
                                 "recording_also_in": sorted({sp for r in seg_rec.get(("test", s), [])
                                                              for sp in rec_split[r]} - {"test"})}
                             for s in VN40}
    # near-duplicates test vs train by dHash
    tr = files.get("train", [])
    te = files.get("test", [])
    if tr and te:
        H_tr = np.array([dhash(p) for _, p in tr], dtype=np.uint64)
        per_seg = defaultdict(lambda: [65, None])
        counts = Counter()
        for stem, p in te:
            d = hamming(dhash(p), H_tr)
            j = int(d.argmin())
            for t in (0, 4, 8):
                counts[f"test_frames_with_train_neighbour_le{t}"] += int(d.min() <= t)
            s = segment_of(stem)
            if d[j] < per_seg[s][0]:
                per_seg[s] = [int(d[j]), tr[j][0]]
        res["dhash"] = {"n_train": len(tr), "n_test": len(te), **counts,
                        "min_distance_per_test_segment": {s: {"min_hamming": v[0], "nearest_train_frame": v[1]}
                                                          for s, v in sorted(per_seg.items())}}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    short = {k: v for k, v in res.items() if k != "splits"}
    short["splits"] = {k: {kk: vv for kk, vv in v.items() if kk != "frames_per_recording"} for k, v in res["splits"].items()}
    print(json.dumps(short, indent=1, ensure_ascii=False)[:6000])


if __name__ == "__main__":
    main()
