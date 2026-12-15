import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kd"))
import vnb_vn_eval as V  # noqa: E402


def test_fold_of_vn40_names():
    assert V.fold_of("smoke_30_frame_camera_4_12_07_2022_15_03_00_1563") == "cam4"
    assert V.fold_of("smoke_65_smoke_02785_camera_16preset_2_08-15-2022-11h19m40s") == "cam16"
    assert V.fold_of("smoke_01_frame_22") == "frameseq"
    assert V.fold_of("smoke_14_1_frame_2132") == "frameseq"


def test_summarise_shapes():
    stems = ["smoke_30_frame_camera_4_12_07_2022_15_03_00_1", "smoke_01_frame_2",
             "smoke_65_smoke_1_camera_16preset_2_08-15-2022-11h19m40s", "smoke_02_frame_9"]
    gts = [np.ones((2, 2), bool)] * 3 + [np.zeros((2, 2), bool)]
    fm = lambda v: {"iou": v, "precision": v, "recall": v, "pred_frac": 0.0}  # noqa: E731
    per = {a: [[fm(b), fm(b), fm(b), fm(1.0)] for _ in range(3)] for a, b in (("BASE", 0.3), ("B1", 0.4), ("B2", 0.5))}
    r = V.summarise(per, stems, gts)
    assert r["n_smoke_frames"] == 3 and abs(r["primary_35_smoke_frames"]["B2"]["iou"] - 0.5) < 1e-9
    assert set(r["contrasts"]) == {"B2-BASE", "B1-BASE", "B2-B1"} and r["by_fold"]["cam4"]["n_smoke"] == 1
