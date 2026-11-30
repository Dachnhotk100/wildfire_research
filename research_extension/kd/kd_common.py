"""Shared helpers for the SAM + FoSp -> PIDNet-S distillation study (directions a + b).

Nothing here touches the test split: every entry point calls assert_not_test() on the split it reads.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research_extension" / "repro"))
sys.path.insert(0, str(ROOT / "research_extension" / "data_tools"))
from common import assert_not_test, sha256_file  # noqa: E402,F401

# Evaluation / training resolution used by the upstream WACV pipeline and by predictors.py.
EVAL_H, EVAL_W = 1080, 1920

_AIFM = re.compile(r"^(\d+)_\d+$")                       # AI-For-Mankind: <camera sequence>_<frame>
_BFF = re.compile(r"^([a-z]+)_?(DJI_\d+)_frame\d+$")      # Boreal: <site>[_]DJI_<video>_frame<k>


def stem_of(filename):
    """'10_117.jpeg' -> '10_117'; 'evoDJI_0001_frame0.jpg' -> 'evoDJI_0001_frame0'."""
    return filename[:-5] if filename.lower().endswith(".jpeg") else filename.rsplit(".", 1)[0]


def source_of(stem):
    if _AIFM.match(stem):
        return "AIFM"
    if _BFF.match(stem):
        return "BFF"
    raise ValueError(f"unknown source for {stem!r}")


def group_of(stem):
    """Recording unit used for group k-fold: one AIFM camera sequence or one Boreal UAV video.
    Frames of the same unit are near-duplicates, so they must never be split across teacher folds."""
    m = _AIFM.match(stem)
    if m:
        return f"AIFM_{m.group(1)}"
    m = _BFF.match(stem)
    if m:
        return f"BFF_{m.group(1)}_{m.group(2)}"
    raise ValueError(f"cannot derive group for {stem!r}")


def boxes_for(label_path, src, w, h):
    """Human bounding boxes scaled to an array of width w, height h (BFF: YOLO txt, AIFM: VOC xml at 640x480)."""
    from sam_vs_bbox_train_stats import boxes_aifm, boxes_bff
    if not Path(label_path).exists():
        return []
    return boxes_aifm(label_path, w, h) if src == "AIFM" else boxes_bff(label_path, w, h)


def box_union(boxes, h, w):
    import numpy as np
    m = np.zeros((h, w), bool)
    for x0, y0, x1, y1 in boxes:
        m[max(0, int(round(y0))):max(0, int(round(y1))), max(0, int(round(x0))):max(0, int(round(x1)))] = True
    return m
