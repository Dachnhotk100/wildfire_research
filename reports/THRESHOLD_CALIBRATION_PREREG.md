# Hiệu chỉnh ngưỡng quyết định trên validation — đăng ký trước

Ngày: 2026-10-31, **trước** khi chạy bất kỳ phép đo nào. Vòng cải tiến ngắn hạn (phương pháp 1 trong danh sách đề xuất 2026-10-31). Không train lại; chỉ thay ngưỡng `sigmoid(p) > t` của các checkpoint đã có.

## Mô hình (checkpoint chính đã đăng ký ở các vòng trước, không đổi)

| Tên | Checkpoint |
|---|---|
| PIDNet-S tái thực nghiệm (E0-IN, s42) | `experiments/E0IN_P_pidnet_s_seed42/checkpoints/E0IN_P_pidnet_s_seed42_miou.pt` |
| Baseline 5 GB (E0-IN-m3) s42 / s7 / s2026 | `experiments/E0IN_m3_P_pidnet_s_seed{42,7,2026}/checkpoints/*_miou.pt` |
| BRRC (E2b, Tversky λ=5) s42 / s7 / s2026 | `experiments/BRRC_E2b_lam5_P_pidnet_s_seed42/…_miou.pt`, `experiments/BRRC_best_P_pidnet_s_seed{7,2026}/…_miou.pt` |
| FoSp | `experiments/FoSp_P_seed2077/best_mf_beta_iter_75000.pth` |
| SegFormer-B2 | `experiments/SegFormerB2_P_seed42/checkpoints/SegFormerB2_P_seed42_best.pt` |
| Mask2Former Swin-T | `experiments/Mask2FormerSwinT_P_seed42/checkpoints/Mask2FormerSwinT_P_seed42_best.pt` |

DSA đã loại khỏi so sánh chính (2026-10-30) → không hiệu chỉnh.

## Quy tắc (cố định)

- Dữ liệu chọn ngưỡng: **validation Protocol P (701 ảnh, nhãn SAM)**, đúng pipeline đọc dữ liệu của evaluator (WFSeg, 1080×1920); ảnh không có mask SAM = mask rỗng (như khi train).
- Lưới ngưỡng: t ∈ {0.05, 0.10, …, 0.95} (19 giá trị).
- Tiêu chí: **mean IoU theo ảnh** (paper Eq. 1; GT rỗng → IoU = 1) — cùng định nghĩa với chỉ số test.
- Chọn t* = argmax; nếu chênh < 1e-4 so với giá trị lớn nhất → chọn t gần 0.5 nhất.
- Mỗi checkpoint có t* riêng. Đồng thời báo cáo t* dùng chung cho mỗi phương pháp (argmax của trung bình các seed) để tham khảo.
- FoSp suy luận ngẫu nhiên (`np.random.randn` trong FOSP_main.py) → cố định `np.random.seed(0)` trước mỗi ảnh, cả khi hiệu chỉnh lẫn khi chấm test.

## Đánh giá test

- **Một lần**, khóa SHA-256 mới (`R2_THRESHOLD`), trên 80 mask vẽ tay (P_all, BFF, AIFM), mỗi mô hình chấm ở **cả t = 0.5 (gốc) và t*** để so trực tiếp.
- Kiểm tra toàn vẹn: số ở t = 0.5 của mô hình PIDNet phải trùng số đã khóa trước đây (cùng checkpoint, cùng evaluator).
- **Tập test đã được dùng ở vòng 1** → kết quả là đánh giá dùng lại (reused test), ghi rõ trong báo cáo.
- Tiêu chí "có lợi": mean test mIoU (3 seed) ở t* > ở 0.5 cho BRRC và baseline; báo cáo cả trường hợp giảm.
- Hạn chế đã biết: val dùng nhãn SAM (bảo thủ, recall thấp so với mask vẽ tay) → t* có thể lệch so với tối ưu trên mask vẽ tay.
