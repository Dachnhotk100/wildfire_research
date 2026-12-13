"""VALIDATION-set report for the KD students (A0 / A2 / A3 / A4b ...). Never reads the test split.

  python kd_val_report.py --out reports/kd/val_report_s42.json [--allow-partial] [--max-images N]

For every finished run experiments/<arm>_mb4_P_pidnet_s_seed<seed>/checkpoints/<exp>_miou.pt (checkpoint chosen by
valid mIoU, prereg B5) the valid split (701 images) is scored per image at threshold 0.5 with the same forward /
upsampling as research_extension/eval/evaluator_core.evaluate_model. Per-image rows are cached in
reports/kd/val_per_image/<exp>.csv (keyed by checkpoint SHA-256) so the final report does not recompute them.

Reported (descriptive only, prereg B10: comparisons between arms are made on valid with 1 seed, no significance claim):
  * per run: mean IoU / precision / recall / F1, by source (AIFM / BFF) and by smoke size;
  * seed 42: A2, A3, A4b minus A0 with paired-bootstrap and video-cluster-bootstrap 95 % CI;
  * if all 3 seeds of A0 and A4b exist: per-image seed mean, A4b - A0 with both CIs and Wilcoxon p (valid only).
CAVEAT written into the output: valid ground truth = SAM pseudo-labels (680 of 701 images have a SAM mask; the rest
are empty). Smoke that SAM missed counts as a false positive here, so valid under-rates exactly what KD tries to add.
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "research_extension" / "eval"))
from kd_common import group_of, source_of, stem_of  # noqa: E402
from kd_stats import cluster_bootstrap_ci, paired_bootstrap_ci, size_bucket, wilcoxon_signed_rank  # noqa: E402

ARMS = ("A0", "A2", "A3", "A4b", "A4a", "A5", "AT")   # A5 = A4b + Tversky (exploratory, 12/12); AT = A0 + Tversky (13/12)
SEEDS = (42, 7, 2026)
METRICS = ("iou", "precision", "recall", "f1")


def exp_name(arm, seed):
    return f"{arm}_mb4_P_pidnet_s_seed{seed}"


def ckpt_of(exp):
    return ROOT / "experiments" / exp / "checkpoints" / f"{exp}_miou.pt"


def finished(exp):
    return (ROOT / "experiments" / exp / "summary.json").exists() and ckpt_of(exp).exists()


@torch.no_grad()
def score_run(exp, ds, device, max_images):
    from common import sha256_file
    from evaluator_core import build_model, per_image_metrics
    ck = ckpt_of(exp)
    sha = sha256_file(ck)
    cache = ROOT / "reports" / "kd" / "val_per_image" / f"{exp}.csv"
    if cache.exists() and not max_images:
        rows = list(csv.DictReader(cache.open(encoding="utf-8")))
        if rows and rows[0].get("ckpt_sha256") == sha and len(rows) == len(ds):
            return [{**r, **{k: float(r[k]) for k in (*METRICS, "gt_frac")}} for r in rows], sha
    fm = build_model("s", str(ck), device)
    rows = []
    n = min(len(ds), max_images) if max_images else len(ds)
    for i in range(n):
        b = ds[i]
        img = b["img"].unsqueeze(0).to(device)
        out = fm.model(img)
        logit = out[1] if isinstance(out, (list, tuple)) else out
        logit = torch.nn.functional.interpolate(logit, size=img.shape[-2:], mode="bilinear", align_corners=True)
        pred = (torch.sigmoid(logit) > 0.5)[0, 0].cpu().numpy()
        gt = (b["mask"][0] > 0.5).numpy()
        stem = stem_of(ds.img_list[i])
        m = per_image_metrics(pred, gt)
        rows.append({"stem": stem, "source": source_of(stem), "group": group_of(stem),
                     "gt_frac": float(gt.mean()), "ckpt_sha256": sha, **{k: m[k] for k in METRICS}})
    del fm
    torch.cuda.empty_cache()
    if not max_images:
        cache.parent.mkdir(parents=True, exist_ok=True)
        with cache.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    return rows, sha


def breakdown(rows):
    out = {"all": dict({k: float(np.mean([r[k] for r in rows])) for k in METRICS}, n=len(rows))}
    for key, fn in (("source", lambda r: r["source"]), ("size", lambda r: size_bucket(r["gt_frac"]))):
        groups = {}
        for r in rows:
            groups.setdefault(fn(r), []).append(r)
        out[f"by_{key}"] = {g: dict({k: float(np.mean([r[k] for r in rs])) for k in METRICS}, n=len(rs))
                            for g, rs in sorted(groups.items())}
    return out


def compare(rows_a, rows_b, with_wilcoxon=False):
    assert [r["stem"] for r in rows_a] == [r["stem"] for r in rows_b]
    groups = [r["group"] for r in rows_a]
    res = {}
    for k in METRICS:
        a = [r[k] for r in rows_a]
        b = [r[k] for r in rows_b]
        res[k] = {"paired_bootstrap": paired_bootstrap_ci(a, b), "video_cluster_bootstrap": cluster_bootstrap_ci(a, b, groups)}
        if with_wilcoxon:
            res[k]["wilcoxon"] = wilcoxon_signed_rank(a, b)
    return res


def seed_mean(runs):
    base = runs[0]
    return [{**base[i], **{k: float(np.mean([r[i][k] for r in runs])) for k in METRICS}} for i in range(len(base))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--done-file", default="")
    ap.add_argument("--data-dir", default=str(ROOT / "data" / "protocol_P"))
    ap.add_argument("--allow-partial", action="store_true", help="report whatever runs have finished")
    ap.add_argument("--max-images", type=int, default=0, help="smoke test only (no cache, no done file)")
    ap.add_argument("--device", default="cuda")
    a = ap.parse_args()
    out_path = (ROOT / a.out).resolve()
    sys.path.insert(0, str(ROOT / "research_extension" / "repro"))
    from common import assert_not_test, git_commit
    from evaluator_core import chdir_repo, make_dataset
    assert_not_test("valid")
    data_dir = str(Path(a.data_dir).resolve())
    chdir_repo()
    ds, _ = make_dataset(data_dir, "valid", manual_masks=False)
    assert ds.mode == "valid"
    runs, shas = {}, {}
    for arm in ARMS:
        for seed in SEEDS:
            exp = exp_name(arm, seed)
            if finished(exp):
                t0 = time.time()
                runs[(arm, seed)], shas[exp] = score_run(exp, ds, a.device, a.max_images)
                print(f"{exp}: {len(runs[(arm, seed)])} images, {time.time() - t0:.0f}s", flush=True)
    if ("A0", 42) not in runs:
        sys.exit("A0 seed 42 not finished: nothing to compare against")
    if not a.allow_partial and not all((arm, s) in runs for arm in ("A0", "A4b") for s in SEEDS):
        sys.exit("not all A0 / A4b seeds finished (use --allow-partial for an interim report)")
    rep = {"created": time.strftime("%Y-%m-%dT%H:%M:%S"), "project_commit": git_commit(ROOT), "split": "valid",
           "n_images": len(next(iter(runs.values()))), "threshold": 0.5, "checkpoint_rule": "<exp>_miou.pt (best valid mIoU)",
           "checkpoint_sha256": shas,
           "caveat": "valid ground truth = SAM pseudo-labels; smoke missed by SAM counts as false positive. "
                     "Descriptive only (prereg B10); the confirmatory A4 vs A0 test is on the locked test set.",
           "best_val_iou_training_log": {}, "per_run": {}, "seed42_vs_A0": {}, "A4b_vs_A0_3seed": None,
           "A5_vs_A0_3seed": None, "A5_vs_A4b_3seed": None, "AT_vs_A0_3seed": None, "A5_vs_AT_3seed": None}
    for (arm, seed), rows in runs.items():
        exp = exp_name(arm, seed)
        s = json.loads((ROOT / "experiments" / exp / "summary.json").read_text(encoding="utf-8"))
        rep["best_val_iou_training_log"][exp] = s.get("best_val_iou")
        rep["per_run"][exp] = breakdown(rows)
    for arm in ARMS[1:]:
        if (arm, 42) in runs:
            rep["seed42_vs_A0"][f"{arm}-A0"] = compare(runs[(arm, 42)], runs[("A0", 42)])
    if all((arm, s) in runs for arm in ("A0", "A4b") for s in SEEDS):
        a4 = seed_mean([runs[("A4b", s)] for s in SEEDS])
        a0 = seed_mean([runs[("A0", s)] for s in SEEDS])
        rep["A4b_vs_A0_3seed"] = {"A4b": breakdown(a4), "A0": breakdown(a0),
                                  "A4b-A0": compare(a4, a0, with_wilcoxon=True)}
    if all((arm, s) in runs for arm in ("A0", "A4b", "A5") for s in SEEDS):   # exploratory arm A5
        a5 = seed_mean([runs[("A5", s)] for s in SEEDS])
        a4 = seed_mean([runs[("A4b", s)] for s in SEEDS])
        a0 = seed_mean([runs[("A0", s)] for s in SEEDS])
        rep["A5_vs_A0_3seed"] = {"A5": breakdown(a5), "A5-A0": compare(a5, a0, with_wilcoxon=True)}
        rep["A5_vs_A4b_3seed"] = {"A5-A4b": compare(a5, a4, with_wilcoxon=True)}
    if all((arm, s) in runs for arm in ("A0", "AT") for s in SEEDS):   # exploratory control AT (amendment 13/12)
        at = seed_mean([runs[("AT", s)] for s in SEEDS])
        a0 = seed_mean([runs[("A0", s)] for s in SEEDS])
        rep["AT_vs_A0_3seed"] = {"AT": breakdown(at), "AT-A0": compare(at, a0, with_wilcoxon=True)}
        if all(("A5", s) in runs for s in SEEDS):
            a5 = seed_mean([runs[("A5", s)] for s in SEEDS])
            rep["A5_vs_AT_3seed"] = {"A5-AT": compare(a5, at, with_wilcoxon=True)}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    out_path.with_suffix(".md").write_text(to_markdown(rep), encoding="utf-8")
    print(to_markdown(rep))
    if a.done_file and not a.max_images:
        (ROOT / a.done_file).write_text(json.dumps({"report": str(out_path), "runs": sorted(shas)}), encoding="utf-8")


def to_markdown(rep):
    L = [f"# KD students on VALID ({rep['n_images']} images), {rep['created']}", "", f"> {rep['caveat']}", "",
         "| run | IoU | precision | recall | F1 | IoU AIFM | IoU BFF | IoU small | IoU medium | IoU large | best val mIoU (log) |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for exp, b in rep["per_run"].items():
        src, sz = b["by_source"], b["by_size"]
        g = lambda d, k: f"{d[k]['iou']:.4f}" if k in d else "-"  # noqa: E731
        L.append(f"| {exp} | {b['all']['iou']:.4f} | {b['all']['precision']:.4f} | {b['all']['recall']:.4f} | "
                 f"{b['all']['f1']:.4f} | {g(src, 'AIFM')} | {g(src, 'BFF')} | {g(sz, 'small')} | {g(sz, 'medium')} | "
                 f"{g(sz, 'large')} | {rep['best_val_iou_training_log'][exp]} |")
    L += ["", "## Seed 42, arm minus A0 (mean difference, 95% CI: image bootstrap / video-cluster bootstrap)", "",
          "| comparison | metric | diff | CI image | CI video |", "|---|---|---|---|---|"]
    for name, c in rep["seed42_vs_A0"].items():
        for k, v in c.items():
            pb, cb = v["paired_bootstrap"], v["video_cluster_bootstrap"]
            L.append(f"| {name} | {k} | {pb['mean_diff']:+.4f} | [{pb['ci95'][0]:+.4f}, {pb['ci95'][1]:+.4f}] | "
                     f"[{cb['ci95'][0]:+.4f}, {cb['ci95'][1]:+.4f}] |")
    blocks = [("A4b_vs_A0_3seed", "A4b-A0", "A4b vs A0"),
              ("A5_vs_A0_3seed", "A5-A0", "A5 vs A0 (exploratory)"),
              ("A5_vs_A4b_3seed", "A5-A4b", "A5 vs A4b (exploratory)"),
              ("AT_vs_A0_3seed", "AT-A0", "AT vs A0 (exploratory control: Tversky only)"),
              ("A5_vs_AT_3seed", "A5-AT", "A5 vs AT (exploratory: what KD adds on top of Tversky)")]
    for key, diff, title in blocks:
        if not rep.get(key):
            continue
        L += ["", f"## {title}, mean of 3 seeds per image (valid, descriptive)", "",
              "| metric | diff | CI image | CI video | Wilcoxon p |", "|---|---|---|---|---|"]
        for k, v in rep[key][diff].items():
            pb, cb = v["paired_bootstrap"], v["video_cluster_bootstrap"]
            L.append(f"| {k} | {pb['mean_diff']:+.4f} | [{pb['ci95'][0]:+.4f}, {pb['ci95'][1]:+.4f}] | "
                     f"[{cb['ci95'][0]:+.4f}, {cb['ci95'][1]:+.4f}] | {v['wilcoxon']['p_value']:.4g} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
