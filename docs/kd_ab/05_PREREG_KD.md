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

## Phần B — CHỐT ngày 07/12/2026 (trước khi chạy student KD đầu tiên)

Viết trước khi có bất kỳ kết quả student nào. Code: `research_extension/kd/kd_student.py`, kiểm thử `test_kd_student.py`. Mọi thay đổi sau ngày này phải ghi thành mục "Sửa đổi" có ngày và lý do.

### B7. Hàm loss và siêu tham số (cố định)
- Công thức như B2, với ε = 1e-4, τ = 2, **λ_KD = 20** (bằng hệ số của BCE đầu chính, để hai nguồn nhãn có cùng quy mô; giải quyết vấn đề 5 của B3 bằng cách ghi log riêng `L_kd` và `L_s` mỗi 20 batch). Không có trọng số |2p−1|^γ (trọng số đều; vấn đề 3 của B3).
- Căn cứ chọn siêu tham số (không có bài nào làm KD nhị phân từ teacher chéo cho khói, nên dựa vào bài gần nhất):
  - Structured KD (Liu et al., CVPR 2019 / TPAMI): trọng số KD theo pixel λ = 10, chọn để "các khoảng giá trị loss tương đương" → nguyên tắc dùng ở đây: λ_KD ngang hệ số đầu chính (20).
  - Channel-wise KD (Shu et al., ICCV 2021): τ = 4 trên logit; benchmark KD cho phân đoạn (arXiv 2309.03659): τ = 1–3 tốt tùy bộ dữ liệu → τ = 2 nằm trong khoảng đã dùng. Không nhân τ² (giữ đúng công thức B2) để KD không lấn át nhãn SAM khi teacher còn nhiễu.
  - Cảnh báo của arXiv 2309.03659: lợi ích KD có thể biến mất khi baseline được tinh chỉnh đúng → A0 chạy cùng máy, cùng cấu hình, 3 seed; không tinh chỉnh riêng cho student.
  - Kiểm tra an toàn (chỉ trên train/valid): nếu ở epoch 0 tỉ số λ_KD·L_kd / (20·L_s) nằm ngoài [0,1; 10] thì dừng, ghi mục "Sửa đổi" và chọn lại λ trên valid trước khi chạy tiếp.
- Kiểm tra bắt buộc: với λ_KD = 0 và không có luật vùng, loss và gradient bằng đúng FullModel gốc (unit test `test_lambda0_equals_upstream`).
- Cấu hình chung mọi nhánh (kể cả A0): cấu hình E0IN của vòng trước, **micro-batch 4, giới hạn 7 GB VRAM**, máy RTX 5060 Ti. Chọn checkpoint theo valid mIoU (quy tắc của bài báo, file `<exp>_miou.pt`).

### B8. Luật theo vùng (thay thế bảng B4)
| SAM | FoSp OOF (p > 0,5) | Xử lý |
|---|---|---|
| khói | khói | giữ nhãn cứng; KD trọng số 1 |
| nền | nền | giữ nhãn cứng; KD trọng số 1 |
| nền | khói, **trong bbox**, **thỏa điều kiện** | ứng viên SAM bỏ sót: BCE đầu chính và đầu phụ trọng số 0 tại pixel đó; KD trọng số 1 |
| nền | khói, không thỏa | giữ nhãn cứng; KD trọng số 1 (ngoài bbox mục tiêu KD ≈ 0 vì p̃ = p_T·B) |
| khói | nền | giữ nhãn SAM; KD trọng số 0 (FoSp không bao giờ xóa khói của SAM) |

Điều kiện (chọn bằng **valid**, không bằng test):
- **A4b – kề lõi (chạy chính):** pixel ứng viên nối được với khói SAM qua các pixel ứng viên khác, tối đa 64 bước giãn nở 3×3 ở 1080×1920. Nếu trong các bbox của ảnh SAM gần như không tô gì (< 1% diện tích bbox), mọi pixel ứng viên trong bbox đều được nhận (khói sớm không có lõi dày).
- **A4a – ổn định (tùy chọn, chỉ chạy nếu còn thời gian):** |p_T − p_T(lật ngang)| < 0,1 và cùng phía ngưỡng 0,5.
- Nếu chạy cả hai, nhánh có valid mIoU cao hơn (seed 42) là A4 chính thức và được chạy thêm seed 7, 2026; nhánh kia báo cáo như thí nghiệm phụ.

### B9. Thứ tự chạy
A0 s42 → A2 s42 → A3 s42 → A4b s42 → (A4a s42 nếu chạy) → A0 s7, A0 s2026 → A4 s7, A4 s2026. A1 (FoSp in-sample) và A5 (BRRC) không chạy trong vòng này vì thời gian; ghi là hạn chế.

### B10. Kiểm định thống kê (chốt trước khi chấm test)
- **Phép so chính duy nhất:** A4 (3 seed) với A0 (3 seed) trên 80 ảnh test (đánh giá dùng lại). Chỉ số chính: IoU khói trung bình theo ảnh; chỉ số phụ: recall, precision.
- Với mỗi ảnh, lấy trung bình IoU qua 3 seed của từng nhánh, rồi so ghép cặp theo ảnh:
  - khoảng tin cậy 95% của chênh lệch bằng **bootstrap ghép cặp** (10.000 lần lấy mẫu lại ảnh, seed 0);
  - **Wilcoxon signed-rank** hai phía cho p-value; mức ý nghĩa 0,05.
  - Báo cáo thêm tách AIFM / BFF và theo cỡ khói (nhỏ < 1%, vừa 1–10%, lớn > 10%), chỉ mô tả, không tính p-value.
- Các so sánh A2/A3/A4 với nhau và với A0 dùng **1 seed** và chỉ trên **valid**, báo cáo mô tả, không kết luận ý nghĩa thống kê.
- Hạn chế ghi sẵn: phần Boreal của test có video trùng với train, nên các ảnh không độc lập hoàn toàn.

### B11. Tập test ngoài Việt Nam (phụ, nếu kịp)
30–50 khung hình chọn ngẫu nhiên (seed 2026) từ tập **test** của WSDataset (IEC PTIT, giấy phép MIT), mặt nạ vẽ tay theo quy tắc viết trước, không nhìn dự đoán mô hình, khóa SHA-256 trước khi chấm. Báo cáo A0 với A4 như kiểm tra sơ bộ khả năng tổng quát, kèm khoảng tin cậy bootstrap; không dùng để chọn gì.

### Sửa đổi 07/12/2026 (21:50, trước khi có bất kỳ số liệu test nào của student)
- Thêm phép kiểm tra độ vững cho B10: **bootstrap theo cụm video** (lấy mẫu lại cả chuỗi camera AIFM / video UAV Boreal, 10.000 lần, seed 0), báo cáo cạnh bootstrap theo ảnh. Lý do: các khung hình cùng video gần như trùng nhau nên bootstrap theo ảnh có thể cho khoảng tin cậy quá hẹp. Phép so chính và mức ý nghĩa không đổi.
- Báo cáo valid (`research_extension/kd/kd_val_report.py`): chỉ mô tả; nhãn valid là nhãn SAM nên phần khói SAM bỏ sót bị tính là dương tính giả, tức valid đánh giá thấp đúng thứ KD muốn thêm vào. Không dùng valid để kết luận A4 tốt hơn A0.
- Chấm test (`research_extension/kd/kd_test_eval.py`): chạy một lần, chỉ khi người thực hiện tự tạo file `reports/kd/APPROVE_TEST_EVAL` sau khi đọc báo cáo valid; không xếp vào hàng đợi tự động.
- Đo tốc độ (`research_extension/kd/bench_speed.py`) trên GPU máy bàn, ghi rõ là cận trên, không phải số đo trên thiết bị biên.

### Sửa đổi 12/12/2026 (tối, trước khi train A5 và trước khi có bất kỳ số liệu test nào của student)
**Bối cảnh, ghi trung thực.** Nhánh A5 được đề xuất **sau khi** đã xem báo cáo valid của A0/A4b (`reports/kd/val_report_all`) và kết quả test của giai đoạn 2 (BRRC). Lý do: trên valid, A4b tăng recall (+0,0094) còn BRRC trên test tăng precision (+0,071), nên hai cơ chế có thể bù nhau. Vì vậy A5 là **phân tích thăm dò**; phép so chính duy nhất của B10 (A4b với A0) không đổi.

**Định nghĩa A5.** A4b cộng số hạng soft-Tversky của BRRC E2b: λ_T = 5, α = 0,3, β = 0,7 (giữ nguyên giá trị của giai đoạn 2, không chọn lại), tính trên đầu ra chính với nhãn SAM, **bỏ qua các pixel ứng viên của A4b** (trọng số BCE chính bằng 0) để số hạng này không phạt phần khói SAM bỏ sót mà giáo viên thêm vào. Mọi thiết lập khác giống hệt A4b: λ_KD = 20, τ = 2, luật vùng adjacency, micro-batch 4, giới hạn 7 GB, 50 epoch, checkpoint `<exp>_miou.pt`. Seed 42, 7, 2026. Code: `research_extension/kd/kd_student.py` (tham số `rc_lambda`, hàm `soft_tversky`), `add_kd_jobs.py --with-a5`; ba kiểm thử mới trong `test_kd_student.py` (λ_T = 0 giữ nguyên loss cũ; khớp công thức BRRC; pixel trọng số 0 không ảnh hưởng).

**Không được làm.** Không chạy biến thể A5 nào khác, không đổi λ_T, α, β, không chọn seed.

**Quy tắc chấm test (cố định từ bây giờ).** A5 được chấm trên 80 ảnh test **khi và chỉ khi** đủ 3 checkpoint, trong cùng một lần chạy `kd_test_eval.py` với A0 và A4b, bất kể kết quả valid của A5. Báo cáo A5 − A0 và A5 − A4b bằng cùng thống kê của B10 (bootstrap ghép cặp theo ảnh, bootstrap theo cụm video, Wilcoxon), gắn nhãn "thăm dò", không hiệu chỉnh đa so sánh. Nếu không đủ 3 seed trước 16/12/2026 thì A5 không được chấm test và được báo cáo là chưa hoàn thành; không chấm một phần.

**Quy tắc dừng (chỉ vì thời gian).** Nếu một seed chạy quá 24 giờ, dừng các seed A5 còn lại. Không dừng hay chạy tiếp dựa trên giá trị valid.

**Bộ test Việt Nam (bổ sung B11).** Mask đã khóa (SHA-256 bảng danh sách 45d5573cbbda67f1104e58672fe58d498b0910544d94739f000badc9ae2b6502), 40 ảnh, 10 chuỗi, 5 ảnh không có polygon. Chỉ số chính: IoU khói trung bình trên 35 ảnh có khói. Chỉ số phụ: IoU trên cả 40 ảnh theo quy ước Eq. 1 của [1] (ảnh trống và dự đoán rỗng thì IoU = 1), và tỉ lệ pixel dương tính trên 5 ảnh trống. Bootstrap theo chuỗi (10 cụm). So A4b với A0 (và A5 nếu đủ 3 seed, gắn nhãn thăm dò); chỉ mô tả, không dùng để chọn gì.

### Sửa đổi 12/12/2026 (tối, bổ sung, trước khi chạy bất kỳ mô hình nào trên bộ Việt Nam)
- Script chấm: `research_extension/kd/kd_vn_eval.py` (kiểm thử `test_kd_vn_eval.py`). Chạy một lần, cần file `reports/kd/APPROVE_TEST_EVAL`, và từ chối chạy nếu băm SHA-256 của bảng danh sách mask hoặc của bất kỳ mask nào khác giá trị đã khóa.
- Tiền xử lý giống pipeline test của [1]: ảnh RGB được đổi kích thước về 1080×1920, chuẩn hóa ImageNet; xác suất của đầu ra chính được đổi kích thước về kích thước gốc của khung hình (640×640) rồi lấy ngưỡng 0,5. Ảnh vuông bị kéo giãn sang 16:9 đúng như mô hình triển khai sẽ thấy; ghi là hạn chế.
- Đính chính quy ước chỉ số phụ: theo đúng code của [1], ảnh có mask rỗng được tính IoU = 1 bất kể dự đoán; dương tính giả trên 5 ảnh trống được đo riêng bằng tỉ lệ pixel dự đoán là khói.
- Bootstrap theo chuỗi chạy trên các khung có khói: 35 khung thuộc 9 chuỗi (chuỗi smoke_65 không còn khung có khói), không phải 10 cụm như ghi ở trên.

### Sửa đổi 13/12/2026 (tối, trước khi train AT và trước khi có bất kỳ số liệu test nào của student)
**Bối cảnh, ghi trung thực.** Nhánh đối chứng AT được thêm **sau khi** đã xem báo cáo valid của A5 (`reports/kd/val_report_a5`: A5 − A0 = +0,051 IoU trên valid, trung bình 3 seed). Câu hỏi AT trả lời: phần tăng của A5 đến từ chưng cất (KD) hay chỉ từ số hạng Tversky. Không có AT thì không tách được hai phần này. AT là **phân tích thăm dò**; phép so chính của B10 (A4b với A0) không đổi.

**Định nghĩa AT.** A0 cộng đúng số hạng soft-Tversky của A5: λ_T = 5, α = 0,3, β = 0,7, trên đầu ra chính với nhãn SAM, không KD, không luật vùng, không gán lại nhãn biên (BRRC với ρ = 0). Code: nhánh BRRC của `train_repro.py` (`--rc-lambda 5`, `br_rho` = 0), `add_kd_jobs.py --with-at`. Mọi thiết lập khác giống A0: micro-batch 4, giới hạn 7 GB, 50 epoch, checkpoint `<exp>_miou.pt`. Seed 42, 7, 2026. Khác biệt duy nhất với phần Tversky của A5: A5 bỏ qua pixel ứng viên của A4b; AT không có ứng viên nên tính trên mọi pixel.

**Không được làm.** Không chạy biến thể AT nào khác, không đổi λ_T, α, β, không chọn seed.

**Quy tắc chấm test.** Giống A5: AT được chấm trên 80 ảnh test và bộ Việt Nam **khi và chỉ khi** đủ 3 checkpoint, trong cùng một lần chạy với A0, A4b, A5, bất kể kết quả valid của AT. Báo cáo AT − A0 và A5 − AT bằng cùng thống kê của B10, gắn nhãn "thăm dò", không hiệu chỉnh đa so sánh. Thiếu seed trước lần chấm thì AT không được chấm và ghi là chưa hoàn thành.

**Quy tắc dừng (chỉ vì thời gian).** Nếu một seed chạy quá 24 giờ, dừng các seed AT còn lại. Không dừng hay chạy tiếp dựa trên giá trị valid.

### Sửa đổi 13–14/12/2026 (bộ test Việt Nam; trước khi chạy bất kỳ mô hình nào trên bộ này)
**Sửa nhãn 13/12.** Người vẽ A phát hiện bỏ sót một cột khói nhỏ ở chuỗi smoke_30 (cột riêng, thấy rõ hai mép) và vẽ bổ sung trên cả 4 khung; đồng thời chỉnh mép nhỏ ở smoke_02_frame_39, smoke_08_frame_862, smoke_08_frame_866 (IoU giữa mask cũ và mới 0,94–0,96). 33 khung còn lại không đổi. Nhãn vẽ nhầm tên `smoke2` được đổi thành `smoke` theo quy tắc một nhãn. Bản nhãn khóa ngày 12/12 lưu ở `_khoa_1212/json`. Mask được tạo lại bằng `json2mask.py` trên chính máy chứa dữ liệu; mã khóa mới `LOCKED_MANIFEST_SHA256` = 2abfb868008b11e33b8b770477a7a92dbb4baad504a30fe846aed4bf02a86861 (cũ: 45d5573c…6502). Từ 14/12 không sửa nhãn nữa.

**Người vẽ thứ hai.** Vẽ độc lập ngày 13/12 bằng Labelme 7.11.1, không dùng công cụ AI; đã xem một buổi làm mẫu thao tác có một polygon khói trên một khung dự phòng của cảnh smoke_30. Độ đồng thuận (IoU trung bình trên 35 khung cả hai cùng vẽ khói): 0,484 (trung vị 0,518); 5 khung người vẽ A để trống thì người vẽ B có vẽ. Nhãn của người vẽ B chỉ dùng để đo đồng thuận, không thay nhãn chuẩn.

**Thêm mô hình giai đoạn 2 (14/12).** Bộ Việt Nam chấm thêm BASE = baseline E0-IN-m3 (seed 42, 7, 2026) và BRRC = cấu hình BRRC đã khóa (E2b λ = 5 seed 42; BRRC-best seed 7, 2026), là bắt buộc (không có điều kiện đủ checkpoint). Phép so BRRC − BASE dùng cùng thống kê của B11 (bootstrap theo chuỗi), gắn nhãn "phương pháp giai đoạn 2"; không hiệu chỉnh đa so sánh. Lý do: BRRC là đóng góp phương pháp chính nhưng mới chỉ được chấm trên bộ test 80 ảnh đã dùng lại; bộ Việt Nam là kiểm tra ngoài duy nhất chưa dùng. Không thêm mô hình nào khác.

### Sửa đổi 14/12/2026 (tối, ba phân tích bổ sung; trước khi chạy bất kỳ mô hình nào trên bộ Việt Nam)
**Bối cảnh.** Viết lúc ~21:00 ngày 14/12, khi AT seed 2026 đang train lại. Chưa có kết quả nào của student, của FoSp hay của SAM trên bộ Việt Nam; `reports/test_results/` chưa có `kd_A4b_vs_A0.json` hay `kd_vn_external.json`. Ba phân tích dưới đây đều là **mô tả/thăm dò**: không dùng để chọn mô hình, ngưỡng hay siêu tham số; không thay đổi B10, B11 hay các sửa đổi trước. Mục đích: đặt kết quả của student vào ngữ cảnh chất lượng nhãn SAM, trục chính của bài.

**P1. Lỗi của nhãn SAM trên 80 ảnh test (`research_extension/analysis/sam_label_error_test.py`, CPU).** So mask SAM phát hành kèm [1] với mask vẽ tay (đã có con số tổng 0,636). Mỗi ảnh: IoU, precision, recall; diện tích khói (nhóm nhỏ < 1 %, vừa 1–10 %, lớn > 10 %); tỉ lệ pixel khói nằm trong hộp người gán (hộp có bao hết khói không); trong số pixel khói bị bỏ sót, tỉ lệ nằm trong 8 px quanh mask SAM (thiếu ở mép) so với xa hơn (bỏ sót cả vùng); tỉ lệ dương tính giả nằm ngoài mọi hộp. Gộp theo toàn bộ, nguồn (BFF/AIFM) và nhóm diện tích. Không đụng mô hình nào.

**P2. Chất lượng nhãn SAM trên bộ Việt Nam (`research_extension/analysis/sam_vn_quality.py`).** SAM ViT-H (`segment_anything` 1.0, `sam_vit_h_4b8939.pth`), ảnh RGB kích thước gốc, mỗi hộp YOLO của WSDataset là một prompt hộp, `multimask_output=False`, lấy hợp các mask; khung không có hộp cho mask rỗng. Chỉ số giống B11 (IoU chính trên 35 khung có khói; IoU 40 khung theo Eq. 1; tỉ lệ pixel dương trên 5 khung trống; theo chuỗi). Ý nghĩa: "nhãn SAM" đạt bao nhiêu trên miền mới, đặt cạnh trần đồng thuận người–người (0,484) và student. Trước đó chạy `--check-test`: cùng pipeline trên 80 ảnh test với hộp của bộ dữ liệu, báo IoU với mask tay và độ khớp với mask SAM phát hành, để biết pipeline của ta gần pipeline của [1] tới đâu. `--check-test` không chấm mô hình nào (giống con số 0,636 đã có) nên không cần file duyệt; phần Việt Nam cần `APPROVE_TEST_EVAL`, chạy một lần, kiểm tra mã khóa mask và băm nhãn hộp theo `vn_test_manifest.csv` nếu có. Mask SAM trên bộ Việt Nam **không bao giờ** được dùng làm nhãn chuẩn hay để sửa nhãn.

**P3. Teacher FoSp trên bộ Việt Nam (`research_extension/analysis/fosp_vn_eval.py`).** Ba mô hình FoSp cross-fitted đã tạo mục tiêu KD (fold 1/2/3, checkpoint iter 57000/69000/66000, kiểm SHA-256 với `reports/kd/maps_oof_f{k}.json`). Checkpoint FoSp train trên toàn bộ tập train (dòng FoSp 0,613 trên test) không còn, nên không dùng; ghi là hạn chế. Báo từng fold và tổ hợp (trung bình xác suất); con số chính là tổ hợp ở ngưỡng 0,5 (cùng ngưỡng với student); ngưỡng 0,4 của config FoSp báo kèm. Inference giống `predictors.py:fosp`, cố định RNG mỗi khung. Cần `APPROVE_TEST_EVAL`, chạy một lần. Nếu không dựng được môi trường mmcv trên máy chấm thì ghi "không chạy được", không thay bằng gì khác.

**Thứ tự hàng đợi.** Sau báo cáo valid của AT: P1, `--check-test` của P2, rồi một bước chờ file `APPROVE_TEST_EVAL` (do tác giả tự tạo, tối đa 72 giờ), rồi `kd_test_eval`, `kd_vn_eval`, P2 (Việt Nam), P3. Sửa lỗi bộ chạy: job dạng script có điều kiện `ext:` trước đây bị đánh dấu bỏ qua ngay cả khi file duyệt có mặt; nay các job chấm test chờ bước `wait_approve`.

### Sửa đổi 14/12/2026 (21:50, mở rộng bộ test Việt Nam lên ~100 ảnh; trước khi chạy bất kỳ mô hình nào trên ảnh Việt Nam)
**Bối cảnh.** Chưa có file `APPROVE_TEST_EVAL`; chưa mô hình nào (student, FoSp, SAM) được chạy trên ảnh Việt Nam. Lý do mở rộng: 35 khung có khói thuộc 9 chuỗi cho khoảng tin cậy quá rộng. Theo thẻ dữ liệu Kaggle, WSDataset chia train/test theo đoạn video (test: 10 đoạn có khói, 16 đoạn không khói); VN-40 đã dùng cả 10 đoạn có khói của tập test, nên ảnh mới có khói phải lấy từ các đoạn của tập train WSDataset.

**Quy tắc chọn 60 ảnh mới (cố định từ bây giờ, chạy bằng script, seed 2026, không chọn bằng mắt).**
- 50 khung có khói: từ các đoạn có khói của tập **train** WSDataset, có ít nhất một hộp không rỗng. Loại mọi đoạn thuộc cùng **bản ghi gốc** (cùng mã camera và cùng ngày–giờ bắt đầu trong tên tệp) với bất kỳ khung nào của VN-40. Xáo các bản ghi gốc còn lại theo seed 2026; mỗi bản ghi lấy tối đa 2 đoạn, mỗi đoạn 1 khung ngẫu nhiên, đến khi đủ 50.
- 10 khung không khói: từ 10 đoạn không khói ngẫu nhiên (seed 2026) của tập **test** WSDataset, mỗi đoạn 1 khung.
- Người vẽ A vẽ theo đúng quy tắc của VN-40 (Labelme, một nhãn `smoke`, không dùng công cụ AI, không xem bất kỳ dự đoán mô hình nào). Mask tạo bằng `json2mask.py` trên máy chấm; khóa SHA-256 bảng danh sách trước khi chạy bất kỳ mô hình nào.

**Cách báo cáo.** VN-100 (= VN-40 + 60 mới) là tập chính cho mọi phân tích Việt Nam (B11, P2, P3); bootstrap theo bản ghi gốc. VN-40 vẫn được báo cáo đúng như đăng ký ban đầu, không bỏ. Ảnh không khói chỉ vào chỉ số tỉ lệ pixel dương tính giả và IoU theo Eq. 1. Mọi mô hình phần A chấm trên VN-100 trong **một** lần chạy, sau khi khóa mask.

**Phần B (thích nghi Việt Nam, tùy chọn, tách biệt).** Chỉ bắt đầu sau khi phần A chấm xong. Train trên tập train WSDataset với nhãn mask SAM sinh từ hộp, sau khi loại mọi bản ghi gốc có mặt trong VN-100. Hai nhánh 3 seed: B1 chỉ dữ liệu Việt Nam; B2 tinh chỉnh từ baseline E0-IN-m3. Chi tiết (lấy mẫu khung, lịch học, chọn checkpoint trên valid tách theo bản ghi) sẽ được ghi trong một sửa đổi riêng trước khi train. Nếu không đủ thời gian, phần B được ghi là không thực hiện; kết luận phần A không phụ thuộc phần B.

### Sửa đổi 14/12/2026 (21:55, thứ tự chấm Việt Nam; thay thế phần "Cách báo cáo" của sửa đổi 21:50)
Tác giả quyết định chấm phần A trên VN-40 ngay đêm 14/12 (khi AT seed 2026 train xong), trước khi vẽ 60 ảnh mới. Do đó: **VN-40 là kết quả chính** của mọi phân tích Việt Nam (đúng như B11 ban đầu và các sửa đổi 13–14/12). VN-100 (quy tắc chọn ảnh giữ nguyên như sửa đổi 21:50) là **kết quả bổ sung**, chấm sau khi 60 ảnh mới được vẽ và khóa; báo cáo cả hai, ghi rõ thứ tự (60 ảnh được vẽ sau khi đã thấy kết quả VN-40). Người vẽ không xem ảnh dự đoán của mô hình khi vẽ 60 ảnh mới. Không bỏ kết quả VN-40 trong bất kỳ trường hợp nào. File `APPROVE_TEST_EVAL` được tạo theo yêu cầu trực tiếp của tác giả trong cuộc trò chuyện lúc 21:53 ngày 14/12/2026.
