"""Paired statistics for the KD study (rules fixed in docs/kd_ab/05_PREREG_KD.md, B10).

Pure numpy (scipy is used only to cross-check in the unit test), so the same code runs in every env.
  paired_bootstrap_ci(a, b)      95% CI of mean(a - b), resampling images with replacement (10 000 draws, seed 0)
  cluster_bootstrap_ci(a, b, g)  same, but resampling whole recording units (camera sequence / UAV video):
                                 frames of one video are near-duplicates, so this is the honest robustness check
  wilcoxon_signed_rank(a, b)     two-sided p-value, normal approximation with tie + continuity correction,
                                 zero differences dropped (Wilcoxon's original convention, = scipy zero_method='wilcox')
  size_bucket(frac)              'empty' | 'small' (<1 %) | 'medium' (1-10 %) | 'large' (>10 %) of image area
"""
import math

import numpy as np

N_BOOT, BOOT_SEED = 10_000, 0


def paired_bootstrap_ci(a, b, n_boot=N_BOOT, seed=BOOT_SEED, alpha=0.05):
    d = np.asarray(a, float) - np.asarray(b, float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    means = d[idx].mean(axis=1)
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return {"mean_diff": float(d.mean()), "ci95": [float(lo), float(hi)], "n": int(len(d)), "n_boot": n_boot}


def cluster_bootstrap_ci(a, b, groups, n_boot=N_BOOT, seed=BOOT_SEED, alpha=0.05):
    d = np.asarray(a, float) - np.asarray(b, float)
    groups = np.asarray(groups)
    uniq = np.unique(groups)
    sums = np.array([d[groups == g].sum() for g in uniq])
    counts = np.array([(groups == g).sum() for g in uniq])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(uniq), size=(n_boot, len(uniq)))
    means = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return {"mean_diff": float(d.mean()), "ci95": [float(lo), float(hi)], "n_groups": int(len(uniq)),
            "n_boot": n_boot}


def _rank_avg(x):
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty(len(x), float)
    xs = x[order]
    i = 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[j + 1] == xs[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def wilcoxon_signed_rank(a, b):
    d = np.asarray(a, float) - np.asarray(b, float)
    d = d[d != 0]
    n = len(d)
    if n == 0:
        return {"p_value": 1.0, "n_nonzero": 0, "statistic": 0.0}
    r = _rank_avg(np.abs(d))
    w_plus = r[d > 0].sum()
    w_minus = r[d < 0].sum()
    t = min(w_plus, w_minus)
    mean = n * (n + 1) / 4
    _, cnt = np.unique(np.abs(d), return_counts=True)
    var = n * (n + 1) * (2 * n + 1) / 24 - (cnt ** 3 - cnt).sum() / 48
    if var <= 0:
        return {"p_value": 1.0, "n_nonzero": n, "statistic": float(t)}
    z = (t - mean + 0.5) / math.sqrt(var)          # continuity correction toward the mean (t <= mean)
    p = min(1.0, 2 * 0.5 * math.erfc(-z / math.sqrt(2)))
    return {"p_value": float(p), "n_nonzero": n, "statistic": float(t), "z": float(z),
            "w_plus": float(w_plus), "w_minus": float(w_minus)}


def size_bucket(frac):
    if frac <= 0:
        return "empty"
    if frac < 0.01:
        return "small"
    if frac <= 0.10:
        return "medium"
    return "large"


def describe(rows, key):
    v = np.array([r[key] for r in rows], float)
    return {"mean": float(v.mean()), "n": int(len(v))} if len(v) else {"mean": None, "n": 0}
