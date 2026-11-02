# Thẩm định framework Hybrid Teacher–Student: SAM + FoSp → PIDNet-S

**Ngày tổng hợp:** 31/10/2026  
**Nguồn chính:** bản nháp framework do nhóm cung cấp ngày 30/10/2026 (`Pasted text(3).txt`) và rà soát tài liệu liên quan đến ngày 31/10/2026.  
**Trạng thái:** tài liệu thẩm định và định hướng nghiên cứu; chưa phải preregistration chính thức, chưa xác nhận tính mới tuyệt đối và chưa chứng minh hiệu quả của method.

---

## 1. Tóm tắt điều hành

Framework đề xuất một student **PIDNet-S** học từ hai nguồn giám sát bổ sung:

1. **SAM** nhận bounding box thủ công và tạo mask nhị phân cứng (hard pseudo-label).
2. **FoSp** — mô hình chuyên phân đoạn khói — tạo bản đồ xác suất mềm (soft probability map).
3. **PIDNet-S** học từ mask SAM bằng loss của baseline, đồng thời nhận thêm distillation loss từ xác suất FoSp. Chỉ PIDNet-S được dùng khi suy luận; hai teacher không nằm trong inference path.

### Kết luận thẩm định novelty

- Các ý tưởng thành phần như teacher–student cho khói, offline soft spatial supervision, dual-teacher/single-student, SAM-generated pseudo-mask, confidence/uncertainty-weighted distillation và sửa false negative của pseudo-mask **đều đã có tiền lệ**.
- Trong phạm vi tìm kiếm hiện tại, chưa tìm thấy bài báo trùng khớp toàn bộ tổ hợp **SAM hard mask + FoSp soft segmentation map + box-constrained pixel-level KD + PIDNet-S cho UAV wildfire smoke**.
- Vì vậy, chưa đủ cơ sở gọi framework hiện tại là một phương pháp hoàn toàn mới về nguyên lý. Novelty tiềm năng nằm ở cách kết hợp có điều kiện các nguồn giám sát, cách xử lý bất đồng SAM–FoSp và việc kiểm chứng trên bài toán khói UAV.
- Hai rủi ro khoa học lớn nhất của bản nháp hiện tại là **FoSp dự đoán trên chính ảnh mà nó đã được train bằng nhãn SAM** (in-sample teacher bias) và **KD loss có thể xung đột với hard-label BCE** tại vùng SAM bỏ sót khói.
- Test set 80 ảnh đã được dùng trong vòng thực nghiệm trước. Do đó, kết quả test tiếp theo không còn là một đánh giá độc lập hoàn toàn; nên bổ sung test set mới có mask thủ công nếu có thể, hoặc ghi rõ các kết quả hiện tại là exploratory/reused-test evaluation.

**Khuyến nghị:** chưa chạy training method mới ngay. Trước hết xử lý các mâu thuẫn số liệu, xác minh pipeline FoSp, thiết kế cross-fitted teacher, kiểm tra loss và khóa preregistration. Sau đó mới chạy ablation theo từng thành phần.

---

## 2. Bối cảnh và trạng thái dự án theo bản nháp

### 2.1 Bài toán

- Nhiệm vụ: binary smoke segmentation trên ảnh UAV/camera tháp.
- Model triển khai: PIDNet-S, bản nháp ghi khoảng 7,7M tham số.
- Mục tiêu triển khai: giữ nguyên student PIDNet-S khi suy luận; không đưa SAM hoặc FoSp vào inference.

### 2.2 Baseline

Paper nền tảng:

- Pesonen et al., **Detecting Wildfires on UAVs with Real-Time Segmentation Trained by Larger Teacher Models**, WACV 2025.
- [Paper trên arXiv](https://arxiv.org/abs/2408.10843)
- [Paper tại CVF Open Access](https://openaccess.thecvf.com/content/WACV2025/html/Pesonen_Detecting_Wildfires_on_UAVs_with_Real-Time_Segmentation_Trained_by_Larger_Teacher_Models_WACV_2025_paper.html)
- [Repository chính thức](https://gitlab.com/fgi_nls/public/wildfire-real-time-segmentation)

Theo bản nháp, baseline WACV sử dụng bbox thủ công → SAM ViT-H → mask 0/1 → huấn luyện PIDNet. Bản nháp ghi kết quả tái thực nghiệm test là 0,608 so với 0,594 được công bố.

### 2.3 Protocol dữ liệu dự án

Bản nháp ghi Protocol P:

| Split | Số ảnh | Loại nhãn |
|---|---:|---|
| Train | 3.252 | SAM masks |
| Validation | 701 | SAM masks |
| Test | 80 | Mask vẽ tay: 40 Boreal + 40 AI For Mankind |

Bản nháp cũng ghi bbox thủ công có sẵn cho ảnh train tại `labels/*.xml`.

**Lưu ý:** đây là protocol được ghi trong tài liệu dự án. Trước khi preregistration cần đối chiếu manifest, nguồn dữ liệu, danh sách file và commit repo để xác nhận số mẫu/split thực tế. Không thay split hoặc âm thầm bỏ mẫu.

### 2.4 BRRC vòng 1

Bản nháp mô tả BRRC là thêm Tversky loss vào loss PIDNet:

- `λ_T = 5`, `α = 0.3`, `β = 0.7`.
- Kết quả được ghi: test `0,612 ± 0,015` so với baseline `0,588 ± 0,004`, 3 seeds; `p = 0,10`.
- Cải thiện được mô tả là đến từ precision, không phải recall.

**Mâu thuẫn cần giải quyết:** cùng tài liệu ở phần baseline lại ghi kết quả tái thực nghiệm là `0,608` so với paper `0,594`. Không thể tự suy đoán 0,588 và 0,608 là cùng một run hoặc cùng protocol. Cần truy ngược `run_id`, seed, checkpoint, manifest, evaluator và metric definition để xác định:

- 0,608 thuộc model/config/split nào;
- 0,588 ± 0,004 thuộc baseline nào;
- hai kết quả có cùng evaluator và cách tổng hợp hay không.

Cho đến khi làm rõ, không gộp các con số trên vào cùng một bảng so sánh.

---

## 3. Framework hiện tại: SAM + FoSp → PIDNet-S

### 3.1 Hai teacher và student

| Thành phần | Vai trò | Đầu ra |
|---|---|---|
| SAM ViT-H | Teacher 1, nhận bbox thủ công | Hard mask nhị phân `y ∈ {0,1}` |
| FoSp (AAAI 2024) | Teacher 2, chuyên smoke segmentation | Soft probability map `p_T ∈ [0,1]` |
| PIDNet-S | Student real-time | Logits/phân đoạn khói |

FoSp paper:

- Yao et al., **FoSp: Focus and Separation Network for Early Smoke Segmentation**, AAAI 2024.
- [AAAI paper](https://ojs.aaai.org/index.php/AAAI/article/view/28484)
- [Official code](https://github.com/LujianYao/FoSp)

### 3.2 Ý tưởng tổng quát

- SAM cung cấp giám sát pixel cứng theo bbox.
- FoSp cung cấp xác suất mềm ở mức pixel, được kỳ vọng mang thêm thông tin về vùng khói mỏng, nhỏ và ranh giới không chắc chắn.
- PIDNet-S học từ cả hai nguồn.
- SAM/FoSp chỉ hoạt động offline trong giai đoạn tạo supervision; inference chỉ chạy PIDNet-S.

### 3.3 Teacher FoSp theo bản nháp

- Checkpoint được ghi: `experiments/FoSp_P_seed2077/best_mf_beta_iter_75000.pth`.
- Checkpoint được chọn theo validation ở vòng trước.
- Pipeline ghi trong bản nháp: resize giữ tỷ lệ về cạnh dài 512 (ví dụ 1080×1920 → 288×512), ImageNet normalization, sigmoid, sau đó nội suy song tuyến về kích thước gốc 1080×1920.
- Bản nháp ghi normalization FoSp (mean/std trên thang 0–255) tương đương ImageNet normalization của student trên thang 0–1.

**Cần xác minh bằng code trước khi tin cậy:** channel order RGB/BGR, thứ tự resize/normalize, interpolation, padding/crop, output activation và map output về kích thước gốc. Tương đương mean/std không tự chứng minh pipeline tương đương nếu channel order hoặc scaling khác nhau.

### 3.4 Offline soft map

Phương án bản nháp:

1. Chạy FoSp một lần trên ảnh train chưa augmentation.
2. Lưu `p_T` riêng tại `data/teacher_fosp_P_train/`.
3. Khi train student, áp dụng cùng phép biến đổi hình học lên ảnh, SAM mask và FoSp map.
4. Phép biến đổi màu chỉ áp dụng cho ảnh, không áp dụng cho mask hoặc probability map.
5. Tạo manifest và SHA-256 cho các soft map.

Bản nháp đề xuất PNG uint8 0–255. Nên kiểm tra ảnh hưởng lượng tử hóa; có thể lưu float16/float32 nếu dung lượng cho phép. Với mask nhị phân dùng nearest-neighbor; với probability map cần quy định interpolation phù hợp (thường bilinear khi resize), và mọi biến đổi phải được đồng bộ chính xác.

Nếu sử dụng random erasing/cutout, phải định nghĩa rõ vùng bị xóa được xử lý thế nào trong mask và soft map, tránh sinh supervision không nhất quán.

---

## 4. Công thức loss theo bản nháp

Ký hiệu:

- `z`: logit đầu chính của student (`out[1]`), nội suy về kích thước ảnh gốc.
- `σ`: sigmoid.
- `y`: mask SAM.
- `p_T`: xác suất FoSp.
- `B`: union mask của bounding boxes, bằng 1 trong vùng box và 0 ngoài box.

### 4.1 Baseline loss

Bản nháp ghi:

```text
L_WACV = 0.4 · BCE(out0, y)
       + 20  · BCE(out1, y)
       + 1   · L_bd   (ghi nhận bằng 0 trong code gốc)
       + 1   · BAS
```

### 4.2 BRRC Tversky (chỉ trong biến thể KD2)

```text
L_T = Tversky(σ(z), y)
α = 0.3
β = 0.7
λ_T = 5
```

### 4.3 KD theo bản nháp

```text
p̃_T(x) = p_T(x) · B(x)
q(x)    = σ(logit(p̃_T(x)) / τ)
w(x)    = |2 · p̃_T(x) − 1|^γ

L_KD = Σ_x w(x) · BCE(σ(z(x)/τ), q(x)) / Σ_x w(x)

L_total = L_WACV + λ_T · L_T + λ_KD · L_KD
```

Giá trị đề xuất:

- `λ_KD = 1`
- `τ = 2`
- `γ = 1`
- Bản nháp chọn không nhân `τ²` và yêu cầu ghi rõ quy ước.

### 4.4 Vấn đề toán học và tối ưu cần xử lý

**A. `logit(0)`/`logit(1)` không hữu hạn.**  
Vì `p̃_T = p_T · B`, mọi pixel ngoài bbox có `p̃_T = 0`; FoSp cũng có thể trả giá trị đúng 0 hoặc 1. Do đó, `logit(p̃_T)` có thể thành `−∞` hoặc `+∞`. Cần định nghĩa phép clamp rõ ràng, ví dụ:

```text
p_safe = clamp(p̃_T, ε, 1−ε)
q = sigmoid(logit(p_safe) / τ)
```

Chọn và ghi rõ `ε`; kiểm tra NaN/Inf bằng unit tests. Không được để implementation dựa vào hành vi ngầm của thư viện.

**B. Hard-label loss và KD có thể xung đột.**  
Tại pixel `y=0` nhưng FoSp dự đoán xác suất khói cao, BCE SAM muốn student dự đoán nền, còn KD muốn student dự đoán khói. Đây chính là vùng cần điều tra để khôi phục SAM false negative, nhưng công thức hiện tại không có cơ chế quyết định nguồn nào đáng tin hơn. Hệ số `20` của BCE chính và `λ_KD=1` không tự nói được gradient nào áp đảo; cần đo gradient norm và xem xét một cơ chế gating/relaxation có điều kiện.

**C. Confidence weighting có thể bỏ qua dark knowledge.**  
`w=|2p̃_T−1|^γ` giảm trọng số về 0 khi `p̃_T≈0,5`. Vì vậy, các pixel không chắc chắn — có thể là vùng khói mỏng/biên mờ — bị giảm ảnh hưởng mạnh. Điều này có thể mâu thuẫn với mục tiêu khai thác xác suất mềm ở vùng khó. Phải làm ablation uniform KD vs confidence-weighted KD và định nghĩa rõ mục tiêu của uncertainty.

**D. Bounding box ngoài vùng có thể biến thành negative KD mạnh.**  
Với `p̃_T=0` ngoài bbox, `w` theo công thức tiến gần 1 và `q` gần 0 sau clamp. Như vậy KD áp đặt negative target ngoài box. Đây có thể là chủ ý, nhưng phải xác nhận bbox bao phủ đầy đủ khói và không loại nhầm plume lan ra ngoài box.

**E. Hệ số loss chưa được hiệu chuẩn theo gradient.**  
BCE chính có hệ số 20, KD có hệ số 1; độ lớn gradient thực tế còn tùy batch, phân bố pixel, reduction và chuẩn hóa. Cần log riêng `L_WACV`, `L_T`, `L_KD`, gradient norms và tỷ lệ pixel được KD tác động.

---

## 5. Novelty review: các công trình liên quan

Rà soát dưới đây phân biệt **tiền lệ của từng ý tưởng** với **sự trùng khớp toàn bộ framework**. Không tìm thấy bài trùng toàn bộ trong lần tìm kiếm này không đồng nghĩa đã chứng minh tính mới tuyệt đối.

### 5.1 WACV 2025 — PIDNet teacher–student từ bbox/SAM

**Pesonen et al., Detecting Wildfires on UAVs with Real-Time Segmentation Trained by Larger Teacher Models.**

- Bài toán: wildfire smoke segmentation từ UAV.
- Dùng teacher lớn/giám sát tạo pseudo masks rồi huấn luyện student PIDNet.
- Bản framework mô tả pipeline bbox thủ công → SAM ViT-H → hard mask → PIDNet.
- Đây là baseline trực tiếp của dự án, không phải novelty của framework mới.

Liên kết:
- [arXiv](https://arxiv.org/abs/2408.10843)
- [CVF Open Access](https://openaccess.thecvf.com/content/WACV2025/html/Pesonen_Detecting_Wildfires_on_UAVs_with_Real-Time_Segmentation_Trained_by_Larger_Teacher_Models_WACV_2025_paper.html)
- [Official repository](https://gitlab.com/fgi-nls/public/wildfire-real-time-segmentation)

### 5.2 WISE — 2026

**Lu et al., WISE: A Lightweight, Weakly-Supervised Model for Onboard Fire Smoke Detection and Localization.**

- [arXiv:2609.18227](https://arxiv.org/abs/2609.18227)
- [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S0924271626004594)
- Bài báo dùng offline teacher cung cấp soft spatial supervision cho lightweight student.
- Teacher dùng tile-level labels và Grad-CAM/spatial maps; student vừa dự đoán tile-level smoke presence vừa tạo smoke probability maps.
- Nghiên cứu có thí nghiệm trên ảnh Landsat/spaceborne, không phải cùng setup ảnh UAV RGB và mask pixel SAM như dự án này.
- Paper báo cáo 10 runs cho một số kết quả và inference trên payload ISS; đây là tiền lệ rõ cho khái niệm offline soft spatial teacher → lightweight smoke student.

**Hệ quả novelty:** không thể tuyên bố ý tưởng tổng quát “offline soft spatial supervision cho lightweight smoke student” là mới.

### 5.3 Boxes2Pixels — CVPR Workshop 2026

**Lendering, Akdag & Bondarev, Boxes2Pixels: Learning Defect Segmentation from Noisy SAM Masks.**

- [CVPRW 2026 paper](https://openaccess.thecvf.com/content/CVPR2026W/AI4RWC/html/Lendering_Boxes2Pixels_Learning_Defect_Segmentation_from_Noisy_SAM_Masks_CVPRW_2026_paper.html)
- [arXiv:2604.11162](https://arxiv.org/abs/2604.11162)
- [Official code](https://github.com/CLendering/Boxes2Pixels)
- Bbox → SAM offline pseudo masks → compact student.
- SAM được xem là noisy teacher, không phải ground truth hoàn hảo.
- Có one-sided online self-correction để nới supervision nền khi student tự tin, nhắm đến false negatives của SAM.
- Dataset là kiểm tra lỗi cánh turbine gió, không phải smoke segmentation.

**Hệ quả novelty:** ý tưởng bbox/SAM/noisy mask/student và phục hồi false negative đã có tiền lệ trực tiếp ở segmentation, dù khác domain và architecture. Không thể tuyên bố “lần đầu dùng bbox để khôi phục vùng bị SAM bỏ sót”. Cần phân biệt cơ chế của dự án với one-sided self-correction trong Boxes2Pixels.

### 5.4 DeTD — Fire 2026

**Decoupled Topology Distance Distillation for Lightweight Smoke Detection in Aerial Remote Sensing Images.**

- [Fire 9(8), article 340](https://www.mdpi.com/2571-6255/9/8/340)
- Teacher–student KD cho aerial smoke detection.
- Tách foreground/background features, topology distance distillation và temperature-scaled soft-label head distillation.
- Đây là detection, không phải semantic segmentation pixel-level theo setup PIDNet-S.

**Hệ quả novelty:** distillation cho smoke/aerial smoke đã có nghiên cứu rất mới; cần phân biệt rõ segmentation vs detection và logit KD vs spatial mask KD.

### 5.5 Dual-Teacher KD with SAM — MICCAI 2026

**Dual-Teacher Knowledge Distillation with SAM and Learnable Prototype Guidance for Semi-supervised 3D Medical Segmentation.**

- [MICCAI 2026 Open Access](https://papers.miccai.org/miccai-2026/0318-Paper3395.html)
- Kết hợp internal EMA teacher và external SAM-Med3D teacher cho student segmentation.
- Có prototype guidance và entropy-guided loss.
- Khác domain: 3D medical imaging, không phải smoke/UAV.

**Hệ quả novelty:** kiến trúc dual-teacher, một student và SAM external teacher trong segmentation không phải ý tưởng chưa từng có.

### 5.6 ASDT — IEEE TIP 2025

**Zhang et al., Weakly Supervised Semantic Segmentation via Alternate Self-Dual Teaching.**

- [DOI: 10.1109/TIP.2023.3343112](https://doi.org/10.1109/TIP.2023.3343112)
- Dual-teacher/single-student WSSS; trao đổi kiến thức qua KD.
- Có cơ chế chọn lọc để giảm tác động của teacher knowledge không hoàn hảo.

**Hệ quả novelty:** dual-teacher/single-student và selective KD đã có tiền lệ trong weakly supervised segmentation.

### 5.7 FOTF — ICIP 2026

**Focus on the Fog: Leveraging Student Uncertainty for Guided Knowledge Distillation in Semantic Segmentation.**

- [IEEE Xplore](https://ieeexplore.ieee.org/abstract/document/11630418/)
- Dùng uncertainty phía student (Monte Carlo dropout) để điều chỉnh KD loss trên các vùng student không chắc chắn.
- Khác với công thức hiện tại của dự án, vốn dùng confidence từ teacher `|2p_T−1|^γ`.

**Hệ quả novelty:** uncertainty-guided KD cho segmentation đã được nghiên cứu. Tuy vậy, uncertainty của student và confidence của teacher là hai tín hiệu khác nhau; cần mô tả chính xác, không coi chúng là cùng một cơ chế.

### 5.8 Ma trận novelty tổng hợp

| Thành phần | Tiền lệ đã tìm thấy | Đánh giá |
|---|---|---|
| Bbox → SAM hard pseudo-mask → student segmentation | WACV 2025; Boxes2Pixels 2026 | Đã có |
| Offline teacher tạo soft spatial supervision cho smoke student | WISE 2026 | Đã có ý tưởng gần |
| Smoke/aerial teacher–student distillation | WISE 2026; DeTD 2026; fire KD literature | Đã có |
| Dual-teacher/single-student segmentation | ASDT 2025; MICCAI 2026 | Đã có nguyên lý |
| Confidence/uncertainty-guided pixel KD | FOTF 2026 và các công trình uncertainty-aware KD | Đã có nguyên lý |
| Bbox-constrained soft teacher maps | Liên quan với box-constrained segmentation và Boxes2Pixels | Có tiền lệ gần; cần tìm sâu hơn |
| Chính xác tổ hợp SAM hard mask + FoSp soft segmentation + PIDNet-S + box-constrained disagreement-aware KD trên UAV smoke | Chưa tìm thấy paper trùng khớp trong lần rà soát này | Có khả năng là novelty ở tổ hợp/cách triển khai, chưa được xác nhận |

---

## 6. Vấn đề lớn nhất: FoSp in-sample teacher bias

Bản nháp hiện sử dụng checkpoint FoSp đã train trên Protocol P train bằng SAM labels, rồi dự đoán lại chính các ảnh train để tạo soft maps.

Điều này không phải test leakage, nhưng làm phát sinh **in-sample teacher bias**:

- FoSp có thể đã ghi nhớ đặc điểm ảnh train.
- Soft map trên ảnh đã thấy có thể gần mask SAM hơn khi chạy trên ảnh chưa thấy.
- Khác biệt giữa FoSp và SAM không đồng nghĩa khác biệt đó đúng với mask thủ công.
- KD có thể truyền sai lệch của FoSp/SAM sang PIDNet.

### Khuyến nghị: cross-fitted FoSp teacher

Dùng K-fold trên tập train (K=2 hoặc 3 tùy ngân sách):

1. Chia train thành các fold độc lập, ưu tiên group split theo video/scene/event/source nếu metadata cho phép để tránh ảnh gần trùng giữa fold.
2. Với fold `k`, train FoSp trên các fold còn lại bằng SAM masks.
3. Dự đoán soft maps cho fold `k` mà teacher chưa từng train trên fold đó.
4. Ghép các out-of-fold (OOF) maps thành bộ soft targets cho toàn train.
5. Validation chỉ dùng để lựa chọn checkpoint teacher hoặc kiểm tra; không dùng mask test.
6. Test tuyệt đối không tham gia teacher training, pseudo-label generation hay parameter selection.

OOF giảm khả năng teacher ghi nhớ trực tiếp từng ảnh, nhưng không loại bỏ hoàn toàn bias từ SAM vì tất cả teacher vẫn được train từ các SAM labels ở các fold khác. Vì thế vẫn cần đánh giá chất lượng bổ sung của FoSp trên một tập ảnh có annotation thủ công độc lập.

Bản nháp dự kiến 2–3 folds và khoảng 24 giờ/FoSp cho OOF trên RTX 3050. Đây là ước lượng của nhóm, cần benchmark thật trước khi lập kế hoạch.

---

## 7. Đề xuất định nghĩa method rõ hơn

### Tên tạm: CBD-KD

**Cross-Fitted, Box-Constrained, Disagreement-Aware Knowledge Distillation**

Tên này chỉ là nhãn làm việc, không phải tuyên bố novelty đã được chứng minh.

### Mục tiêu cụ thể

Không chỉ “dùng hai teacher”, mà giải quyết câu hỏi:

> Làm thế nào để student tận dụng phần khói bị SAM bỏ sót, nhưng không học nhầm những sai lệch của FoSp?

### Pipeline khái niệm

```text
Train images + manual boxes
          │
          ├── SAM ───────────────> hard masks y
          │
          └── Cross-fitted FoSp ─> soft maps p_T (OOF)
                                      │
                     bbox constraint + confidence / stability
                                      │
                     SAM–FoSp agreement/disagreement map
                                      │
                     selective / gated KD targets
                                      │
                                PIDNet-S
                                      │
                     inference: PIDNet-S only
```

### Phân loại vùng theo hai teacher

| SAM | FoSp | Xử lý cần kiểm chứng |
|---|---|---|
| Khói | Khói | Giữ hard positive; có thể dùng KD bổ trợ |
| Nền | Nền | Giữ hard negative |
| Nền | Khói, ổn định, nằm trong box | Ứng viên SAM false negative; vùng quan trọng cho mục tiêu recall |
| Khói | Nền | Bất đồng ngược chiều; không tự động xóa nhãn SAM, cần cơ chế tin cậy |
| Bất kỳ | FoSp không ổn định | Giảm/bỏ KD hoặc chỉ dùng như vùng uncertainty cần phân tích |

Điểm có thể tạo đóng góp không phải chỉ là “disagreement map”, mà là quy tắc quyết định có thể kiểm chứng để xác định khi nào FoSp được phép sửa/giảm ảnh hưởng hard SAM supervision.

**Cảnh báo novelty:** Boxes2Pixels đã có one-sided self-correction để xử lý SAM false negatives. Vì vậy, CBD-KD phải chỉ rõ điểm khác biệt so với cơ chế đó, ví dụ nguồn correction là soft probabilities của một chuyên gia smoke segmentation cross-fitted, có ràng buộc bbox và ổn định qua augmentation; sau đó chứng minh lợi ích bằng ablation. Không được tuyên bố “lần đầu sửa false negative SAM”.

---

## 8. Giả thuyết và tiêu chí kiểm chứng

Theo bản nháp ban đầu:

- H1: thêm FoSp soft maps làm validation mIoU cao hơn student chỉ dùng SAM hard masks.
- H2: KD cộng thêm lợi ích so với BRRC.
- H3: KD tăng recall trên vùng khói nhỏ/mỏng.
- Bác bỏ nếu gate G0 thất bại, chênh lệch validation nhỏ hơn độ dao động seed của baseline, hoặc recall không tăng.

### Điều chỉnh khuyến nghị

- H1 cần so sánh plain soft KD với baseline, dùng cùng split/config/seed.
- H2 chỉ kiểm tra sau khi H1 và OOF pipeline hợp lệ; BRRC phải dùng cùng protocol và seed tương ứng.
- H3 cần định nghĩa trước các nhóm diện tích khói nhỏ/vừa/lớn bằng mask tham chiếu độc lập. Nếu validation chỉ có SAM labels, recall theo SAM không chứng minh được khả năng khôi phục vùng SAM bỏ sót. Nên có annotated validation subset độc lập hoặc chỉ xem phân tích đó là proxy.
- Tiêu chí cải thiện phải dựa trên validation trước khi mở test. Không chọn λ, threshold hoặc gating theo test.

---

## 9. G0: cổng kiểm tra trước training

Bản nháp đề xuất chạy FoSp trên train (và val để tham khảo), không dùng test:

| Phép đo | Ngưỡng/dụng ý trong bản nháp |
|---|---|
| `mIoU(FoSp@0.5, SAM)` trên train | Nếu ≥ 0,95: FoSp gần như chép SAM → dừng hoặc dùng OOF |
| Tỷ lệ pixel `0.2 < p_T < 0.8` | Nếu < 1% diện tích khói: dừng vì ít thông tin mềm |
| `% p_T > 0.5 ngoài bbox` | Báo cáo để hiểu teacher dự đoán ngoài box; bbox gate xử lý |
| Precision/Recall FoSp vs SAM theo nhóm diện tích khói trên val | Phân tích, không dùng test |

### Nhận xét về G0

- Ngưỡng 0,95 và 1% là ngưỡng đề xuất trước bởi nhóm, chưa phải ngưỡng khoa học phổ quát.
- `FoSp vs SAM` chỉ đo mức giống nhau giữa hai nguồn pseudo-label; không nói teacher nào đúng so với khói thật.
- Cổng quyết định nên bổ sung so sánh FoSp với một tập validation nhỏ có mask vẽ tay độc lập nếu có thể tạo mà không đụng test.
- Nếu không có nhãn độc lập, G0 chỉ nên kết luận về tính khác biệt và độ ổn định của teacher, không kết luận FoSp “tốt hơn SAM”.

---

## 10. Kế hoạch ablation đề xuất

Không chạy tất cả ngay. Thực hiện tuần tự, mỗi stage chỉ chuyển tiếp khi điều kiện validation đã định trước được đáp ứng.

| ID | Cấu hình | Mục đích |
|---|---|---|
| A0 | PIDNet-S + `L_WACV` | Baseline hard SAM |
| A1 | A0 + plain FoSp soft KD | Kiểm tra có giá trị gì từ FoSp không |
| A2 | A1 nhưng FoSp maps là OOF | Kiểm tra tác động của in-sample bias |
| A3 | A2 + bbox-constrained targets | Kiểm tra đóng góp bbox constraint |
| A4 | A3 + disagreement-aware gating | Kiểm tra cơ chế chính dự kiến của CBD-KD |
| A5 | A4 + confidence/stability calibration | Kiểm tra hiệu quả chọn vùng theo độ tin cậy |
| Optional | Self-distillation từ PIDNet-S | Tách lợi ích soft KD nói chung khỏi lợi ích teacher FoSp chuyên khói |

Nếu BRRC là một baseline vòng 1, thêm các đối chứng tương ứng nhưng phải giữ cùng config, split và seed để tránh so sánh lệch điều kiện.

### Số seed

- Ưu tiên tối thiểu 3 seeds cho các so sánh chính nếu ngân sách cho phép.
- Dùng cùng bộ seed giữa baseline và phương pháp mới (paired seeds) khi có thể.
- Báo cáo mean ± standard deviation và từng run.
- Với ít hơn 3 seeds, nêu rõ giới hạn; không tuyên bố chắc chắn dựa trên chênh lệch nhỏ.
- Welch t-test chỉ phù hợp cho nhóm độc lập; nếu cùng seed ghép cặp, cân nhắc paired analysis. Với n=3, mọi kiểm định có lực thống kê thấp; không diễn giải p-value như bằng chứng tuyệt đối.

---

## 11. Evaluation và vấn đề test set đã tái sử dụng

Bản nháp quy định:

- Chọn checkpoint theo best validation batch-mIoU; validation loss phụ.
- Chỉ chọn variant theo validation có SAM labels.
- FoSp không chạy trên val/test khi train/chọn model; ở G0 chỉ chạy để báo cáo.
- Test một lần sau khi mọi run xong trên 80 mask vẽ tay; lưu SHA-256.
- Báo cáo mean ± std, Welch t-test, tách Boreal/AIFM và recall theo diện tích khói.

### Vấn đề cần đặc biệt lưu ý

Bản nháp tự ghi tập test đã được dùng trong vòng 1. Vì baseline/BRRC đã được xem kết quả test, việc chạy lại trên cùng 80 ảnh sau khi đã thiết kế method theo kết quả trước không còn là một final test độc lập hoàn toàn.

Khuyến nghị:

1. Tốt nhất: tạo tập test mới, từ nguồn/sự kiện/thời điểm khác, có mask thủ công và khóa manifest trước khi chạy.
2. Nếu không thể: giữ 80 ảnh làm **reused/exploratory test**, không dùng để chọn config; khai báo rõ việc tái sử dụng test trong báo cáo.
3. Tất cả lựa chọn biến thể, checkpoint, λ và gating chỉ dựa trên validation.
4. Không điều chỉnh method sau khi xem kết quả test mới.

### Metric cần báo cáo

- mIoU theo đúng định nghĩa đã chốt.
- Smoke IoU.
- Smoke precision, recall, F1.
- False positives và false negatives.
- Recall riêng nhóm khói nhỏ/mỏng theo annotation độc lập.
- Phân tích theo nguồn Boreal và AI For Mankind.
- FPS/latency và số tham số của PIDNet-S để xác nhận inference không đổi.

Phải thống nhất cách tính metric (sample-wise hay global pixel-wise), threshold và ignore index. Không trộn kết quả có định nghĩa metric khác nhau.

---

## 12. Kiểm soát dữ liệu và tính tái lập

Các quy tắc bắt buộc:

- Không thêm, xóa, đổi nhãn hoặc chia lại ảnh so với Protocol P đã xác minh.
- Không dùng test trong training, pseudo-label generation, model selection hoặc threshold selection.
- Lưu soft maps ở thư mục riêng; không ghi đè SAM masks.
- Mỗi soft map cần có manifest gồm image ID, teacher checkpoint hash, preprocessing version, output resolution và checksum.
- Lưu Git commit, config, dependency, seeds, command, log, checkpoint và evaluator version cho mỗi run.
- Kiểm tra duplicate/near-duplicate giữa train/val/test; không tự xóa mà phải báo cáo.
- Code extension nằm trong `research_extension/`, không sửa trực tiếp source code gốc WACV/FoSp.
- Có unit test chứng minh `λ_KD=0` tạo loss và gradient tương đương baseline (trong tolerance xác định).
- Có unit test cho bbox masking, clipping, synchronized geometry transforms, NaN/Inf và shape alignment.

---

## 13. Tài nguyên theo bản nháp

Máy: RTX 3050 Laptop 6 GB, trần VRAM 5 GB theo tài liệu nhóm.

| Bước | Ước lượng bản nháp |
|---|---:|
| G0 + sinh `p_T` cho 3.252 ảnh train | ~1 giờ |
| Cài đặt, dataset adapter, KD loss, unit tests | vài giờ |
| KD1 + KD2 | ~19 giờ (2 × 9,3 giờ) |
| KD-best seeds 7 và 2026 | ~19 giờ |
| Test một lần | ~5 phút |
| Tổng | ~1,7 ngày GPU; thêm ~2 ngày nếu OOF teacher |

Đây là ước lượng trong bản nháp, không phải thời gian đã đo. OOF yêu cầu nhiều lần train FoSp nên chi phí thực tế cần benchmark lại.

---

## 14. Việc cần hoàn tất trước preregistration

### Bắt buộc

- [ ] Truy vết và giải quyết mâu thuẫn baseline `0,608` vs `0,588 ± 0,004`.
- [ ] Xác minh Protocol P, manifest, split và số ảnh thực tế.
- [ ] Xác minh FoSp preprocessing: RGB/BGR, normalization, resize, sigmoid, interpolation.
- [ ] Quyết định dùng OOF FoSp ngay từ đầu; chốt số fold và group split.
- [ ] Sửa công thức `logit` bằng clamp để không phát sinh Inf/NaN.
- [ ] Định nghĩa chính xác cách KD tương tác với hard BCE tại vùng SAM/FoSp bất đồng.
- [ ] Kiểm tra gradient norms của các loss.
- [ ] Làm rõ confidence weighting đang ưu tiên vùng nào và tại sao.
- [ ] Chốt cách xử lý pixel ngoài bbox.
- [ ] Kiểm tra soft map PNG uint8 có mất thông tin đáng kể không.
- [ ] Quy định validation selector, seed, threshold, metric và tiêu chí dừng.
- [ ] Giải quyết tình trạng test 80 ảnh đã được xem ở vòng 1; ưu tiên test mới độc lập.
- [ ] Hoàn tất literature review sâu hơn về WISE, Boxes2Pixels, DeTD, dual-teacher KD, uncertainty-aware KD, box-constrained segmentation.

### Không được làm

- Không tuyên bố “first-ever” hoặc “novel method” trước khi rà soát đầy đủ.
- Không dùng test để chọn λ, τ, γ, threshold hoặc cơ chế gating.
- Không suy ra FoSp tốt hơn SAM chỉ vì nó tạo soft maps khác SAM.
- Không dùng cùng test lặp đi lặp lại để chọn phương pháp.
- Không tuyên bố performance improvement trước khi có kết quả thực nghiệm đã khóa protocol.

---

## 15. Kết luận và tuyên bố novelty thận trọng

### Tuyên bố có thể dùng ở giai đoạn hiện tại

> Framework nghiên cứu một pipeline teacher–student cho phân đoạn khói UAV, trong đó SAM cung cấp hard pseudo-labels từ bounding boxes và FoSp cung cấp soft spatial predictions cho PIDNet-S. Các công trình trước đã nghiên cứu teacher–student distillation cho smoke, offline soft spatial supervision, dual-teacher segmentation, SAM pseudo-label learning và uncertainty-aware KD. Đóng góp tiềm năng của nghiên cứu nằm ở việc kiểm soát sự bất đồng giữa SAM và một teacher chuyên phân đoạn khói, sử dụng cross-fitted predictions và ràng buộc vùng theo bounding box để truyền supervision có chọn lọc cho student real-time. Tính mới và hiệu quả của cơ chế này cần được xác nhận qua ablation và đánh giá trên annotation độc lập.

### Không nên tuyên bố

- “Lần đầu dùng teacher–student cho phân đoạn khói.”
- “Lần đầu dùng soft labels cho smoke segmentation.”
- “Lần đầu kết hợp hai teacher trong segmentation.”
- “Lần đầu dùng SAM/bounding boxes để phục hồi false negatives.”

Các tuyên bố này bị suy yếu bởi những công trình liên quan được liệt kê ở trên.

### Kết luận cuối

Framework hiện tại có **novelty tiềm năng ở mức kết hợp có điều kiện và ứng dụng chuyên biệt**, chưa đủ chứng cứ về một nguyên lý KD hoàn toàn mới. Hướng phát triển nên tập trung vào **cross-fitted, box-constrained, disagreement-aware distillation**, với mục tiêu chứng minh rằng FoSp bổ sung được thông tin khói thật mà SAM bỏ sót, đồng thời tránh truyền nhiễu từ teacher. Trước khi chạy, cần xử lý in-sample bias, loss conflict, numerical stability và test reuse.

---

## 16. Tài liệu tham khảo chính

1. Pesonen et al. (WACV 2025), *Detecting Wildfires on UAVs with Real-Time Segmentation Trained by Larger Teacher Models*. [arXiv](https://arxiv.org/abs/2408.10843) · [CVF](https://openaccess.thecvf.com/content/WACV2025/html/Pesonen_Detecting_Wildfires_on_UAVs_with_Real-Time_Segmentation_Trained_by_Larger_Teacher_Models_WACV_2025_paper.html) · [Code](https://gitlab.com/fgi_nls/public/wildfire-real-time-segmentation).
2. Yao et al. (AAAI 2024), *FoSp: Focus and Separation Network for Early Smoke Segmentation*. [AAAI](https://ojs.aaai.org/index.php/AAAI/article/view/28484) · [Code](https://github.com/LujianYao/FoSp).
3. Lu et al. (2026), *WISE: A Lightweight, Weakly-Supervised Model for Onboard Fire Smoke Detection and Localization*. [arXiv:2609.18227](https://arxiv.org/abs/2609.18227) · [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S0924271626004594).
4. Lendering, Akdag & Bondarev (CVPRW 2026), *Boxes2Pixels: Learning Defect Segmentation from Noisy SAM Masks*. [CVPR Open Access](https://openaccess.thecvf.com/content/CVPR2026W/AI4RWC/html/Lendering_Boxes2Pixels_Learning_Defect_Segmentation_from_Noisy_SAM_Masks_CVPRW_2026_paper.html) · [arXiv:2604.11162](https://arxiv.org/abs/2604.11162) · [Code](https://github.com/CLendering/Boxes2Pixels).
5. *Decoupled Topology Distance Distillation for Lightweight Smoke Detection in Aerial Remote Sensing Images* (Fire 2026). [Article](https://www.mdpi.com/2571-6255/9/8/340).
6. *Dual-Teacher Knowledge Distillation with SAM and Learnable Prototype Guidance for Semi-supervised 3D Medical Segmentation* (MICCAI 2026). [Open Access](https://papers.miccai.org/miccai-2026/0318-Paper3395.html).
7. Zhang et al. (IEEE TIP 2025), *Weakly Supervised Semantic Segmentation via Alternate Self-Dual Teaching*. [DOI: 10.1109/TIP.2023.3343112](https://doi.org/10.1109/TIP.2023.3343112).
8. *Focus on the Fog: Leveraging Student Uncertainty for Guided Knowledge Distillation in Semantic Segmentation* (IEEE ICIP 2026). [IEEE Xplore](https://ieeexplore.ieee.org/abstract/document/11630418/).
9. Hinton, Vinyals & Dean (2015), *Distilling the Knowledge in a Neural Network*. [arXiv:1503.02531](https://arxiv.org/abs/1503.02531).

---

**Ghi chú về phạm vi:** Đây là bản tổng hợp từ framework do nhóm cung cấp và một lượt rà soát tài liệu liên quan. Danh sách paper không phải systematic review đầy đủ; cần tiếp tục kiểm tra toàn văn, supplementary material, ngày công bố, DOI và các công trình mới trước khi nộp bài hoặc tuyên bố novelty chính thức.
