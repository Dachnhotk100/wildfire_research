"""Figures for the Word report (reports/figures/report_*.png): training curves, threshold curves, result bars,
pipeline diagram. Uses only experiments/*/epochs.csv, reports/threshold_calibration_val.json and locked test results."""
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FIG = ROOT / "reports" / "figures"
FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
BASE, BRRC, GREY = "#4C72B0", "#DD8452", "#8C8C8C"


def epochs(exp):
    rows = list(csv.DictReader(open(ROOT / "experiments" / exp / "epochs.csv", encoding="utf-8")))
    return [int(r["epoch"]) + 1 for r in rows], [float(r["val_iou"]) for r in rows]


# 1. validation curves: baseline vs BRRC, 3 seeds each (+ E0 and E0-IN for context)
fig, ax = plt.subplots(figsize=(7.2, 3.6))
for i, s in enumerate((42, 7, 2026)):
    x, y = epochs(f"E0IN_m3_P_pidnet_s_seed{s}")
    ax.plot(x, y, color=BASE, alpha=0.8, lw=1.3, label="Baseline 5 GB (3 seed)" if i == 0 else None)
for i, e in enumerate(("BRRC_E2b_lam5_P_pidnet_s_seed42", "BRRC_best_P_pidnet_s_seed7", "BRRC_best_P_pidnet_s_seed2026")):
    x, y = epochs(e)
    ax.plot(x, y, color=BRRC, alpha=0.9, lw=1.3, label="BRRC (3 seed)" if i == 0 else None)
x, y = epochs("E0_P_pidnet_s_seed42")
ax.plot(x, y, color=GREY, ls="--", lw=1.1, label="E0 (code gốc, không ImageNet)")
ax.set_xlabel("Epoch")
ax.set_ylabel("Val mIoU (gộp theo batch)")
ax.set_title("Đường học trên validation")
ax.legend(frameon=False, fontsize=8, loc="lower right")
fig.tight_layout()
fig.savefig(FIG / "report_val_curves.png", dpi=200)
plt.close(fig)

# 2. threshold curves on validation (seed-averaged)
cal = json.loads((ROOT / "reports" / "threshold_calibration_val.json").read_text(encoding="utf-8"))
th = cal["thresholds"]
fig, ax = plt.subplots(figsize=(7.2, 3.4))
groups = {"Baseline 5GB": BASE, "BRRC": BRRC, "FoSp": "#55A868", "SegFormer-B2": "#C44E52", "Mask2Former": "#8172B3"}
for meth, col in groups.items():
    runs = [v for v in cal["models"].values() if v["method"] == meth]
    ys = [sum(r["by_threshold"][f"{t:.2f}"]["iou"] for r in runs) / len(runs) for t in th]
    ax.plot(th, ys, color=col, lw=1.6, label=meth + (" (TB 3 seed)" if len(runs) == 3 else ""))
ax.axvline(0.5, color=GREY, ls=":", lw=1)
ax.set_xlabel("Ngưỡng t")
ax.set_ylabel("Val mIoU theo ảnh")
ax.set_title("Chọn ngưỡng trên validation")
ax.legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(FIG / "report_threshold_curves.png", dpi=200)
plt.close(fig)

# 3. test mIoU per method at default threshold vs calibrated threshold (locked results)
labels = ["SegFormer-B2", "Mask2Former", "Baseline 5GB\n(3 seed)", "PIDNet-S\n(tái thực nghiệm)", "FoSp", "BRRC\n(3 seed)"]
default = [0.485, 0.571, 0.588, 0.608, 0.612, 0.612]
calib = [0.561, 0.625, 0.597, 0.630, 0.617, 0.624]
err_d = [0, 0, 0.004, 0, 0, 0.015]
err_c = [0, 0, 0.003, 0, 0, 0.006]
fig, ax = plt.subplots(figsize=(7.2, 3.6))
xs = range(len(labels))
ax.bar([x - 0.2 for x in xs], default, 0.4, yerr=err_d, color="#B0B0B0", label="Ngưỡng mặc định (0.5; FoSp 0.4)")
ax.bar([x + 0.2 for x in xs], calib, 0.4, yerr=err_c, color=BRRC, label="Ngưỡng chọn trên validation")
ax.axhline(0.594, color=BASE, ls="--", lw=1)
ax.text(5.45, 0.596, "Paper 0.594", color=BASE, fontsize=8, ha="right", va="bottom")
for x, d, c in zip(xs, default, calib):
    ax.text(x - 0.2, d + 0.005, f"{d:.3f}", ha="center", fontsize=7)
    ax.text(x + 0.2, c + 0.005, f"{c:.3f}", ha="center", fontsize=7)
ax.set_xticks(list(xs))
ax.set_xticklabels(labels, fontsize=8)
ax.set_ylim(0.45, 0.70)
ax.set_ylabel("Test mIoU (80 ảnh)")
ax.set_title("Kết quả test của các phương pháp")
ax.legend(frameon=False, fontsize=8, loc="upper left", ncol=2)
fig.tight_layout()
fig.savefig(FIG / "report_test_bars.png", dpi=200)
plt.close(fig)

# 4. pipeline diagram (WACV teacher-student + BRRC loss)
fig, ax = plt.subplots(figsize=(7.2, 2.6))
ax.axis("off")
boxes = [(0.02, "Ảnh + khung\nchữ nhật\n(người kẻ)"), (0.22, "SAM (thầy)\ntô mask\n→ nhãn giả"),
         (0.42, "PIDNet-S (trò)\n50 epoch\nloss WACV\n(+Tversky = BRRC)"), (0.62, "Chọn checkpoint\nvà ngưỡng\ntrên validation"),
         (0.82, "Chấm test 1 lần\n80 mask vẽ tay\n(khóa SHA-256)")]
for x, txt in boxes:
    ax.add_patch(FancyBboxPatch((x, 0.15), 0.16, 0.7, boxstyle="round,pad=0.01", fc="#F2F2F2", ec="#555555"))
    ax.text(x + 0.08, 0.5, txt, ha="center", va="center", fontsize=7.5)
for x, _ in boxes[:-1]:
    ax.annotate("", xy=(x + 0.2, 0.5), xytext=(x + 0.165, 0.5), arrowprops=dict(arrowstyle="->", color="#333333"))
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
fig.tight_layout()
fig.savefig(FIG / "report_pipeline.png", dpi=200)
plt.close(fig)
print("figures written to", FIG)
