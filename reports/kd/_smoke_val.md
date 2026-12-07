# KD students on VALID (6 images), 2026-12-07T21:54:11

> valid ground truth = SAM pseudo-labels; smoke missed by SAM counts as false positive. Descriptive only (prereg B10); the confirmatory A4 vs A0 test is on the locked test set.

| run | IoU | precision | recall | F1 | IoU AIFM | IoU BFF | IoU small | IoU medium | IoU large | best val mIoU (log) |
|---|---|---|---|---|---|---|---|---|---|---|
| A0_mb4_P_pidnet_s_seed42 | 0.5173 | 0.8594 | 0.5989 | 0.6442 | 0.5173 | - | 0.4535 | 0.6451 | - | 0.5407574462270449 |

## Seed 42, arm minus A0 (mean difference, 95% CI: image bootstrap / video-cluster bootstrap)

| comparison | metric | diff | CI image | CI video |
|---|---|---|---|---|
