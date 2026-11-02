# Báo cáo cuối — Tái thực nghiệm WACV 2025 và nghiên cứu BRRC-Loss

Ngày: 2026-10-30. Mọi số liệu test lấy từ các khóa đánh giá một lần (`reports/locks/*.json`, `reports/test_results/*.json`); số validation từ `experiments/*/epochs.csv`. Toàn bộ lần chạy (kể cả lỗi, dừng giữa chừng) ở `reports/EXPERIMENT_LEDGER.csv`.

Quy ước trình bày: tách rõ **(a) số do paper công bố**, **(b) số tái thực nghiệm**, **(c) số của phương pháp đề xuất**. Chỉ dùng **Protocol P** (split chính xác của WACV 2025: train 3252 / val 701 / test 80 ảnh mask thủ công = 40 Boreal + 40 AIFM). Protocol B (Boreal Subset C 1184/248/40) đã chuẩn bị manifest nhưng **không có lần chạy nào** → không có bảng trộn hai protocol. Chỉ số chính: mean IoU theo ảnh của lớp khói (Eq. 1 của paper, ngưỡng 0.5; ảnh không có khói và dự đoán rỗng = 1).

## 1. Tóm tắt

1. **Tái thực nghiệm thành công.** Checkpoint chính thức của tác giả cho đúng tới 3 chữ số mọi chỉ số Bảng 2/4/8. Train lại PIDNet-S theo đúng quy trình tác giả (khởi tạo ImageNet) đạt test mIoU **0.608** so với **0.594** công bố — trong nhiễu giữa lần chạy.
2. **Code phát hành không tái lập được paper (0.474)**; nguyên nhân đã xác định bằng pháp y checkpoint: khởi tạo ImageNet bị tắt trong code; learning rate thật là 1e-4 (paper ghi 1e-3; chứng minh bằng tái hiện đúng-bit AdamW weight decay); boundary loss ≡ 0 trong cả code lẫn checkpoint.
3. **So sánh với 4 phương pháp** trên cùng split/nhãn/evaluator: FoSp 0.613 (ngưỡng 0.4 của config gốc), PIDNet-S baseline 5 GB 0.584, Mask2Former 0.571, SegFormer-B2 0.485 (mỗi phương pháp 1 seed). DSA được loại khỏi so sánh chính (quyết định 2026-10-30: không có code gốc, chỉ là bản cài đặt lại); kết quả của nó vẫn được giữ ở §3.1 và trong ledger.
4. **BRRC** (biến thể được chọn theo validation = E2b, chỉ thành phần Tversky λ=5): test mIoU trung bình 3 seed **0.612 ± 0.015** so với baseline cùng cấu hình **0.588 ± 0.004** (+0.024). Đạt vế mIoU của tiêu chí đăng ký trước; **không** đạt vế "recall tăng đồng thời" (+0.001). Cải thiện đến từ **precision** (+0.071) và tập **AIFM** (+0.054), không phải recall như giả thuyết thiết kế. Với 3 seed, Welch t-test p = 0.10 → chưa có ý nghĩa thống kê ở mức 0.05.
5. **Kết quả âm**: thành phần boundary-reliability (E1a/E1b) không cải thiện validation và làm giảm khi kết hợp với Tversky (E3).

## 2. Giai đoạn 1 — Tái thực nghiệm (test, 80 ảnh)

| Hàng | Nguồn | mIoU | Boreal | AIFM | Acc | Prec | Rec | F1 |
|---|---|---|---|---|---|---|---|---|
| PIDNet-S (Bảng 2/4) | (a) paper | 0.594 | 0.689 | 0.498 | 0.960 | 0.891 | 0.645 | 0.707 |
| PIDNet-M / L (Bảng 2) | (a) paper | 0.606 / 0.594 | – | – | | | | |
| Pseudo-label SAM (Bảng 2) | (a) paper | 0.636 | – | – | 0.958 | 0.912 | 0.693 | 0.754 |
| 4 checkpoint chính thức + nhãn SAM | (b) chấm lại | khớp 0.000 mọi ô | | | | | | |
| E0: code phát hành nguyên trạng | (b) train lại | 0.474 | 0.738 | 0.210 | 0.966 | 0.678 | 0.524 | 0.561 |
| **E0-IN: + khởi tạo ImageNet như tác giả** | (b) train lại | **0.608** | 0.697 | 0.518 | 0.960 | 0.877 | 0.656 | 0.719 |

Chi tiết: `reports/baseline_reproduction.md`, `reports/reproduction_gaps.md`, `reports/baseline_comparison.csv`. Phát hiện phụ: bài Sci. Data báo số của 80 ảnh như thể của 40 ảnh Boreal (SAM trên 40 ảnh Boreal = 0.646, không phải 0.636).

## 3. So sánh phương pháp (test, Protocol P, 1 seed mỗi phương pháp)

| Phương pháp | Cài đặt | mIoU | Boreal | AIFM | Prec | Rec | F1 |
|---|---|---|---|---|---|---|---|
| FoSp (AAAI 2024) — ngưỡng 0.4 (chính, theo config gốc) | code chính thức | **0.613** | 0.674 | **0.551** | **0.864** | **0.663** | **0.724** |
| FoSp — ngưỡng 0.5 (phụ) | | 0.600 | 0.659 | 0.539 | 0.868 | 0.635 | 0.712 |
| PIDNet-S baseline 5 GB (E0-IN-m3, seed 42) | như E0-IN, micro-batch 3 | 0.584 | 0.665 | 0.502 | 0.851 | 0.633 | 0.698 |
| Mask2Former Swin-T | công thức MultiNatSmoke | 0.571 | **0.694** | 0.448 | 0.850 | 0.604 | 0.674 |
| SegFormer-B2 | công thức MultiNatSmoke | 0.485 | 0.672 | 0.298 | 0.811 | 0.522 | 0.590 |

Checkpoint phụ (best val loss) đã đăng ký: baseline 5 GB 0.541.

Mức trung thành với nguồn gốc: PIDNet-S = repo chính thức (tái thực nghiệm đầy đủ, §2); FoSp = repo chính thức, config gốc, train trên dữ liệu Protocol P (chưa tái thực nghiệm trên dữ liệu gốc SmokeSeg; xem §6); SegFormer-B2 và Mask2Former = theo code Hugging Face của MultiNatSmoke (repo gốc NVlabs/detectron2 không chạy được trên Windows + PyTorch 2.4 không có trình biên dịch CUDA).

### 3.1 Phương pháp đã chạy nhưng loại khỏi so sánh chính

| Phương pháp | Lý do loại | mIoU | Boreal | AIFM | Prec | Rec | F1 |
|---|---|---|---|---|---|---|---|
| DSA (ECCV 2024) trên PIDNet-S | không có code gốc; ε Sinkhorn và vị trí embedding là giả định | 0.594 (phụ 0.602) | 0.693 | 0.496 | 0.829 | 0.666 | 0.706 | Nhiễu giữa lần chạy của PIDNet-S trên test ≥ 0.04 (hai checkpoint tác giả "đầy đủ" và "bỏ l2" có cùng phép tính nhưng 0.594 vs 0.633), nên chênh lệch < ~0.04 giữa các dòng một seed **không** được coi là khác biệt thật. FoSp (MiT-B3) nặng hơn đáng kể so với PIDNet-S (mạng real-time); FPS không đo được (thiếu phần cứng Jetson).

## 4. BRRC-Loss

Thiết kế và quy tắc đăng ký trước: `reports/BRRC_DESIGN_PREREGISTRATION.md`, `reports/FINAL_EVALUATION_LOCK.md`. Mọi lựa chọn (ρ*, λ*, BRRC-best) do hàng đợi tự động thực hiện **chỉ theo val batch-mIoU**; sự kiện chọn được ghi trong `reports/queue_status.json`.

### 4.1 Validation (701 ảnh, nhãn SAM) — cơ sở chọn biến thể

| Run | Thành phần | Seed | best val mIoU | Rec | Prec | F1 |
|---|---|---|---|---|---|---|
| Baseline E0-IN-m3 | – | 42 / 7 / 2026 | 0.527 / 0.527 / 0.529 (TB **0.528 ± 0.001**) | 0.616 / 0.635 / 0.658 | 0.763 / 0.738 / 0.736 | 0.644 / 0.641 / 0.656 |
| E1a | BR ρ = 0.10 | 42 | 0.507 | 0.632 | 0.803 | 0.629 |
| E1b | BR ρ = 0.25 | 42 | 0.520 | 0.626 | 0.745 | 0.637 |
| E2a | Tversky λ = 1 | 42 | 0.553 | 0.696 | 0.760 | 0.682 |
| **E2b** | **Tversky λ = 5** | 42 | **0.587** | 0.700 | 0.788 | 0.711 |
| E3 | BR ρ=0.25 + Tversky λ=5 | 42 | 0.561 | 0.663 | 0.768 | 0.687 |
| BRRC-best (= E2b) | Tversky λ = 5 | 7 / 2026 | 0.575 / 0.558 (TB 3 seed **0.573 ± 0.015**) | | | |

Chọn: ρ* = 0.25 (E1b), λ* = 5 (E2b); BRRC-best = **E2b** (E3 thấp hơn E2b).

### 4.2 Test — tất cả run BRRC (khóa `FINAL_BRRC`, checkpoint chính = best val mIoU)

| Run | Seed | mIoU | Boreal | AIFM | Prec | Rec | F1 | mIoU (ckpt phụ) |
|---|---|---|---|---|---|---|---|---|
| E1a | 42 | 0.617 | 0.712 | 0.521 | 0.851 | 0.683 | 0.724 | 0.557 |
| E1b | 42 | 0.608 | 0.698 | 0.519 | 0.815 | 0.713 | 0.721 | 0.582 |
| E2a | 42 | 0.571 | 0.628 | 0.514 | 0.860 | 0.638 | 0.689 | 0.607 |
| E2b | 42 | 0.624 | 0.689 | 0.559 | 0.902 | 0.672 | 0.743 | 0.608 |
| E3 | 42 | 0.614 | 0.673 | 0.554 | 0.886 | 0.673 | 0.727 | 0.614 |
| BRRC-best | 7 | 0.595 | 0.681 | 0.509 | 0.885 | 0.661 | 0.715 | 0.628 |
| BRRC-best | 2026 | 0.616 | 0.689 | 0.544 | 0.912 | 0.643 | 0.731 | 0.605 |

E3: checkpoint chính và phụ trùng nhau (cùng epoch). Thứ hạng trên test của các run một seed (ví dụ E1a 0.617 dù val thấp nhất) **không** được dùng để chọn lại — chỉ minh họa rằng val (nhãn SAM) và test (mask thủ công) không đồng nhất, và nhiễu một seed lớn.

### 4.3 So sánh đăng ký trước: BRRC-best vs baseline, 3 seed mỗi bên (test)

| Chỉ số (ckpt chính) | Baseline E0-IN-m3 (42/7/2026) | BRRC-best E2b (42/7/2026) | Chênh lệch | Welch p |
|---|---|---|---|---|
| **mIoU P_all** | **0.588 ± 0.004** (0.584 / 0.588 / 0.592) | **0.612 ± 0.015** (0.624 / 0.595 / 0.616) | **+0.024** | 0.10 |
| Precision | 0.829 ± 0.021 | 0.900 ± 0.014 | +0.071 | 0.013 |
| Recall | 0.658 ± 0.029 | 0.659 ± 0.015 | +0.001 | 0.97 |
| F1 | 0.700 ± 0.003 | 0.730 ± 0.014 | +0.030 | 0.06 |
| mIoU Boreal | 0.692 ± 0.030 | 0.686 ± 0.005 | −0.006 | 0.77 |
| mIoU AIFM | 0.484 ± 0.022 | 0.538 ± 0.026 | +0.054 | 0.05 |

Checkpoint phụ (best val loss): mIoU 0.573 ± 0.028 → 0.613 ± 0.012 (+0.040, p = 0.11); recall 0.611 → 0.658 (+0.048, p = 0.08).

**Kết luận theo tiêu chí đăng ký trước** ("TB test mIoU của BRRC-best (3 seed) cao hơn TB baseline (3 seed), chênh lệch lớn hơn độ lệch chuẩn giữa seed; recall tăng đồng thời"):
- Vế mIoU: **đạt** (+0.024 > 0.015 và > 0.004).
- Vế recall: **không đạt một cách có ý nghĩa** ở checkpoint chính (+0.001); có tăng ở checkpoint phụ (+0.048, p = 0.08).
- Ý nghĩa thống kê: với n = 3, p = 0.10 → **chưa đủ bằng chứng** ở mức 0.05.
- Cơ chế: giả thuyết thiết kế (Tversky β > α → tăng recall trên nhãn SAM bảo thủ) **không được xác nhận**; lợi ích quan sát được là **tăng precision**, tập trung ở AIFM (khói nhỏ/xa, nền phức tạp). Một giải thích khả dĩ (chưa kiểm chứng): số hạng Tversky theo ảnh phạt mạnh dự đoán dương sai trên ảnh không có/ít khói.
- Không tuyên bố BRRC là thuật toán mới: là tổ hợp kỹ thuật có tiền lệ (Tversky 2017; trọng số độ tin cậy biên kiểu SVLS); phần boundary-reliability cho kết quả âm.

So với các phương pháp ngoài (một seed, đọc thận trọng): BRRC-best trên PIDNet-S (0.612 TB 3 seed) ngang FoSp MiT-B3 (0.613), cao hơn Mask2Former (0.571), SegFormer-B2 (0.485).

### 4.4 Vòng 2 — hiệu chỉnh ngưỡng quyết định (2026-10-31; **tập test dùng lại**)

Đăng ký trước: `reports/THRESHOLD_CALIBRATION_PREREG.md`. Không train lại; ngưỡng t* cho từng checkpoint chọn trên **validation** (lưới 0.05–0.95, tối đa hóa mean IoU theo ảnh) — `reports/threshold_calibration_val.json`. Test chấm **một lần** dưới khóa `R2_THRESHOLD` (`reports/test_results/R2_THRESHOLD.json`, bảng `reports/R2_threshold_test_summary.csv`). Kiểm tra toàn vẹn: số ở t = 0.5 của 9 checkpoint PIDNet/SegFormer/Mask2Former trùng chính xác các khóa trước; FoSp lần này cố định `np.random.seed(0)` mỗi ảnh (0.4: 0.6123 vs 0.6134 lần chấm trước không cố định seed → dao động do lấy mẫu ngẫu nhiên ≈ 0.001).

| Mô hình (P_all, 80 ảnh) | t* (val) | mIoU @0.5 (hoặc 0.4 với FoSp) | mIoU @t* | Δ |
|---|---|---|---|---|
| Baseline 5 GB (3 seed) | 0.40 / 0.30 / 0.30 | 0.588 ± 0.004 | **0.597 ± 0.003** | +0.009 |
| **BRRC (3 seed)** | 0.55 / 0.25 / 0.40 | 0.612 ± 0.015 | **0.624 ± 0.006** | +0.012 |
| PIDNet-S tái thực nghiệm (E0-IN, 1 seed) | 0.35 | 0.608 | 0.630 | +0.023 |
| FoSp (1 seed) | 0.35 | 0.612 (0.4) | 0.617 | +0.005 |
| Mask2Former (1 seed) | 0.25 | 0.571 | 0.625 | +0.054 |
| SegFormer-B2 (1 seed) | 0.25 | 0.485 | 0.561 | +0.076 |

- BRRC vs baseline, cả hai ở t*: mIoU **+0.027 (Welch p = 0.005)**, F1 +0.030 (p < 0.001), precision +0.109 (p = 0.03), recall −0.031 (p = 0.33); AIFM mIoU +0.068 (p = 0.07), Boreal −0.013 (p = 0.61).
- Hiệu chỉnh ngưỡng làm **độ lệch giữa seed của BRRC giảm từ 0.015 xuống 0.006** — phần lớn dao động ở 0.5 là do lệch hiệu chỉnh xác suất giữa các seed.
- Ngưỡng tối ưu thấp hơn 0.5 với hầu hết mô hình (nhãn SAM bảo thủ → mô hình đánh giá thấp xác suất khói); các mô hình 512 px (SegFormer, Mask2Former) lợi nhiều nhất.
- Không phải mọi checkpoint đều lợi: BRRC s42 (t* = 0.55) giảm 0.624 → 0.619 trên test.
- **Giới hạn**: test 80 ảnh đã được xem ở vòng 1 → đây là đánh giá dùng lại, có thể lạc quan; t* chọn trên val nhãn SAM.

## 5. Sai khác so với paper và giới hạn

| # | Sai khác / giới hạn | Ảnh hưởng |
|---|---|---|
| 1 | GPU 6 GB, trần 5 GB: batch 16 = tích lũy gradient (micro 4 cho E0/E0-IN, micro 3 cho mọi run so sánh) → BatchNorm thấy ≤ 4 ảnh | Baseline 5 GB 0.584–0.592 vs E0-IN 0.608; mọi so sánh BRRC/DSA dùng cùng cấu hình micro 3 |
| 2 | Trọng số ImageNet PIDNet lấy từ bản chuyển đổi OpenMMLab (link gốc hỏng) | Xác minh tương ứng (cosine 0.964 với checkpoint tác giả) |
| 3 | DSA cài đặt lại (không có code); ε Sinkhorn và vị trí embedding là giả định | Ghi trong `PROTOCOL_LOCK.md` |
| 4 | SegFormer-B2 / Mask2Former theo công thức MultiNatSmoke 512×512 (không phải 1080×1920 như PIDNet) | Bất lợi cho khói nhỏ; AIFM của SegFormer thấp |
| 5 | FoSp: code chính thức + shim môi trường (mmcv 1.6.2, yapf, metric SmokeSeg, plugin MAT dùng nhánh PyTorch thuần); batch 6 = micro 2 × 3; resume không khôi phục RNG | Ghi trong `PROTOCOL_LOCK.md` |
| 6 | Mỗi phương pháp so sánh chỉ 1 seed; BRRC/baseline 3 seed | Kết luận so sánh ngoài chỉ mang tính tham khảo |
| 6b | **FoSp suy luận ngẫu nhiên**: code chính thức lấy mẫu `z = np.random.randn(...)` cho bộ sinh ảnh MAT ở mỗi lần dự đoán (`FOSP_main.py` dòng 173), evaluator không cố định seed numpy → điểm test FoSp (0.613) là một lần lấy mẫu. Phát hiện 2026-10-30 khi kiểm tra bản sao: cùng ảnh, cùng checkpoint, diện tích khói dự đoán 7.28% vs 7.11% giữa hai lần chạy | Độ dao động trên mIoU chưa định lượng (có thể đo trên val, không cần dùng lại test) |
| 7 | Val dùng nhãn SAM, test dùng mask thủ công → chọn theo val có thể thiên lệch | Đã nêu trong bản đăng ký trước; thấy rõ ở bảng 4.2 |
| 8 | Nhiều lần dừng/tiếp tục (yêu cầu người dùng, tắt máy) — resume đầy đủ trạng thái cho PIDNet/HF; mất tối đa một epoch dở dang mỗi lần | Ghi trong log và ledger; không ảnh hưởng phép tính |
| 9 | Tăng tốc không đổi kết quả: loader validation 2 worker; Mask2Former micro 1 → 2 (không có BN) | Đo và ghi trong `PROTOCOL_LOCK.md` |

## 6. Tái thực nghiệm FoSp trên SmokeSeg — đã hủy

Đã chuẩn bị (dữ liệu SmokeSeg chính thức, kiểm tra split, manifest `data/manifests/smokeseg_manifest.csv`, config `configs/fosp_SmokeSeg.py`) và train tới iter 3000/120000, rồi **hủy theo quyết định người dùng 2026-10-30**: mọi mô hình so sánh chỉ dùng Protocol P. Tập test SmokeSeg **chưa từng được chấm** (không có khóa, không có kết quả). Lần chạy dở giữ nguyên ở `experiments/FoSp_SmokeSeg_seed2077`.

## 7. Demo

`demo\demo.cmd [ảnh hoặc thư mục]` chạy 5 mô hình (PIDNet-S tái thực nghiệm, BRRC, FoSp, SegFormer-B2, Mask2Former) và lưu ảnh so sánh vào `demo\output\` (đỏ = khói dự đoán) kèm `summary.csv`. Ảnh mẫu trong `demo\images\` lấy từ tập **validation** (3 AIFM, 3 Boreal). Tự chuyển sang CPU khi GPU đang bận train.

## 8. Chưa tái lập / ngoài phạm vi

- Teacher BoxSnake và các hàng tương ứng Bảng 2 (không có code/checkpoint).
- Bảng 3 (FPS trên Jetson Orin NX + TensorRT): không có phần cứng.
- Bảng 6 (FESB, Croatia) và Bảng 7 (ảnh AIFM không khói): không có dữ liệu.
- Train lại PIDNet-M/L: không thực hiện (thời gian GPU); checkpoint M/L của tác giả đã chấm lại khớp.
- Protocol B: không chạy.

## 9. Toàn vẹn quy trình đánh giá

- Không đọc/hiển thị/thống kê mask test trong chuẩn bị và tuning; mỗi khóa test ghi SHA-256 của code, config, checkpoint, manifest; evaluator từ chối chạy lại. Một khóa sớm bị hủy do lỗi đường dẫn trước khi đọc dữ liệu test (`reports/STAGE1_TEST_LOCK.md`).
- Khóa `FINAL_BRRC`: 18 mô hình (9 run × 2 checkpoint), không thiếu mô hình nào (`missing_models_not_evaluated` rỗng).
- Sau khóa này không thay đổi BRRC để báo cáo lại trên cùng test; nghiên cứu tiếp theo cần tập đánh giá độc lập.

## 10. Tệp tham chiếu

`reports/PROTOCOL_LOCK.md` · `reports/data_integrity.md` · `reports/environment.md` · `reports/literature_review.md` · `reports/method_comparison.csv` · `reports/research_gap.md` · `reports/BRRC_DESIGN_PREREGISTRATION.md` · `reports/FINAL_EVALUATION_LOCK.md` · `reports/ablation_results.csv` · `reports/EXPERIMENT_LEDGER.csv` · `reports/STATUS_REPORT_tests.csv` · `reports/locks/` · `reports/test_results/`
