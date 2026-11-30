# 05 — Đăng ký trước (pre-registration) cho nghiên cứu a + b

Viết ngày 30/11/2026, **trước khi** có bất kỳ kết quả nào của teacher OOF. Phần A có hiệu lực ngay (đã cài vào code). Phần B phải được chốt và commit **trước khi** chạy student KD đầu tiên. Mọi thay đổi sau khi đã thấy kết quả phải ghi thành một mục "Sửa đổi" có ngày và lý do, không xóa bản cũ.

## Phần A — Teacher FoSp cross-fitted và cổng G0 (có hiệu lực)

### A1. Chia fold
- K = 3, chia **theo nhóm ghi hình** (chuỗi AIFM / video Boreal), phân tầng theo nguồn, gán tham lam theo kích thước nhóm, hòa → fold nhỏ hơn. Tất định, không có seed.
- File kết quả: `data/manifests/oof_folds_P_K3.csv` (đã commit). Máy nào chạy lại `make_oof_folds.py` cũng phải ra **đúng file này**; nếu khác, `night_run_kd.ps1` dừng.
- Chỉ chia tập train (3.252 ảnh). Valid (701) và test (80) không bị đụng.

### A2. Huấn luyện teacher cho từng fold
- Config: `configs/fosp_P.py` (đã dùng cho FoSp vòng trước), chỉ đổi 3 dòng: `data_root` (máy đang chạy), danh sách train = các fold khác, `work_dir`. Script kiểm tra đúng 3 chỗ được thay.
- Seed 2077 (như FoSp vòng trước), 40.000 lượt cập nhật, micro-batch 2 × tích lũy 3, chọn checkpoint theo mF-β trên **valid chính thức** (quy tắc gốc của FoSp).
- Thư viện trên máy 5060 Ti là bộ cu128 (Python 3.10, torch 2.7.1), khác máy 3050 (cu118). Ghi nhận như một sai khác môi trường.

### A3. Bản đồ teacher
- Mỗi teacher fold k chỉ dự đoán ảnh của fold k (ảnh nó chưa thấy).
- Quy trình suy luận = `predictors.py:fosp` (chính code chấm điểm có khóa đã dùng). Cố định `np.random.seed(0)` và `torch.manual_seed(0)` trước mỗi ảnh vì FoSp tự lấy mẫu ngẫu nhiên khi dự đoán.
- Lưu PNG 8 bit ở 1080×1920, giá trị = round(255·p); sai số lượng tử ≤ 0,002. Lưu ý: p = 0,5 được lưu thành 128/255 = 0,502 nên tính là dương ở ngưỡng p > 0,5.

### A4. Định nghĩa G0 (so FoSp với SAM, chỉ trên train)
Tính ở 1080×1920; mask SAM resize nearest; ảnh không có mask SAM coi như mask rỗng (giống loader gốc).
- `iou_mean_img` = trung bình IoU([p > 0,5], SAM) trên các ảnh có |hợp| > 0.
- `soft_frac` = |0,2 < p < 0,8| / |SAM ∪ [p > 0,5]|, gộp mọi ảnh.
- Báo cáo thêm: `pred_outside_box`, `cand_fn_in_box` (= |SAM = 0 ∧ p > 0,5 ∧ trong bbox| / |SAM = 1|), `cand_rev` (= |SAM = 1 ∧ p < 0,5| / |SAM = 1|), IoU theo cỡ khói (nhỏ < 1%, vừa 1–10%, lớn > 10% diện tích ảnh), tách AIFM / BFF.

### A5. Luật quyết định (chỉ áp dụng cho G0 trên **toàn bộ** bản đồ OOF, file `reports/kd/G0_oof.json`)
- **GO** nếu `iou_mean_img` < 0,95 **và** `soft_frac` ≥ 0,01.
- **STOP** nếu không: teacher gần như chép SAM, hoặc gần như không có thông tin mềm. Khi STOP, hướng b dừng; đề tài quay về hướng a thuần (dùng chính độ tin cậy của student hoặc biến thể prompt SAM) và báo cáo G0 như một kết quả.
- G0 in-sample (checkpoint FoSp cũ) và G0 của từng fold riêng lẻ **chỉ để tham khảo**, không dùng để quyết định.
- Hai ngưỡng 0,95 và 1% là lựa chọn của nhóm từ bản nháp 30/10, không phải chuẩn khoa học. G0 chỉ nói FoSp *khác* SAM bao nhiêu, **không** nói FoSp đúng hơn SAM.

### A6. Thứ tự chạy (configs/queue.json)
`kd_maps_insample` → `kd_g0_insample` → (`train_FoSp_oof_f{k}` → `kd_maps_oof_f{k}` → `kd_g0_oof_f{k}`) × 3 → `kd_g0_oof` → `train_A0rerun`.
`train_A0rerun` = baseline PIDNet-S (cấu hình E0IN_m3, seed 42) chạy lại trên máy mới, để student KD sau này được so với baseline **cùng máy, cùng thư viện**.

## Phần B — Student KD (chưa chốt; phải chốt trước khi train student)

### B1. Câu hỏi nghiên cứu
Student PIDNet-S có học được phần khói SAM bỏ sót nhờ FoSp, mà không học theo lỗi của FoSp, không?

### B2. Bản nháp hàm loss (từ `reports/HYBRID_KD_FRAMEWORK.md`, đã sửa lỗi số học)
```
y   = mask SAM (0/1),  p_T = xác suất FoSp OOF,  B = hợp các bbox,  z = logit đầu chính của student
p̃  = clamp(p_T · B, ε, 1 − ε)                 (ε cần chốt, ví dụ 1e-4; tránh logit(0) = −∞)
q   = σ(logit(p̃) / τ)                         (τ = 2)
w   = trọng số theo vùng (B4)
L_KD    = Σ w · BCE(σ(z / τ), q) / Σ w
L_total = L_WACV + λ_KD · L_KD   (+ λ_T · Tversky nếu là biến thể có BRRC)
```

### B3. Năm vấn đề phải giải quyết trước khi chốt (theo bản thẩm định 31/10)
1. logit(0) và logit(1) vô hạn → clamp ε, có unit test NaN/Inf.
2. BCE theo SAM và KD kéo ngược nhau ở chỗ SAM = 0 mà FoSp = khói → cần luật ai thắng (B4).
3. Trọng số |2p − 1|^γ giảm ảnh hưởng đúng ở vùng không chắc (khói mỏng) → phải có ablation trọng số đều.
4. Ngoài bbox, KD ép về nền rất mạnh → kiểm tra bbox có bao đủ khói không (đã có số: SAM chỉ 1–5% ngoài bbox).
5. Hệ số loss (20 cho BCE chính, 1 cho KD) chưa hiệu chỉnh → log riêng từng loss và chuẩn gradient.

### B4. Luật theo vùng (đề xuất, cần chốt ngưỡng)
| SAM | FoSp OOF | Xử lý đề xuất |
|---|---|---|
| khói | khói | giữ nhãn cứng; KD bổ trợ |
| nền | nền | giữ nhãn cứng |
| nền | khói, ổn định, **trong bbox** | ứng viên SAM bỏ sót: **nới** BCE nền, để KD dẫn |
| khói | nền | không xóa nhãn SAM; giảm trọng số KD |
| bất kỳ | không ổn định | bỏ KD ở pixel đó |
"Ổn định" có thể đo bằng độ lệch giữa dự đoán trên ảnh gốc và ảnh lật ngang; cần chốt.

### B5. Ablation (mỗi bước chỉ chạy khi bước trước hợp lệ trên **valid**)
| ID | Cấu hình | Trả lời câu hỏi |
|---|---|---|
| A0 | PIDNet-S + L_WACV (baseline, chạy lại trên máy mới) | mốc |
| A1 | A0 + KD từ FoSp **in-sample** | teacher thiên lệch có hại không |
| A2 | A0 + KD từ FoSp **OOF** | cross-fitting có giúp không |
| A3 | A2 + ràng buộc bbox | bbox có giúp không |
| A4 | A3 + luật theo vùng (B4) | **đề xuất chính** |
| A5 | A4 + BRRC Tversky | có cộng dồn với vòng trước không |

Seed: 42, 7, 2026 cho A0 và đề xuất chính; các bước trung gian 1 seed nếu thiếu thời gian (ghi rõ). Chọn checkpoint theo valid mIoU; không chọn gì bằng test. Test 80 ảnh đã dùng ở vòng trước → báo cáo là **đánh giá dùng lại**, kèm kiểm định ghép cặp theo seed.

### B6. Không được làm
- Không chọn λ, τ, ngưỡng, luật vùng bằng test.
- Không nói FoSp đúng hơn SAM chỉ vì G0 cho thấy hai bên khác nhau.
- Không gọi đây là "phương pháp hoàn toàn mới".
