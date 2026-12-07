"""Unit tests for kd_stats (CPU only; scipy cross-check is skipped if scipy is not installed)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kd_stats import cluster_bootstrap_ci, paired_bootstrap_ci, size_bucket, wilcoxon_signed_rank  # noqa: E402


def test_wilcoxon_matches_scipy():
    try:
        from scipy.stats import wilcoxon
    except ImportError:
        print("SKIP scipy cross-check")
        return
    rng = np.random.default_rng(1)
    for n in (12, 40, 80, 701):
        a = rng.random(n)
        b = np.clip(a + rng.normal(0.02, 0.1, n), 0, 1)
        b[:3] = a[:3]                                   # zero differences
        b[5] = b[6] = 0.5
        a[5] = a[6] = 0.4                               # tied |d|
        ref = wilcoxon(a, b, zero_method="wilcox", correction=True, method="approx").pvalue
        got = wilcoxon_signed_rank(a, b)["p_value"]
        assert abs(ref - got) < 1e-9, (n, ref, got)


def test_bootstrap_contains_truth_and_is_deterministic():
    rng = np.random.default_rng(2)
    a = rng.random(80)
    b = a - 0.05 + rng.normal(0, 0.02, 80)
    r1, r2 = paired_bootstrap_ci(a, b), paired_bootstrap_ci(a, b)
    assert r1 == r2
    assert r1["ci95"][0] < 0.05 < r1["ci95"][1]
    g = np.repeat(np.arange(8), 10)
    c = cluster_bootstrap_ci(a, b, g)
    assert abs(c["mean_diff"] - r1["mean_diff"]) < 1e-12 and c["n_groups"] == 8


def test_identical_inputs():
    a = np.linspace(0, 1, 50)
    assert wilcoxon_signed_rank(a, a)["p_value"] == 1.0
    assert paired_bootstrap_ci(a, a)["ci95"] == [0.0, 0.0]


def test_size_bucket():
    assert [size_bucket(x) for x in (0, 0.005, 0.01, 0.1, 0.2)] == ["empty", "small", "medium", "medium", "large"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("ALL KD STATS TESTS PASSED")
