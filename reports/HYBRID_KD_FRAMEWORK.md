# Framework: Hybrid Teacher–Student (SAM + FoSp → PIDNet-S) cho phân đoạn khói cháy rừng từ UAV

Trạng thái: **bản nháp để thẩm định** (2026-10-30). Chưa chạy thí nghiệm nào; chưa phải bản đăng ký trước chính thức. Sau khi được duyệt, các mục §5–§8 được đóng băng thành bản đăng ký trước (giống `BRRC_DESIGN_PREREGISTRATION.md`) trước khi train.

---

## 1. Bài toán và bối cảnh

- **Nhiệm vụ**: phân đoạn khói (nhị phân) trên ảnh UAV/camera tháp, mô hình triển khai phải chạy real-time (PIDNet-S, 7.7M tham số).
- **Baseline**: Pesonen et al., WACV 2025 — teacher → student bằng **nhãn giả cứng**: bbox thủ công → SAM ViT-H → mask 0/1 → huấn luyện PIDNet. Đã tái thực nghiệm (test 0.608 vs 0.594 công bố).
- **Vòng 1 của dự án (BRRC)**: thêm số hạng Tversky (λ=5) vào loss của PIDNet-S → test 0.612 ± 0.015 vs baseline 0.588 ± 0.004 (3 seed; p = 0.10); cải thiện đến từ precision, không phải recall.
- **Dữ liệu (Protocol P, không đổi)**: train 3252 / val 701 ảnh với nhãn SAM; test 80 ảnh mask vẽ tay (40 Boreal + 40 AIFM). Bbox thủ công có sẵn cho ảnh train (`labels/*.xml`).

## 2. Ý tưởng

Học sinh PIDNet-S học **đồng thời** từ hai thầy có tính chất bổ sung:

| | Thầy 1 — SAM (nhãn cứng) | Thầy 2 — FoSp (nhãn mềm) |
|---|---|---|
| Loại | mô hình phân đoạn tổng quát, prompt bằng bbox | mô hình chuyên phân đoạn khói (MiT-B3 + Focus/Separation, AAAI 2024) |
| Đầu ra | mask 0/1 | xác suất 0–1 mỗi pixel |
| Đã biết | P 0.912 / R 0.693 so với mask vẽ tay (WACV, Bảng 2) → bảo thủ | đã train trên Protocol P train (vòng 1), checkpoint chọn theo val |
| Vai trò | giám sát chính (giữ nguyên loss của paper) | "dark knowledge": độ bất định, khói mỏng/nhỏ, vùng biên |

Chỉ học sinh được dùng khi suy luận → kích thước và tốc độ **không đổi**.

```
TRAIN (offline teacher)                                         INFERENCE
ảnh train ─► FoSp (một lần, lưu xác suất p_T) ─┐
bbox ─► SAM ─► mask y (có sẵn) ────────────────┼─► augmentation chung ─► PIDNet-S ─► loss      ảnh ─► PIDNet-S ─► mask
                                               └─(cùng phép biến đổi hình học cho y và p_T)
```

## 3. Giả thuyết (kiểm chứng được)

- **H1**: Student học thêm từ p_T có val mIoU cao hơn student chỉ học từ y (cùng cấu hình, cùng seed).
- **H2**: Lợi ích (nếu có) cộng thêm vào BRRC: BRRC + KD > BRRC trên val.
- **H3 (cơ chế)**: KD tăng **recall** trên khói nhỏ/mỏng (điều BRRC không làm được), đo trên val theo nhóm diện tích khói.
- Giả thuyết **bị bác bỏ** nếu: cổng G0 thất bại (§6), hoặc chênh lệch val < độ lệch chuẩn giữa seed của baseline, hoặc recall không tăng.

## 4. Mô hình và tín hiệu

- **Student**: PIDNet-S, khởi tạo ImageNet, cấu hình E0-IN-m3 giữ nguyên (AdamW 1e-4, wd 1e-2, 50 epoch, batch 16 = micro 3, pos_weight 2.5, augmentation của code WACV). Ba đầu ra: `out[0]` (nhánh P, phụ), `out[1]` (đầu chính), `out[2]` (biên).
- **Teacher**: FoSp, checkpoint `experiments/FoSp_P_seed2077/best_mf_beta_iter_75000.pth` (chọn theo val ở vòng 1), suy luận theo pipeline chính thức: resize giữ tỉ lệ về cạnh dài 512 (1080×1920 → 288×512), chuẩn hóa ImageNet, `sigmoid` → nội suy song tuyến về 1080×1920.
  - Lưu ý kỹ thuật: chuẩn hóa của FoSp (mean 123.675/116.28/103.53, std 58.395/57.12/57.375 trên thang 0–255) **trùng** chuẩn hóa ImageNet của student trên thang 0–1 → không cần chuyển đổi màu.
- **Teacher offline** (khuyến nghị): chạy FoSp **một lần** trên ảnh train **chưa augmentation**, lưu `p_T` dạng PNG uint8 (0–255) cùng độ phân giải 1080×1920. Khi train, `p_T` được ghép thành một kênh với mask và chịu **cùng** phép biến đổi hình học (lật, crop, xoay, perspective, erasing); phép biến đổi màu chỉ áp lên ảnh. Không sửa code gốc: dùng lớp con của `WFSeg` ghi đè `apply_random_augment` để xếp chồng thêm kênh `p_T`.
  - Phương án thay thế (online): chạy FoSp trên ảnh đã augmentation trong mỗi bước train — đồng bộ tuyệt đối nhưng chậm thêm ~50% (ước tính) và tốn VRAM.

## 5. Hàm loss

Ký hiệu: `z` = logit đầu chính của student (`out[1]` nội suy về 1080×1920), `σ` = sigmoid, `y` = mask SAM, `p_T` = xác suất của FoSp, `B` = mặt nạ bbox (1 trong mọi bbox thủ công của ảnh, 0 ngoài).

```
L = L_WACV(y)                        # 0.4·BCE(out0,y) + 20·BCE(out1,y) + 1·L_bd(≡0 trong code gốc) + 1·BAS   (giữ nguyên)
  + λ_T · Tversky(σ(z), y)          # BRRC vòng 1: α=0.3, β=0.7, λ_T=5 (chỉ ở biến thể KD2)
  + λ_KD · L_KD
L_KD = Σ_x w(x) · BCE( σ(z(x)/τ), q(x) ) / Σ_x w(x)
q(x) = σ( logit(p̃_T(x)) / τ )       # làm mềm bằng nhiệt độ τ
p̃_T(x) = p_T(x) · B(x)              # ràng buộc bbox: ngoài mọi bbox thì teacher không được nói "có khói"
w(x)   = |2·p̃_T(x) − 1|^γ           # trọng số tin cậy: pixel teacher lưỡng lự (≈0.5) đóng góp ít
```

Giá trị đề xuất (cố định trước, không tinh chỉnh trên test): **λ_KD = 1, τ = 2, γ = 1**. Nhân `τ²` theo quy ước Hinton et al. là tùy chọn với BCE nhị phân — chọn **không nhân** và ghi rõ.

Điểm cần thẩm định ở nguồn khác (xem §11): dạng KD cho phân đoạn nhị phân (BCE trên xác suất mềm vs KL trên 2 lớp — tương đương nhau với sigmoid), cách dùng nhiệt độ với sigmoid, trọng số tin cậy.

## 6. Cổng kiểm tra trước khi train (G0 — chặn lãng phí GPU)

Chạy FoSp trên **train** (và val để tham khảo), so với nhãn SAM, **không đụng test**:

| Đo | Ý nghĩa | Ngưỡng dừng (cố định trước) |
|---|---|---|
| mIoU(FoSp@0.5, SAM) trên train | FoSp có chép lại SAM không | ≥ 0.95 → p_T gần như trùng y → KD không có thông tin mới → **dừng** hoặc chuyển phương án out-of-fold (§9) |
| % pixel có 0.2 < p_T < 0.8 | lượng "dark knowledge" | < 1% diện tích khói → dừng |
| % pixel p_T > 0.5 nằm **ngoài** bbox | teacher bịa khói ngoài box | chỉ để báo cáo; ràng buộc B xử lý |
| Recall/precision FoSp vs SAM theo nhóm diện tích khói (val) | FoSp có bắt khói nhỏ tốt hơn không | dùng để kiểm tra H3, không dừng |

Thời gian ước tính: ~1 giờ (6 phút suy luận/1000 ảnh trên RTX 3050 Laptop).

## 7. Lưới thí nghiệm (cố định trước)

| ID | Loss | Seed | Mục đích |
|---|---|---|---|
| (có sẵn) E0-IN-m3 | L_WACV | 42 / 7 / 2026 | baseline |
| (có sẵn) BRRC E2b | L_WACV + 5·Tversky | 42 / 7 / 2026 | vòng 1 |
| **KD1** | L_WACV + 1·L_KD | 42 | kiểm H1 |
| **KD2** | L_WACV + 5·Tversky + 1·L_KD | 42 | kiểm H2 |
| KD-best | biến thể val cao hơn trong {KD1, KD2} | 7, 2026 | độ ổn định theo seed |

Đối chứng tùy chọn (nếu còn thời gian): **KD-self** — teacher là chính PIDNet-S baseline (self-distillation), để tách "lợi ích của nhãn mềm" khỏi "lợi ích của teacher mạnh hơn".

## 8. Quy tắc chọn và đánh giá

- Checkpoint mỗi run: best val batch-mIoU (chính) + best val loss (phụ) — như vòng 1.
- Chọn biến thể **chỉ** theo val (nhãn SAM). Teacher FoSp **không** được chạy trên val/test trong lúc train hay chọn mô hình (chỉ dùng ở G0 để báo cáo).
- Test: **một lần** sau khi mọi run xong, khóa SHA-256 như vòng 1, trên 80 mask vẽ tay; **ghi rõ tập test đã được dùng ở vòng 1** (kết quả có thể lạc quan).
- Báo cáo: trung bình ± độ lệch chuẩn theo seed, Welch t-test, tách Boreal/AIFM, recall theo nhóm diện tích khói, mọi run kể cả kém.
- Tiêu chí "cải thiện" (cố định trước): TB test mIoU của KD-best (3 seed) > TB của BRRC E2b (3 seed) **và** > TB baseline, chênh lệch > độ lệch chuẩn giữa seed; kiểm H3 bằng recall trên khói nhỏ.

## 9. Rủi ro và cách giảm

| Rủi ro | Mức | Cách giảm |
|---|---|---|
| FoSp học trên chính nhãn SAM của train → dự đoán trên train gần như chép lại SAM (không có thông tin mới) | **cao** | cổng G0; nếu thất bại: teacher **out-of-fold** (chia train thành k=2–3 phần, mỗi FoSp train trên phần còn lại rồi dự đoán phần này; ~24 giờ/FoSp trên RTX 3050) |
| Teacher thừa hưởng thiên lệch của SAM (bảo thủ) | trung bình | trọng số tin cậy w; ràng buộc bbox; báo cáo recall riêng |
| Teacher sai lệch hệ thống trên AIFM vs Boreal | trung bình | báo cáo tách nguồn |
| Tăng VRAM/CPU | thấp | teacher offline → không tốn VRAM khi train; đọc thêm một PNG/ảnh |
| Không cải thiện | — | báo cáo kết quả âm |
| Tái sử dụng tập test | đã biết | công bố rõ; chọn mô hình chỉ theo val |

## 10. Tài nguyên và thời gian (RTX 3050 Laptop 6 GB, trần 5 GB)

| Bước | Thời gian |
|---|---|
| G0 + sinh p_T cho 3252 ảnh train | ~1 giờ |
| Cài đặt (dataset con, loss KD, test đơn vị: KD tắt ⇒ loss trùng baseline) | vài giờ |
| KD1, KD2 | ~19 giờ (2 × 9.3) |
| KD-best seed 7, 2026 | ~19 giờ |
| Test một lần | ~5 phút |
| **Tổng** | **~1.7 ngày GPU** (+ ~2 ngày nếu cần teacher out-of-fold) |

## 11. Liên quan và danh sách cần thẩm định ở nguồn khác

Tài liệu đã xác minh (đọc toàn văn hoặc trang chính thức):
- Pesonen et al., *Detecting Wildfires on UAVs with Real-Time Segmentation Trained by Larger Teacher Models*, WACV 2025 — teacher (SAM, Mask R-CNN Swin/ResNet huấn luyện bằng BoxSnake) → PIDNet bằng **nhãn cứng**; tốt nhất Swin-B-FPN → PIDNet-M 0.643. <https://arxiv.org/abs/2408.10843>
- Yao et al., *FoSp: Focus and Separation Network for Early Smoke Segmentation*, AAAI 2024 — teacher trong framework này. <https://ojs.aaai.org/index.php/AAAI/article/view/28484>
- Lu et al., *WISE: A Lightweight, Weakly-Supervised Model for Onboard Fire Smoke Detection and Localization*, 2026 — teacher offline cho đầu ra không gian mềm → student rất nhỏ, ảnh vệ tinh. <https://arxiv.org/abs/2609.18227>
- Jangirova et al., *Real-Time Aerial Fire Detection on Resource-Constrained Devices Using Knowledge Distillation*, 2025 — KD cho phát hiện lửa (không phải phân đoạn). <https://arxiv.org/abs/2502.20979>

Chỉ thấy qua tóm tắt tìm kiếm (chưa đọc toàn văn — cần kiểm tra):
- *Real-Time Forest Fire Detection with Lightweight CNN Using Hierarchical Multi-Task Knowledge Distillation*, Fire 7(11):392, 2024. <https://doi.org/10.3390/fire7110392>
- *Advancing Real-Time Aerial Wildfire Detection Through Plume Recognition and Knowledge Distillation*, Drones 9(12):827, 2025. <https://doi.org/10.3390/drones9120827>
- *Distilling Temporal Knowledge into a Spatially Efficient Network for Fire Segmentation: An Approach Involving Kolmogorov-Arnold Networks*, Springer 2025 (phân đoạn **lửa**). <https://link.springer.com/chapter/10.1007/978-981-95-4963-4_25>
- *Cross-modal distillation for real-time wildfire detection and localization in edge-deployed aerial vehicles*, ISPRS J. 2026. <https://www.sciencedirect.com/science/article/pii/S0924271626001334>
- *SmokeSeger: A Transformer-CNN Coupled Model for Urban Scene Smoke Segmentation* (kiến trúc lai, không KD). <https://www.researchgate.net/publication/370796192>

Nền tảng KD tổng quát (kiến thức chung, nên trích dẫn trong báo cáo): Hinton et al., *Distilling the Knowledge in a Neural Network*, 2015; các phương pháp KD cho phân đoạn ngữ nghĩa (ví dụ structured KD, channel-wise KD).

**Câu hỏi cần thẩm định**:
1. Đã có công trình nào chưng cất **xác suất mềm** từ mô hình phân đoạn khói chuyên dụng (transformer) sang mạng real-time cho khói UAV chưa? (tìm kiếm của tôi chưa thấy, nhưng phạm vi tìm có giới hạn)
2. Với sigmoid nhị phân, dạng KD nào là chuẩn (BCE với nhãn mềm, KL hai lớp, MSE trên logit)? Có cần nhân τ² không?
3. Nhiệt độ τ áp lên sigmoid có ý nghĩa giống softmax không; giá trị τ thường dùng cho phân đoạn nhị phân?
4. Teacher train trên chính tập train có làm KD vô hiệu không — các công trình thường dùng out-of-fold hay teacher train trên dữ liệu khác?
5. Kết hợp nhãn cứng (SAM) và nhãn mềm (teacher) — trọng số tương đối hợp lý (λ_KD) theo các bài tương tự?
6. Ràng buộc bbox lên nhãn mềm (box-constrained KD) đã có ai làm cho khói/vật thể mờ chưa?

## 12. Ảnh hưởng tới dữ liệu và quy ước tái thực nghiệm

- Không thêm/bớt/chia lại ảnh; nhãn val/test không đổi; nhãn SAM của train không đổi (p_T là **tín hiệu bổ sung**, lưu riêng ở `data/teacher_fosp_P_train/`, có manifest SHA-256).
- Cấu hình student giữ đúng E0-IN-m3 → so sánh trực tiếp với baseline và BRRC đã chạy.
- Mọi thay đổi code nằm trong `research_extension/` (không sửa code gốc WACV/FoSp); có test đơn vị chứng minh `λ_KD = 0` cho loss trùng baseline.
