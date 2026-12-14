"""Unit tests for the 14/12/2026 extra analyses (no GPU, no SAM, no data)."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "kd"))
sys.path.insert(0, str(HERE.parent / "data_tools"))
import sam_label_error_test as E  # noqa: E402
import sam_vn_quality as Q  # noqa: E402


def test_image_metrics_partial_miss():
    gt = np.zeros((50, 50), bool); gt[10:30, 10:30] = True
    sam = np.zeros_like(gt); sam[12:28, 12:26] = True
    box = np.zeros_like(gt); box[8:32, 8:32] = True
    r = E.image_metrics(sam, gt, box)
    assert abs(r["iou"] - 224 / 400) < 1e-9 and r["precision"] == 1.0
    assert r["box_cover_gt"] == 1.0 and r["fn_edge_share"] == 1.0 and r["fp_outside_box_share"] is None


def test_image_metrics_far_miss_and_fp_outside_box():
    gt = np.zeros((100, 100), bool); gt[0:10, 0:10] = True; gt[80:90, 80:90] = True
    sam = np.zeros_like(gt); sam[0:10, 0:10] = True; sam[50:52, 50:52] = True
    box = np.zeros_like(gt); box[0:12, 0:12] = True
    r = E.image_metrics(sam, gt, box)
    assert r["fn_edge_share"] == 0.0           # the second region is missed entirely, far from the SAM mask
    assert r["box_cover_gt"] == 0.5            # the box only covers half of the smoke
    assert r["fp_outside_box_share"] == 1.0


def test_empty_gt_iou_one():
    z = np.zeros((10, 10), bool)
    assert E.image_metrics(z, z, z)["iou"] == 1.0


def test_summarise_groups():
    rows = [dict(source="BFF", size="large", **{k: 0.5 for k in E.KEYS}),
            dict(source="AIFM", size="small", **{k: (None if k == "fn_edge_share" else 0.1) for k in E.KEYS})]
    s = E.summarise(rows)
    assert s["all"]["n"] == 2 and s["by_source"]["AIFM"]["fn_edge_share"] is None
    assert abs(s["all"]["iou"]["mean"] - 0.3) < 1e-9


def test_yolo_boxes(tmp_path):
    p = tmp_path / "a.txt"; p.write_text("0 0.5 0.5 0.2 0.4\n\n")
    assert Q.yolo_boxes(p, 640, 640) == [(256.0, 192.0, 384.0, 448.0)]
    assert Q.yolo_boxes(tmp_path / "missing.txt", 10, 10) == []


class FakePredictor:
    def set_image(self, x):
        self.shape = x.shape[:2]

    def predict(self, box, multimask_output):
        m = np.zeros((1,) + self.shape, bool)
        m[0, int(box[1]):int(box[3]), int(box[0]):int(box[2])] = True
        return m, None, None


def test_sam_mask_union_and_empty():
    rgb = np.zeros((64, 64, 3), np.uint8)
    m = Q.sam_mask(FakePredictor(), rgb, [(10, 10, 20, 30), (15, 10, 25, 30)])
    assert m.sum() == 15 * 20
    assert Q.sam_mask(FakePredictor(), rgb, []).sum() == 0


def test_check_labels(tmp_path):
    import hashlib
    (tmp_path / "labels").mkdir()
    (tmp_path / "labels" / "s.txt").write_text("0 0.5 0.5 0.1 0.1\n")
    h = hashlib.sha256((tmp_path / "labels" / "s.txt").read_bytes()).hexdigest()
    assert "not present" in Q.check_labels(tmp_path, ["s"])
    (tmp_path / "vn_test_manifest.csv").write_text(f"label,sha256_label\nlabels/s.txt,{h}\n")
    assert Q.check_labels(tmp_path, ["s"]).startswith("1 label")
