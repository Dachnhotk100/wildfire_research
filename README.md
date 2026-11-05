# Wildfire Smoke Segmentation on UAV Imagery — Reproduction, Benchmark & Loss Design

Independent research project on real-time wildfire **smoke segmentation** from UAV and tower-camera images:

1. a **faithful reproduction** of the WACV 2025 paper *"Detecting Wildfires on UAVs with Real-Time Segmentation
   Trained by Larger Teacher Models"* (Pesonen et al.), including checkpoint forensics that explain why the released
   code does not reproduce the paper;
2. a **benchmark of 5 methods** under one locked protocol: same split, same labels, same evaluator;
3. **BRRC**, a pre-registered loss-function study (Tversky term on SAM pseudo-labels), with 3 seeds and a one-shot,
   hash-locked test;
4. **validation-only threshold calibration**, a training-free improvement.

Everything was run on a single laptop GPU (RTX 3050, 6 GB; capped at 5 GB VRAM).

> Full report (Vietnamese, 21 pages, with figures and an examiner Q&A appendix):
> [`reports/BaoCao_WildfireResearch.docx`](reports/BaoCao_WildfireResearch.docx).
> Technical report: [`reports/final_report.md`](reports/final_report.md).
> Plain-language summary: [`TONG_HOP_DU_AN.md`](TONG_HOP_DU_AN.md).
> Submitted course report (PDF, 42 pages): [`reports/BaoCao_PhanDoanKhoiChayRung_TheoMau.pdf`](reports/BaoCao_PhanDoanKhoiChayRung_TheoMau.pdf).
> **Resuming the project:** [`HANDOFF.md`](HANDOFF.md). The full working conversation with Claude Code is in [`docs/chat/CHAT_TRANSCRIPT.md`](docs/chat/CHAT_TRANSCRIPT.md); personal data and tool outputs have been removed.

---

## Key results

### 1. Reproduction of WACV 2025

The test set has 80 manually annotated images. The metric is per-image mIoU of the smoke class (paper Eq. 1) at threshold 0.5.

| Model | Source | mIoU | Boreal (40) | AIFM (40) | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|
| PIDNet-S (paper) | reported | 0.594 | 0.689 | 0.498 | 0.891 | 0.645 | 0.707 |
| Authors' 4 checkpoints | re-evaluated | **exact match (3 decimals)** | | | | | |
| E0: released code as-is | trained | 0.474 | 0.738 | 0.210 | 0.678 | 0.524 | 0.561 |
| **E0-IN: + ImageNet init (what the authors actually did)** | trained | **0.608** | 0.697 | 0.518 | 0.877 | 0.656 | 0.719 |

**Forensic findings.** All were verified by running code and analysing weights:
- **ImageNet initialisation is disabled** in the released code (`if False:`). The authors' checkpoint has cosine similarity 0.964 to the ImageNet weights; a run trained from scratch gives 0.0006.
- **The real learning rate is 1e-4.** The paper says 1e-3. A float32 replay of AdamW weight decay on parameters that receive no gradient matches the authors' checkpoint **bit-exactly**, and also recovers that it was selected at epoch 37.
- **The boundary loss is identically zero**, both in the code and in the authors' checkpoints: the boundary labels are scaled by 1/255. As a result, the paper's "full" and "w/o boundary loss" rows are the same computation (0.594 vs 0.633). That gap is therefore **run-to-run noise of about 0.04**.
- The companion *Scientific Data* paper reports the 80-image SAM numbers as if they were 40-image numbers. On the 40 Boreal images the value is 0.646, not 0.636.

### 2. Benchmark (same protocol, 1 seed each, default thresholds)

| Method | mIoU | Boreal | AIFM | Params | Inference (RTX 3050, fp32) |
|---|---|---|---|---|---|
| FoSp (AAAI 2024, official code, thr 0.4) | 0.613 | 0.674 | 0.551 | 47.3 M | 407 ms (pipeline) |
| PIDNet-S reproduction (E0-IN) | 0.608 | 0.697 | 0.518 | 7.7 M | **61 ms** (network, 1080×1920) |
| PIDNet-S baseline, 5 GB budget | 0.584 | 0.665 | 0.502 | 7.7 M | 61 ms |
| Mask2Former Swin-T | 0.571 | 0.694 | 0.448 | 47.4 M | 270 ms |
| SegFormer-B2 | 0.485 | 0.672 | 0.298 | 27.3 M | 169 ms |
| *DSA (ECCV 2024, re-implemented; excluded from the main comparison)* | *0.594* | *0.693* | *0.496* | 7.7 M | 61 ms |

### 3. BRRC (Tversky term, λ = 5) vs. the same-budget baseline, 3 seeds each

| | Baseline (s42/7/2026) | BRRC (s42/7/2026) | Δ | Welch p |
|---|---|---|---|---|
| Test mIoU @ 0.5 | 0.588 ± 0.004 | 0.612 ± 0.015 | +0.024 | 0.10 |
| Test mIoU @ validation-calibrated threshold | 0.597 ± 0.003 | **0.624 ± 0.006** | **+0.027** | **0.005** |
| F1 @ calibrated threshold | 0.709 ± 0.003 | 0.739 ± 0.003 | +0.030 | < 0.001 |
| Precision / Recall @ calibrated threshold | 0.788 / 0.709 | 0.896 / 0.678 | +0.109 / −0.031 | 0.03 / 0.33 |

- **Where the gain comes from:** precision and the small-smoke AIFM images, **not** recall as originally hypothesised. The boundary down-weighting component (BR) gave a **negative result** and is reported as such.
- **Threshold calibration** used validation only, with a pre-registered rule. It cut BRRC's seed spread from 0.015 to 0.006 and helped every method: SegFormer +0.076, Mask2Former +0.054.
  The 80-image test set had already been seen in round 1, so these numbers are a **reused-test evaluation**.
- **Inference cost is unchanged:** BRRC changes only the training loss, so the network, size and speed are identical to PIDNet-S.

![Test results](reports/figures/report_test_bars.png)

---

## Evaluation discipline

- **Locked protocol:** [`reports/PROTOCOL_LOCK.md`](reports/PROTOCOL_LOCK.md) records every configuration and every deviation from the paper, with reasons.
- **Data integrity:** all 4,392 Boreal Subset C files are verified against the publisher's SHA-256 checksums.
  - The split manifests are in [`data/manifests/`](data/manifests/).
  - No samples were added, removed or re-split.
- **Test lock:**
  - Test images and masks are only hashed until evaluation.
  - Every test run is preceded by a lock file recording the SHA-256 of code, checkpoints, configs and manifests ([`reports/locks/`](reports/locks/)).
  - The evaluator refuses to run if anything changed, and refuses to run twice.
  - An early lock was voided after a path bug that occurred before any test data was read. This is documented in [`reports/STAGE1_TEST_LOCK.md`](reports/STAGE1_TEST_LOCK.md).
- **Pre-registration:** [`BRRC_DESIGN_PREREGISTRATION.md`](reports/BRRC_DESIGN_PREREGISTRATION.md), [`FINAL_EVALUATION_LOCK.md`](reports/FINAL_EVALUATION_LOCK.md), [`THRESHOLD_CALIBRATION_PREREG.md`](reports/THRESHOLD_CALIBRATION_PREREG.md).
- **Ledger:** every run is logged, failed ones included, in [`reports/EXPERIMENT_LEDGER.csv`](reports/EXPERIMENT_LEDGER.csv) (23 runs). Per-epoch logs are in `experiments/*/epochs.csv`.

## Repository layout

```
research_extension/
  repro/        train_repro.py (PIDNet trainer: micro-batching, full-state resume, DSA/BRRC hooks), pause/resume
  eval/         evaluator_core.py, final_test_eval.py (locked one-shot test), make_lock.py, threshold_calibration.py
  methods/      brrc.py, dsa_loss.py (+ unit tests)
  compare/      train_hf.py (SegFormer/Mask2Former), run_fosp.py (official FoSp + compatibility shims), predictors.py
  probes/       checkpoint forensics (init, exact-LR replay), memory/speed probes, inference benchmark
  data_tools/   manifests, SAM-vs-bbox statistics, VOC view for FoSp
configs/        queue.json (all jobs), FoSp configs, experiment registry, pinned requirements (3 environments)
tools/scripts/  queue_runner.py (unattended queue), status_report.py, report/figure builders, portable-copy tools
reports/        protocol, data integrity, reproduction, literature review, research gap, results, locks, ledger,
                final report (md + docx), hybrid-KD framework draft
experiments/    per-run logs, metadata and the PIDNet-S weights (best-val-mIoU checkpoint of every run)
demo/           demo.py / demo.cmd — side-by-side predictions of the 5 models on your own images
train.cmd / stop.cmd / watch.cmd   start/resume the queue, safe stop, live progress
```

## Reproducing

**Third-party code** (not vendored; clone it into `third_party/` at these commits, unmodified):
```bash
git clone https://gitlab.com/fgi_nls/public/wildfire-real-time-segmentation third_party/wildfire-real-time-segmentation
git -C third_party/wildfire-real-time-segmentation checkout 2382c295
git clone https://github.com/LujianYao/FoSp third_party/FoSp
git -C third_party/FoSp checkout 02b9fd1
```

**Data** (not redistributed):
- Boreal Forest Fire **Subset C** from Fairdata (CC BY 4.0).
- The authors' re-arranged AI For Mankind data, via the Google Drive link in the WACV repository README.

  Arrange them as described in [`reports/data_integrity.md`](reports/data_integrity.md), then check the result against [`data/manifests/protocol_P_manifest.csv`](data/manifests/protocol_P_manifest.csv) with `tools/scripts/verify_manifest.py`.

**Environment:**
- Python 3.8 and PyTorch 2.4.1+cu118. Pinned files: [`configs/requirements_lock_py38.txt`](configs/requirements_lock_py38.txt), `requirements_lock_cmp_py38.txt` (adds transformers 4.46.3 and mmcv 1.6.2 built without ops) and `requirements_lock_docs_py310.txt`.
- For RTX 50xx GPUs, `tools/scripts/setup_new_machine.ps1` switches to Python 3.10 with torch 2.7.1+cu128.

**Run:**
```bat
train.cmd          :: start/resume the job queue (configs/queue.json)
stop.cmd           :: safe stop after the next checkpoint
demo\demo.cmd path\to\images   :: needs the weights listed below
```

**Weights included:**
- Every PIDNet-S run (`experiments/*/checkpoints/*_miou.pt`, about 30 MB each), plus the ImageNet initialisation (`checkpoints/pidnet_imagenet_converted/`, converted from the official PIDNet weights via OpenMMLab).
- SegFormer-B2 (105 MB), Mask2Former (181 MB) and FoSp (363 MB) exceed GitHub's 100 MB file limit and are not included.

## Not reproduced / limitations

- **Not reproduced:**
  - the BoxSnake teachers (no code available);
  - Jetson Orin NX FPS (no hardware);
  - the paper's Tables 6 and 7 (data unavailable);
  - retraining PIDNet-M/L (GPU time).
- **Validation uses SAM pseudo-labels** (conservative, recall 0.69 vs manual masks), while test uses manual masks. Selection on validation is therefore biased.
- **Small test set** (80 images); the run-to-run noise is about 0.04.
- **Seeds:** the comparison methods have 1 seed each; only the baseline and BRRC have 3.
- **FoSp inference is stochastic:** the official code samples `np.random.randn`, which moves results by about 0.001 mIoU.
- **BRRC is not a new algorithm.** It is a controlled empirical study of known components.

## References

Pesonen et al., WACV 2025 · Xu et al., PIDNet, CVPR 2023 · Kirillov et al., SAM, ICCV 2023 · Yao et al., FoSp, AAAI 2024 ·
Yao et al., DSA, ECCV 2024 · Xie et al., SegFormer, NeurIPS 2021 · Cheng et al., Mask2Former, CVPR 2022 · Li et al.,
MultiNatSmoke, WACV 2026 · Salehi et al., Tversky loss, 2017.
The full list is in [`paper/README.md`](paper/README.md) and in the report.
