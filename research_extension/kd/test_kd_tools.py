"""Unit tests for the KD tools (CPU only, synthetic data):  python research_extension/kd/test_kd_tools.py"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g0_gate  # noqa: E402
from kd_common import EVAL_H, EVAL_W, group_of, source_of  # noqa: E402
from make_oof_folds import assign_folds  # noqa: E402


def test_groups():
    assert group_of("10_117") == "AIFM_10" and source_of("10_117") == "AIFM"
    assert group_of("evoDJI_0001_frame0") == "BFF_evo_DJI_0001"
    assert group_of("ruokolahti_DJI_0089_frame90") == "BFF_ruokolahti_DJI_0089"
    for bad in ("foo", "10_x"):
        try:
            group_of(bad)
            raise AssertionError("should fail: " + bad)
        except ValueError:
            pass


def test_folds_group_pure_and_deterministic():
    stems = [f"{c}_{i}" for c in range(1, 8) for i in range(10 * c)] + \
            [f"heinola_DJI_{v:04d}_frame{i}" for v in range(5) for i in range(7 + v)]
    f1, f2 = assign_folds(stems, 3), assign_folds(list(reversed(stems)), 3)
    assert f1 == f2, "assignment must not depend on input order"
    by_group = {}
    for s, k in f1.items():
        by_group.setdefault(group_of(s), set()).add(k)
    assert all(len(v) == 1 for v in by_group.values()), "a group was split across folds"
    assert set(f1.values()) == {1, 2, 3}


def write_case(root):
    d = root / "data"
    for sub in ("sam_masks/train", "labels/train", "images/train"):
        (d / sub).mkdir(parents=True)
    maps = root / "maps"
    maps.mkdir()
    # image A (BFF, SAM mask at 1080x1920): SAM = left half of a box; FoSp = whole box at p=0.9 + soft rim 0.5
    y = np.zeros((EVAL_H, EVAL_W), np.uint8)
    y[100:300, 100:200] = 255                                # 200x100 = 20000 px
    Image.fromarray(y).save(d / "sam_masks/train/evoDJI_0001_frame0.png")
    (d / "labels/train/evoDJI_0001_frame0.txt").write_text(  # box x 100..300, y 100..300 (normalised YOLO)
        f"0 {200/EVAL_W} {200/EVAL_H} {200/EVAL_W} {200/EVAL_H}\n")
    p = np.zeros((EVAL_H, EVAL_W), np.uint8)
    p[100:300, 100:300] = round(0.9 * 255)                   # 40000 px predicted
    p[300:310, 100:300] = round(0.4 * 255)                   # 2000 px soft (0.4), outside box, not predicted
    Image.fromarray(p).save(maps / "evoDJI_0001_frame0.png")
    # image B (AIFM, SAM mask at native 640x480, xml box) identical masks -> IoU 1
    yb = np.zeros((480, 640), np.uint8)
    yb[0:240, 0:320] = 255
    Image.fromarray(yb).save(d / "sam_masks/train/5_1.png")
    (d / "labels/train/5_1.xml").write_text(
        "<annotation><object><bndbox><xmin>0</xmin><ymin>0</ymin><xmax>320</xmax><ymax>240</ymax></bndbox>"
        "</object></annotation>")
    pb = np.zeros((EVAL_H, EVAL_W), np.uint8)
    pb[0:540, 0:960] = 255
    Image.fromarray(pb).save(maps / "5_1.png")
    # image C (AIFM) without SAM mask and nothing predicted -> counted, not scored
    Image.fromarray(np.zeros((EVAL_H, EVAL_W), np.uint8)).save(maps / "7_3.png")
    return d, maps


def _list(t, stems):
    f = t / f"list_{len(stems)}_{stems[-1]}.txt"
    f.write_text("\n".join(stems) + "\n")
    return f


def test_g0_numbers():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        d, maps = write_case(t)
        res = g0_gate.main(["--maps-dir", str(maps), "--data-dir", str(d), "--out", str(t / "g0.json"), "--decide"])
        bff, aifm, al = res["BFF"], res["AIFM"], res["ALL"]
        assert abs(bff["iou_mean_img"] - 0.5) < 1e-9                       # 20000 / 40000
        assert abs(bff["soft_frac"] - 2000 / 40000) < 1e-9                  # rim only (0.9 is outside 0.2..0.8)
        assert bff["pred_outside_box"] == 0.0
        assert abs(bff["cand_fn_in_box"] - 1.0) < 1e-9                      # 20000 new in-box px / 20000 SAM px
        assert bff["cand_rev"] == 0.0
        assert abs(aifm["iou_mean_img"] - 1.0) < 1e-9 and aifm["n_img"] == 2 and aifm["n_img_scored"] == 1
        assert aifm["n_img_without_sam_mask"] == 1
        assert abs(al["iou_mean_img"] - 0.75) < 1e-9 and al["n_img"] == 3
        # pooled soft share is 2000 / (40000 + 518400) < 1% -> STOP for that reason only
        assert res["decision"] == "STOP" and len(res["decision_reasons"]) == 1, res["decision_reasons"]
        assert json.loads((t / "g0.json").read_text())["decision"] == "STOP"
        # Boreal image alone: IoU 0.5, soft 5% -> GO
        res = g0_gate.main(["--maps-dir", str(maps), "--data-dir", str(d), "--out", str(t / "g0a.json"),
                            "--decide", "--stems-file", str(_list(t, ["evoDJI_0001_frame0"]))])
        assert res["decision"] == "GO", res["decision_reasons"]
        # stems-file with a stem that has no map: counted as missing, refused with --require-all
        res = g0_gate.main(["--maps-dir", str(maps), "--data-dir", str(d), "--out", str(t / "g0m.json"),
                            "--stems-file", str(_list(t, ["evoDJI_0001_frame0", "9_9"]))])
        assert res["n_missing_maps"] == 1
        try:
            g0_gate.main(["--maps-dir", str(maps), "--data-dir", str(d), "--out", str(t / "g0r.json"),
                          "--require-all", "--stems-file", str(_list(t, ["9_9"]))])
            raise AssertionError("--require-all must fail")
        except SystemExit:
            pass
        # copy-of-SAM teacher -> STOP
        for f in maps.glob("*.png"):
            f.unlink()
        Image.fromarray((np.asarray(Image.open(d / "sam_masks/train/evoDJI_0001_frame0.png")) > 127)
                        .astype(np.uint8) * 255).save(maps / "evoDJI_0001_frame0.png")
        res = g0_gate.main(["--maps-dir", str(maps), "--data-dir", str(d), "--out", str(t / "g0b.json"), "--decide"])
        assert res["decision"] == "STOP" and len(res["decision_reasons"]) == 2


def test_no_test_split():
    try:
        g0_gate.main(["--maps-dir", "x", "--split", "test", "--out", "/tmp/x.json"])
        raise AssertionError("test split must be refused")
    except PermissionError:
        pass


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("ALL KD TOOL TESTS PASSED")
