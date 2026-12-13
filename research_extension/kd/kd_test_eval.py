"""CONFIRMATORY test of the KD study: A4b (3 seeds) vs A0 (3 seeds) on the 80 manual-mask test images (prereg B10).

  python kd_test_eval.py            (refuses unless reports/kd/APPROVE_TEST_EVAL exists, written by the student himself)

Rules (fixed in docs/kd_ab/05_PREREG_KD.md before any test number was seen):
  * checkpoints: <exp>_miou.pt (best valid mIoU) of A0 / A4b, seeds 42, 7, 2026; nothing else is scored on test;
  * per image: IoU / precision / recall at threshold 0.5 vs the manual mask, averaged over the 3 seeds of each arm;
  * A4b - A0: paired bootstrap 95 % CI (10 000 image resamples, seed 0) + two-sided Wilcoxon signed-rank, alpha 0.05;
    video-cluster bootstrap CI added as robustness (Boreal test frames share videos with train);
  * descriptive only: AIFM / BFF and smoke size (<1 %, 1-10 %, >10 %).
  * EXPLORATORY (amendment 12/12/2026): arm A5 (A4b + Tversky) is scored in the same single run if and only if all
    3 of its checkpoints exist; A5 - A0 and A5 - A4b use the same statistics, are labelled exploratory and do not
    change the confirmatory A4b - A0 result. A5 missing -> the run is exactly the original one.
  * EXPLORATORY control (amendment 13/12/2026): arm AT (A0 + the same Tversky term, no KD) follows the same rule
    (all 3 checkpoints or not scored); contrasts AT - A0 and A5 - AT, labelled exploratory.
Runs ONCE: refuses if the result file exists. Per-image values stay in memory; only aggregates are written.
"""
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
sys.path.insert(0, str(ROOT / "research_extension" / "repro"))
from kd_common import group_of, source_of, stem_of  # noqa: E402
from kd_stats import cluster_bootstrap_ci, paired_bootstrap_ci, size_bucket, wilcoxon_signed_rank  # noqa: E402

SEEDS = (42, 7, 2026)
CONFIRMATORY = ("A0", "A4b")
EXPLORATORY = ("A5", "AT")   # each scored only when all 3 of its seeds exist (rule fixed before the test run)
METRICS = ("iou", "precision", "recall")
OUT = ROOT / "reports" / "test_results" / "kd_A4b_vs_A0.json"
APPROVE = ROOT / "reports" / "kd" / "APPROVE_TEST_EVAL"
CODE = [HERE / "kd_test_eval.py", HERE / "kd_stats.py", ROOT / "research_extension" / "eval" / "evaluator_core.py"]


def ckpt(arm, seed):
    exp = f"{arm}_mb4_P_pidnet_s_seed{seed}"
    return ROOT / "experiments" / exp / "checkpoints" / f"{exp}_miou.pt"


@torch.no_grad()
def main():
    from common import git_commit, sha256_file
    from evaluator_core import build_model, chdir_repo, make_dataset, per_image_metrics
    if OUT.exists():
        sys.exit(f"already evaluated: {OUT} (the test set is scored once)")
    if not APPROVE.exists():
        sys.exit(f"not approved: create {APPROVE} yourself after reading the valid report")
    ARMS = CONFIRMATORY + tuple(a for a in EXPLORATORY if all(ckpt(a, s).exists() for s in SEEDS))
    missing = [str(ckpt(a, s)) for a in ARMS for s in SEEDS if not ckpt(a, s).exists()]
    if missing:
        sys.exit("missing checkpoints:\n" + "\n".join(missing))
    lock = {"checkpoints": {f"{a}_s{s}": sha256_file(ckpt(a, s)) for a in ARMS for s in SEEDS},
            "code": {p.name: sha256_file(p) for p in CODE}, "approval": APPROVE.read_text(encoding="utf-8").strip(),
            "arms_scored": list(ARMS)}
    data_dir = str((ROOT / "data" / "protocol_P").resolve())
    chdir_repo()
    ds, _ = make_dataset(data_dir, "test", manual_masks=True)
    stems = [stem_of(f) for f in ds.img_list]
    gts = []
    rows = {a: [] for a in ARMS}
    for a in ARMS:
        for s in SEEDS:
            fm = build_model("s", str(ckpt(a, s)), "cuda")
            per = []
            for i in range(len(ds)):
                b = ds[i]
                img = b["img"].unsqueeze(0).cuda()
                o = fm.model(img)
                o = o[1] if isinstance(o, (list, tuple)) else o
                o = torch.nn.functional.interpolate(o, size=img.shape[-2:], mode="bilinear", align_corners=True)
                gt = (b["mask"][0] > 0.5).numpy()
                if len(gts) < len(ds):
                    gts.append(float(gt.mean()))
                per.append(per_image_metrics((torch.sigmoid(o) > 0.5)[0, 0].cpu().numpy(), gt))
            rows[a].append(per)
            del fm
            torch.cuda.empty_cache()
    mean = {a: {k: np.mean([[r[k] for r in per] for per in rows[a]], axis=0) for k in METRICS} for a in ARMS}
    per_seed = {a: {f"seed{s}": {k: float(np.mean([r[k] for r in per])) for k in METRICS}
                    for s, per in zip(SEEDS, rows[a])} for a in ARMS}
    groups = [group_of(s) for s in stems]
    res = {"lock": lock, "project_commit": git_commit(ROOT), "evaluated": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n_images": len(ds), "threshold": 0.5, "per_seed_means": per_seed,
           "arm_means": {a: {k: float(mean[a][k].mean()) for k in METRICS} for a in ARMS},
           "A4b_minus_A0": {}, "exploratory": {}, "descriptive": {}}

    def contrast(a, b):
        return {k: {"paired_bootstrap": paired_bootstrap_ci(mean[a][k], mean[b][k]),
                    "wilcoxon": wilcoxon_signed_rank(mean[a][k], mean[b][k]),
                    "video_cluster_bootstrap": cluster_bootstrap_ci(mean[a][k], mean[b][k], groups)} for k in METRICS}
    res["A4b_minus_A0"] = contrast("A4b", "A0")
    if "A5" in ARMS or "AT" in ARMS:
        res["exploratory"] = {"note": "arm A5 (A4b + Tversky) added 12/12/2026 and control AT (A0 + Tversky) added "
                                      "13/12/2026, both after valid results; not confirmatory, no multiplicity correction"}
    if "A5" in ARMS:
        res["exploratory"].update(A5_minus_A0=contrast("A5", "A0"), A5_minus_A4b=contrast("A5", "A4b"))
    if "AT" in ARMS:
        res["exploratory"]["AT_minus_A0"] = contrast("AT", "A0")
        if "A5" in ARMS:
            res["exploratory"]["A5_minus_AT"] = contrast("A5", "AT")
    for name, keyf in (("source", lambda i: source_of(stems[i])), ("size", lambda i: size_bucket(gts[i]))):
        g = {}
        for i in range(len(ds)):
            g.setdefault(keyf(i), []).append(i)
        res["descriptive"][f"by_{name}"] = {
            grp: {"n": len(ix), **{f"{a}_{k}": float(mean[a][k][ix].mean()) for a in ARMS for k in METRICS}}
            for grp, ix in sorted(g.items())}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
