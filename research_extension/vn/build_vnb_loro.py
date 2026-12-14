"""Part B, leave-one-recording-out (LORO) build — replaces build_vnb.py (see docs/vn_b/00_PREREG_B.md, 15/12 03:20).

WSDataset has only four source recordings with smoke in its train split (camera_16preset_2_08-15-2022-11h19m40s,
camera_4_12_07_2022_15_03_00, the `frame_N` sequence, vlc-record-2024-01-21-15h05m23s) and the first three also
hold every smoke frame of its test split, i.e. all of VN-40. A single leak-free training set therefore does not
exist. LORO: one fold per VN-40 recording R; fold R trains on the train frames of the OTHER recordings and is
scored only on the VN-40 frames of R.

  python research_extension/vn/build_vnb_loro.py --ws C:/wsd/data --sam C:/wsd/sam_masks/train
         --root C:/wsd/vnb_loro --vn-dir D:/wildfire_vn_test --report reports/vn_b/loro_build_summary.json

Per fold R: candidate frames = WSDataset train frames whose recording != R, minus every frame with dHash <= 10 to
any WSDataset test frame of R or any VN-40 frame of R; every 5th frame per recording (name order), at most 300 per
recording; non-smoke frames (empty label) sampled to 20 % of the set; valid = 15 % of the smoke SEGMENTS
(classification folders; seed 2026) — valid only picks the checkpoint, never scores. Masks = SAM ViT-H box prompts.
Ends with a 1-epoch, 2-batch smoke test of train_repro.py on the first fold.
"""
import argparse
import csv
import json
import os
import random
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from build_vnb import IMG, link, nonempty, rec_of, sha, strip_seg  # noqa: E402
from wsdataset_leak_check import dhash, hamming  # noqa: E402

SEED = 2026
FOLDS = {"cam16": "camera_16preset_2_08-15-2022-11h19m40s", "cam4": "camera_4_12_07_2022_15_03_00",
         "frameseq": "frameseq"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ws", required=True)
    ap.add_argument("--sam", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--vn-dir", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--no-smoke-test", action="store_true")
    a = ap.parse_args()
    ws = next(p for p in Path(a.ws).rglob("classification") if p.is_dir()).parent
    train = sorted(p for p in (ws / "train" / "images").iterdir() if p.suffix.lower() in IMG)
    test = sorted(p for p in (ws / "test" / "images").iterdir() if p.suffix.lower() in IMG)
    seg_of = {}
    for d in sorted((ws / "classification" / "train" / "smoke").iterdir()):
        for f in d.iterdir():
            seg_of[f.stem] = d.name
    vn = list(csv.DictReader(open(Path(a.vn_dir) / "outputs" / "vn_test_manifest.csv", encoding="utf-8-sig")))
    vn_by_rec = defaultdict(list)
    for r in vn:
        p = Path(a.vn_dir) / r["image"]
        vn_by_rec[rec_of(strip_seg(p.stem))].append(p)
    test_by_rec = defaultdict(list)
    for p in test:
        test_by_rec[rec_of(strip_seg(p.stem))].append(p)
    print("hashing", len(train), "train frames", flush=True)
    H = {p: dhash(p) for p in train}
    rep = {"seed": SEED, "vn40_frames_per_fold": {k: len(vn_by_rec[v]) for k, v in FOLDS.items()},
           "vn40_unassigned": sorted(str(p.name) for r, ps in vn_by_rec.items() if r not in FOLDS.values() for p in ps),
           "folds": {}}
    labels = ws / "train" / "labels"
    for fold, R in FOLDS.items():
        ref = np.array([dhash(p) for p in test_by_rec[R] + vn_by_rec[R] if p.exists()], dtype=np.uint64)
        by_rec, near = defaultdict(list), 0
        for p in train:
            r = rec_of(p.stem)
            if r == R:
                continue
            if len(ref) and hamming(H[p], ref).min() <= 10:
                near += 1
                continue
            by_rec[r].append(p)
        smoke, ns = [], []
        for r in sorted(by_rec):
            for p in sorted(by_rec[r], key=lambda q: q.name)[::5][:300]:
                (smoke if nonempty(labels / f"{p.stem}.txt") else ns).append(p)
        rng = random.Random(SEED)
        n_ns = min(len(ns), round(len(smoke) * 0.25))
        ns = rng.sample(ns, n_ns) if n_ns < len(ns) else ns
        segs = sorted({seg_of.get(p.stem, "seg_" + rec_of(p.stem)) for p in smoke})
        rng.shuffle(segs)
        val_segs = set(segs[:max(1, round(0.15 * len(segs)))])
        out = Path(a.root) / f"fold_{fold}"
        rows = []
        for p in smoke + ns:
            is_s = p in smoke
            split = "valid" if is_s and seg_of.get(p.stem, "seg_" + rec_of(p.stem)) in val_segs else "train"
            link(p, out / "images" / split / p.name)
            m = Path(a.sam) / f"{p.stem}.png"
            if not m.exists():
                sys.exit(f"missing SAM mask {m}")
            link(m, out / "sam_masks" / split / m.name)
            rows.append({"split": split, "recording": rec_of(p.stem), "segment": seg_of.get(p.stem, ""),
                         "file": p.name, "smoke": int(is_s), "sha256": sha(p)})
        man = out / "manifest.csv"
        with open(man, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        cnt = defaultdict(int)
        for r in rows:
            cnt[f"{r['split']}_{'smoke' if r['smoke'] else 'nonsmoke'}"] += 1
        rep["folds"][fold] = {"held_out_recording": R, "removed_by_dhash_le10": near, **cnt,
                              "train_recordings": sorted({r["recording"] for r in rows if r["smoke"]}),
                              "valid_segments": sorted(val_segs), "manifest_sha256": sha(man)}
        print(fold, json.dumps(rep["folds"][fold]), flush=True)
        if cnt["train_smoke"] < int(os.environ.get("VNB_MIN_SMOKE", 200)):
            sys.exit(f"fold {fold}: too few training smoke frames ({cnt['train_smoke']})")
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    Path(a.report).write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    if not a.no_smoke_test:
        f0 = Path(a.root) / f"fold_{next(iter(FOLDS))}"
        cmd = [sys.executable, str(ROOT / "research_extension" / "repro" / "train_repro.py"), "--exp", "VNB_smoketest",
               "--protocol", "P", "--data-dir", str(f0), "--manifest", str(f0 / "manifest.csv"), "--model-size", "s",
               "--init-imagenet", str(ROOT / "checkpoints" / "pidnet_imagenet_converted" / "PIDNet_S_ImageNet_official_keys.pt"),
               "--epochs", "1", "--max-train-batches", "2", "--max-val-batches", "2", "--micro-batch", "4",
               "--num-workers", "0", "--val-num-workers", "0", "--max-vram-gb", "7",
               "--out-root", str(Path(a.root) / "smoke_runs")]
        if subprocess.run(cmd, cwd=str(ROOT)).returncode != 0:
            sys.exit("train_repro smoke test failed")
    (Path(a.report).parent / "loro_build.done.json").write_text(json.dumps({"status": "done"}), encoding="utf-8")


if __name__ == "__main__":
    main()
