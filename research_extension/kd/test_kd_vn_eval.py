"""Unit tests for kd_vn_eval.py (CPU, synthetic arrays, no model, no data).

  python research_extension/kd/test_kd_vn_eval.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kd_vn_eval import frame_metrics, sequence_of, summarise  # noqa: E402


def test_sequence_of():
    assert sequence_of("smoke_14_1_frame_2248") == "smoke_14"
    assert sequence_of("smoke_65_smoke_02785_camera_16preset_2_08-15-2022-11h19m40s") == "smoke_65"


def test_frame_metrics_conventions():
    gt = np.zeros((4, 4), bool)
    gt[:2, :2] = True
    pred = np.zeros_like(gt)
    pred[:2, :1] = True
    m = frame_metrics(pred, gt)
    assert abs(m["iou"] - 0.5) < 1e-9 and m["precision"] == 1.0 and abs(m["recall"] - 0.5) < 1e-9
    empty = np.zeros_like(gt)
    m2 = frame_metrics(pred, empty)                       # empty mask: IoU = 1 as in [1]; FP shows in pred_frac
    assert m2["iou"] == 1.0 and m2["pred_frac"] > 0


def _fake(n_seq=10, per=4, empty_seq=(9,)):
    rng = np.random.default_rng(0)
    stems, gts = [], []
    for s in range(n_seq):
        for f in range(per):
            stems.append(f"smoke_{s:02d}_frame_{f}")
            g = np.zeros((8, 8), bool)
            if s not in empty_seq:
                g[2:6, 2:6] = True
            gts.append(g)

    def arm(shift):
        seeds = []
        for _ in range(3):
            seeds.append([{"iou": float(np.clip(0.5 + shift + rng.normal(0, 0.05), 0, 1)) if g.any() else 1.0,
                           "precision": 0.8, "recall": 0.6 + shift, "pred_frac": 0.01} for g in gts])
        return seeds
    return stems, gts, {"A0": arm(0.0), "A4b": arm(0.05), "A5": arm(0.1)}


def test_summarise_counts_and_contrasts():
    stems, gts, per_arm = _fake()
    r = summarise(per_arm, stems, gts)
    assert r["n_frames"] == 40 and r["n_smoke_frames"] == 36 and r["n_empty_frames"] == 4 and r["n_sequences"] == 10
    assert set(r["contrasts"]) == {"A4b-A0", "A5-A0", "A5-A4b"}
    d = r["contrasts"]["A4b-A0"]["iou"]["sequence_cluster_bootstrap"]["mean_diff"]
    assert 0.0 < d < 0.1
    assert r["secondary_empty_frames_pred_frac"]["A0"] == 0.01
    assert r["by_sequence"]["smoke_09"]["n_smoke"] == 0


def test_summarise_without_a5():
    stems, gts, per_arm = _fake()
    per_arm.pop("A5")
    r = summarise(per_arm, stems, gts)
    assert set(r["contrasts"]) == {"A4b-A0"}


def test_summarise_with_at():
    stems, gts, per_arm = _fake()
    per_arm["AT"] = per_arm["A4b"]
    r = summarise(per_arm, stems, gts)
    assert set(r["contrasts"]) == {"A4b-A0", "A5-A0", "A5-A4b", "AT-A0", "A5-AT"}
    assert r["contrasts"]["AT-A0"]["kind"] == "exploratory"


def test_summarise_with_stage2():
    stems, gts, per_arm = _fake()
    per_arm["BASE"] = per_arm["A0"]
    per_arm["BRRC"] = per_arm["A4b"]
    r = summarise(per_arm, stems, gts)
    assert r["contrasts"]["BRRC-BASE"]["kind"] == "stage2_method"
    assert "BRRC" in r["primary_35_smoke_frames"] and "BASE" in r["by_sequence"]["smoke_01"]


def test_stage2_checkpoint_paths():
    from kd_vn_eval import ckpt
    assert ckpt("BASE", 7).name == "E0IN_m3_P_pidnet_s_seed7_miou.pt"
    assert ckpt("BRRC", 42).name == "BRRC_E2b_lam5_P_pidnet_s_seed42_miou.pt"
    assert ckpt("BRRC", 2026).name == "BRRC_best_P_pidnet_s_seed2026_miou.pt"
    assert ckpt("A0", 42).name == "A0_mb4_P_pidnet_s_seed42_miou.pt"
    assert all(ckpt(a, s).exists() for a in ("BASE", "BRRC") for s in (42, 7, 2026))


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} tests passed")
