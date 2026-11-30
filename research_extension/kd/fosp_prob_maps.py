"""Run a FoSp checkpoint on a list of TRAIN images and store its smoke probability maps (teacher targets).

  python fosp_prob_maps.py --config configs/fosp_P.py --checkpoint "GLOB:experiments/FoSp_P_oof_f1_seed2077/best_mf_beta_iter_*.pth"
         --stems-file data/views/fosp_P_trainval/ImageSets/Segmentation/holdout_f1.txt
         --out-dir data/teacher_maps/fosp_oof_K3 --done-file reports/kd/maps_oof_f1.json [--skip-if-missing]

Output: one 8-bit PNG per image at the training/evaluation resolution 1080x1920, value = round(255 * p)
(quantisation error <= 0.5/255 ~ 0.002 in probability), plus <out-dir>/maps_manifest.csv with SHA-256 of every map
and of the checkpoint. Inference recipe = research_extension/compare/predictors.py:fosp (the same code the locked
evaluator used): official mmseg test pipeline (keep-ratio resize to 512 long side, ImageNet normalisation),
sigmoid at the original size, bilinear to 1080x1920.

Resume-safe (volatile rented machine): maps already listed in the manifest are skipped, the manifest is appended
and flushed after every image.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kd_common import EVAL_H, EVAL_W, ROOT, assert_not_test, sha256_file, source_of  # noqa: E402

sys.path.insert(0, str(ROOT / "research_extension" / "compare"))


def resolve(p):
    if p.startswith("GLOB:"):
        hits = sorted(ROOT.glob(p[5:]), key=lambda q: q.stat().st_mtime)
        return hits[-1] if hits else None
    q = Path(p)
    q = q if q.is_absolute() else ROOT / q
    return q if q.exists() else None


def rel(p):
    try:
        return str(Path(p).resolve().relative_to(ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(p)


def find_image(img_dir, stem):
    for ext in (".jpeg", ".jpg", ".png"):
        p = img_dir / f"{stem}{ext}"
        if p.exists():
            return p
    raise FileNotFoundError(f"{stem} not found in {img_dir}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--checkpoint", required=True, help="path or GLOB:<pattern relative to repo root>")
    ap.add_argument("--stems-file", required=True)
    ap.add_argument("--split", default="train")
    ap.add_argument("--data-dir", default=str(ROOT / "data" / "protocol_P"))
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--done-file", required=True)
    ap.add_argument("--tag", default="")
    ap.add_argument("--max-vram-gb", type=float, default=6.0)
    ap.add_argument("--skip-if-missing", action="store_true",
                    help="no checkpoint -> write a 'skipped' done-file and exit 0 (optional step)")
    a = ap.parse_args()
    assert_not_test(a.split)
    done = Path(a.done_file) if Path(a.done_file).is_absolute() else ROOT / a.done_file
    done.parent.mkdir(parents=True, exist_ok=True)
    ckpt = resolve(a.checkpoint)
    if ckpt is None:
        if a.skip_if_missing:
            done.write_text(json.dumps({"status": "skipped_no_checkpoint", "checkpoint": a.checkpoint}, indent=1))
            print("checkpoint not found -> skipped:", a.checkpoint)
            return
        sys.exit(f"checkpoint not found: {a.checkpoint}")

    from PIL import Image
    import torch
    from predictors import fosp
    if torch.cuda.is_available() and a.max_vram_gb:
        torch.cuda.set_per_process_memory_fraction(
            min(1.0, a.max_vram_gb * 2**30 / torch.cuda.get_device_properties(0).total_memory))
    stems_path = Path(a.stems_file) if Path(a.stems_file).is_absolute() else ROOT / a.stems_file
    stems = [s for s in stems_path.read_text().split() if s]
    img_dir = Path(a.data_dir) / "images" / a.split
    out = Path(a.out_dir) if Path(a.out_dir).is_absolute() else ROOT / a.out_dir
    out.mkdir(parents=True, exist_ok=True)
    man = out / "maps_manifest.csv"
    have = set()
    if man.exists():
        have = {r["stem"] for r in csv.DictReader(open(man, encoding="utf-8"))
                if (out / f"{r['stem']}.png").exists()}
    ckpt_sha = sha256_file(ckpt)
    cfg = Path(a.config) if Path(a.config).is_absolute() else ROOT / a.config
    predict, n_params = fosp(cfg, ckpt, "cuda" if torch.cuda.is_available() else "cpu")
    new_file = not man.exists()
    t0, n = time.time(), 0
    with open(man, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["stem", "source", "tag", "map_sha256", "checkpoint_sha256", "height", "width"])
        for s in stems:
            if s in have:
                continue
            # FoSp samples z = np.random.randn(...) inside its MAT generator at EVERY prediction (FOSP_main.py l.173),
            # so the same image gives slightly different maps run to run. Fix the RNG per image (same convention as
            # the R2 locked evaluation: np.random.seed(0) per image) -> maps are reproducible.
            np.random.seed(0)
            torch.manual_seed(0)
            prob = predict(find_image(img_dir, s)).numpy()
            assert prob.shape == (EVAL_H, EVAL_W) and np.isfinite(prob).all(), (s, prob.shape)
            u8 = np.clip(np.rint(prob * 255.0), 0, 255).astype(np.uint8)
            p = out / f"{s}.png"
            Image.fromarray(u8).save(p)
            w.writerow([s, source_of(s), a.tag, sha256_file(p), ckpt_sha, EVAL_H, EVAL_W])
            f.flush()
            n += 1
            if n % 100 == 0:
                print(f"{n} maps, {(time.time() - t0) / n:.2f} s/img", flush=True)
    done.write_text(json.dumps({"status": "done", "tag": a.tag, "n_requested": len(stems),
                                "n_new": n, "n_skipped_existing": len(have & set(stems)),
                                "checkpoint": rel(ckpt),
                                "checkpoint_sha256": ckpt_sha, "config": str(a.config), "teacher_params": n_params,
                                "resolution": [EVAL_H, EVAL_W], "encoding": "uint8 PNG, value=round(255*p)",
                                "rng": "np.random.seed(0) and torch.manual_seed(0) before every image",
                                "seconds": round(time.time() - t0, 1)}, indent=1))
    print("done:", done)


if __name__ == "__main__":
    main()
