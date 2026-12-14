"""Part B (separate study): build the leak-free WSDataset training set and select the 60 new VN test frames.

  python research_extension/vn/build_vnb.py --ws C:/wsd/data --sam C:/wsd/sam_masks/train --out C:/wsd/protocol_VB
         --vn-dir D:/wildfire_vn_test --new60 C:/wsd/vn_new60 --report reports/vn_b/build_summary.json

Design fixed in docs/vn_b/00_PREREG_B.md (15/12/2026 01:45) before any part-B training:
  recording key: camera id + start date/time in the file name | vlc-record stream | all `frame_N` files = ONE
    recording (their frame numbers run on across segments) | nonsmoke suffix group | otherwise the name prefix.
  60 new VN test frames (prereg 05_PREREG_KD, 14/12 21:50): 50 smoke frames from WSDataset TRAIN smoke segments
    (classification/train/smoke/<segment>), at least one non-empty box, recordings shared with VN-40 excluded,
    recordings shuffled with seed 2026, <= 2 segments per recording, 1 random frame per segment; 10 non-smoke
    frames from 10 random (seed 2026) WSDataset TEST non-smoke segments, 1 random frame each.
  B training pool: WSDataset train images whose recording is neither in ANY WSDataset test image nor among the
    60 new frames, and whose dHash is > 10 from every reference frame
    VN-40. Then every 5th frame per recording (name order), at most 300 per recording; non-smoke frames
    sampled to 20 % of the set; valid = 15 % of the recordings (seed 2026). Masks = SAM ViT-H box prompts.
Ends with a 1-epoch smoke test of train_repro.py on 2 batches (scratch output) so a broken set fails here.
"""
import argparse
import csv
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from wsdataset_leak_check import dhash, hamming  # noqa: E402

SEED = 2026
IMG = (".jpg", ".jpeg", ".png")


def rec_of(stem):
    s = stem
    m = re.search(r"camera.*", s)
    if m:
        r = m.group(0)
        if re.search(r"_\d{2}_\d{2}_\d{4}_\d{2}_\d{2}_\d{2}_\d+$", r):
            r = re.sub(r"_\d+$", "", r)
        return r
    m = re.search(r"vlc-record.*", s)
    if m:
        return m.group(0)
    if re.match(r"^(smoke_\d+(_\d+)?_)?frame_\d+$", s):
        return "frameseq"
    m = re.match(r"^non_?smoke_\d+_(.+)$", s)
    if m:
        return "ns_" + m.group(1)
    if re.match(r"^non_?smoke_\d+$", s):
        return "ns_plain"
    return "other_" + re.split(r"\d", s, 1)[0]


def strip_seg(stem):
    """'smoke_30_frame_camera_...' (test names carry the segment) -> 'frame_camera_...'."""
    return re.sub(r"^(?:non_?)?smoke_\d+(?:_\d+)?_(?=frame|smoke|nonsmoke)", "", stem)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def nonempty(lab):
    return lab.exists() and any(len(l.split()) == 5 for l in lab.read_text().splitlines())


def link(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ws", required=True)
    ap.add_argument("--sam", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--vn-dir", required=True)
    ap.add_argument("--new60", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--no-smoke-test", action="store_true")
    a = ap.parse_args()
    ws = next(p for p in Path(a.ws).rglob("classification") if p.is_dir()).parent
    det = {s: sorted(p for p in (ws / s / "images").iterdir() if p.suffix.lower() in IMG) for s in ("train", "test")}
    cls = ws / "classification"
    seg_of = {}
    for split in ("train", "test"):
        for kind in ("smoke", "nonsmoke"):
            for d in sorted((cls / split / kind).iterdir()) if (cls / split / kind).is_dir() else []:
                for f in d.iterdir():
                    seg_of[(split, kind, f.stem)] = d.name
    rep = {"seed": SEED}
    # --- recordings ---------------------------------------------------------------------------------------
    generic = ("ns_", "other_")                                    # name-only groups, not recordings
    test_recs = {r for r in (rec_of(strip_seg(p.stem)) for p in det["test"]) if not r.startswith(generic)}
    vn40 = [r for r in csv.DictReader(open(Path(a.vn_dir) / "outputs" / "vn_test_manifest.csv", encoding="utf-8-sig"))]
    vn40_stems = [Path(r["image"]).stem for r in vn40]
    vn40_recs = {rec_of(strip_seg(s)) for s in vn40_stems}
    train_recs = defaultdict(list)
    for p in det["train"]:
        train_recs[rec_of(p.stem)].append(p)
    rep["train_recordings"] = {k: len(v) for k, v in sorted(train_recs.items(), key=lambda kv: -len(kv[1]))}
    rep["test_recordings"] = sorted(test_recs)
    rep["vn40_recordings"] = sorted(vn40_recs)
    # --- 60 new VN test frames ----------------------------------------------------------------------------
    rng = random.Random(SEED)
    lab_dir = ws / "train" / "labels"
    segs_by_rec = defaultdict(lambda: defaultdict(list))
    for (split, kind, stem), seg in seg_of.items():
        if split == "train" and kind == "smoke" and nonempty(lab_dir / f"{stem}.txt"):
            segs_by_rec[rec_of(stem)][seg].append(stem)
    recs = sorted(r for r in segs_by_rec if r not in vn40_recs)
    rng.shuffle(recs)
    new_smoke = []
    for r in recs:
        for seg in rng.sample(sorted(segs_by_rec[r]), min(2, len(segs_by_rec[r]))):
            if len(new_smoke) < 50:
                new_smoke.append((r, seg, rng.choice(sorted(segs_by_rec[r][seg]))))
    ns_segs = sorted({seg for (split, kind, _), seg in seg_of.items() if split == "test" and kind == "nonsmoke"})
    new_ns = []
    for seg in rng.sample(ns_segs, min(10, len(ns_segs))):
        files = sorted(f for f in (cls / "test" / "nonsmoke" / seg).iterdir() if f.suffix.lower() in IMG)
        new_ns.append((seg, rng.choice(files)))
    out60 = Path(a.new60)
    rows60 = []
    for i, (r, seg, stem) in enumerate(new_smoke):
        src = next(p for p in det["train"] if p.stem == stem)
        dst = out60 / "images" / f"vn60_{i + 1:02d}_{seg}_{src.name}"
        link(src, dst)
        link(lab_dir / f"{stem}.txt", out60 / "labels" / f"{dst.stem}.txt")
        rows60.append({"stt": i + 1, "kind": "smoke", "split_src": "train", "segment": seg, "recording": r,
                       "image": dst.name, "source": src.name, "sha256_image": sha(dst)})
    for j, (seg, f) in enumerate(new_ns):
        dst = out60 / "images" / f"vn60_{len(rows60) + 1:02d}_{seg}_{f.name}"
        link(f, dst)
        rows60.append({"stt": len(rows60) + 1, "kind": "nonsmoke", "split_src": "test", "segment": seg,
                       "recording": rec_of(f.stem), "image": dst.name, "source": f"{seg}/{f.name}",
                       "sha256_image": sha(dst)})
    out60.mkdir(parents=True, exist_ok=True)
    with open(out60 / "vn_new60_manifest.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows60[0]))
        w.writeheader()
        w.writerows(rows60)
    rep["new60"] = {"n_smoke": len(new_smoke), "n_nonsmoke": len(new_ns),
                    "manifest_sha256": sha(out60 / "vn_new60_manifest.csv")}
    new60_recs = {r["recording"] for r in rows60 if not r["recording"].startswith(generic)}
    # --- leak-free pool -----------------------------------------------------------------------------------
    excluded = test_recs | new60_recs | vn40_recs
    pool = [p for r, ps in train_recs.items() if r not in excluded for p in ps]
    ref = list(det["test"])                                          # every WSDataset test frame
    ref += [out60 / "images" / r["image"] for r in rows60]
    ref += [Path(a.vn_dir) / "images" / r["image"] if not Path(r["image"]).is_absolute() else Path(r["image"]) for r in vn40]
    ref = [p for p in ref if p.exists()]
    H_ref = np.array([dhash(p) for p in ref], dtype=np.uint64)
    keep, near = [], 0
    for p in pool:
        if hamming(dhash(p), H_ref).min() <= 10:
            near += 1
        else:
            keep.append(p)
    rep["pool"] = {"excluded_recordings": sorted(excluded), "after_recording_filter": len(pool),
                   "removed_by_dhash_le10": near, "after_dhash": len(keep), "n_reference_frames": len(ref)}
    # --- sampling and split -------------------------------------------------------------------------------
    by_rec = defaultdict(list)
    for p in keep:
        by_rec[rec_of(p.stem)].append(p)
    smoke, ns = [], []
    for r in sorted(by_rec):
        ps = sorted(by_rec[r], key=lambda p: p.name)[::5][:300]
        for p in ps:
            (smoke if nonempty(ws / "train" / "labels" / f"{p.stem}.txt") else ns).append((r, p))
    rng2 = random.Random(SEED)
    n_ns = min(len(ns), round(len(smoke) * 0.25))       # 20 % of the final set
    ns = rng2.sample(ns, n_ns) if n_ns < len(ns) else ns
    allr = sorted({r for r, _ in smoke + ns})
    rng2.shuffle(allr)
    smoke_recs = [r for r in allr if any(rr == r for rr, _ in smoke)]
    n_val = max(1, round(0.15 * len(allr)))
    val_recs = set(smoke_recs[:max(1, round(0.15 * len(smoke_recs)))])   # non-smoke-only groups stay in train
    out = Path(a.out)
    rows = []
    for r, p in smoke + ns:
        split = "valid" if r in val_recs else "train"
        link(p, out / "images" / split / p.name)
        m = Path(a.sam) / f"{p.stem}.png"
        if not m.exists():
            sys.exit(f"missing SAM mask {m}")
        link(m, out / "sam_masks" / split / m.name)
        rows.append({"split": split, "recording": r, "file": p.name, "smoke": int((r, p) in smoke),
                     "sha256": sha(p)})
    man = out / "manifest.csv"
    with open(man, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    cnt = defaultdict(int)
    for r in rows:
        cnt[f"{r['split']}_{'smoke' if r['smoke'] else 'nonsmoke'}"] += 1
    rep["set"] = {**cnt, "recordings_train": len({r["recording"] for r in rows if r["split"] == "train"}),
                  "recordings_valid": sorted(val_recs), "manifest_sha256": sha(man), "n_val_target": n_val}
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    Path(a.report).write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    shutil.copy2(out60 / "vn_new60_manifest.csv", Path(a.report).parent / "vn_new60_manifest.csv")
    print(json.dumps({k: v for k, v in rep.items() if k not in ("train_recordings",)}, indent=1, ensure_ascii=False)[:4000])
    if cnt["train_smoke"] < int(os.environ.get("VNB_MIN_SMOKE", 300)):
        sys.exit(f"too few training smoke frames after leak filtering ({cnt['train_smoke']}): stop part B")
    if not a.no_smoke_test:
        py = sys.executable
        cmd = [py, str(ROOT / "research_extension" / "repro" / "train_repro.py"), "--exp", "VNB_smoketest",
               "--protocol", "P", "--data-dir", str(out), "--manifest", str(man), "--model-size", "s",
               "--init-imagenet", str(ROOT / "checkpoints" / "pidnet_imagenet_converted" / "PIDNet_S_ImageNet_official_keys.pt"),
               "--epochs", "1", "--max-train-batches", "2", "--max-val-batches", "2", "--micro-batch", "4",
               "--num-workers", "0", "--val-num-workers", "0", "--max-vram-gb", "7", "--out-root", str(out.parent / "smoke_runs")]
        r = subprocess.run(cmd, cwd=str(ROOT))
        if r.returncode != 0:
            sys.exit("train_repro smoke test failed")
    (Path(a.report).parent / "build.done.json").write_text(json.dumps({"status": "done"}), encoding="utf-8")


if __name__ == "__main__":
    main()
