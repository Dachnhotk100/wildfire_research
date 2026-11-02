# Tổng hợp toàn bộ dự án `wildfire_research` — viết cho người mới (học sinh cấp 2 cũng đọc được)

> Cập nhật: 01/11/2026. Tài liệu này kể lại **mọi việc** đã làm trong dự án, từ ngày 11/10/2026 đến nay: làm gì, vì sao, kết quả ra sao, chỗ nào chưa làm được. Mỗi thuật ngữ khó đều được giải thích ở **Phần 2 (Từ điển)**. Số liệu lấy từ các file trong thư mục `reports/` — tên file được ghi kèm để ai cũng kiểm tra lại được.

---

## Mục lục

1. [Đọc nhanh trong 1 phút](#1-đọc-nhanh-trong-1-phút)
2. [Từ điển: các từ khó giải thích bằng ví dụ đời thường](#2-từ-điển)
3. [Dự án này để làm gì?](#3-dự-án-này-để-làm-gì)
4. [Bài báo gốc mà dự án làm lại (WACV 2025)](#4-bài-báo-gốc-wacv-2025)
5. [Dữ liệu: ảnh nào, bao nhiêu, kiểm tra ra sao](#5-dữ-liệu)
6. [Luật chơi trung thực của dự án](#6-luật-chơi-trung-thực)
7. [Máy tính và phần mềm đã dùng](#7-máy-tính-và-phần-mềm)
8. [Giai đoạn 1: làm lại bài báo gốc](#8-giai-đoạn-1-làm-lại-bài-báo-gốc)
9. [Đọc các bài báo khác (khảo sát 10 phương pháp)](#9-khảo-sát-10-phương-pháp)
10. [Tìm "chỗ trống" để cải tiến](#10-tìm-chỗ-trống-để-cải-tiến)
11. [Giai đoạn 2a: so sánh 5 phương pháp](#11-giai-đoạn-2a-so-sánh-5-phương-pháp)
12. [Giai đoạn 2b: phương pháp cải tiến BRRC](#12-giai-đoạn-2b-phương-pháp-brrc)
13. [Vòng 2: chọn lại ngưỡng — cải tiến nhanh nhất](#13-vòng-2-chọn-lại-ngưỡng)
14. [Những việc đã chuẩn bị nhưng hủy hoặc chưa làm](#14-những-việc-đã-hủy-hoặc-chưa-làm)
15. [Ý tưởng tương lai: "hai thầy dạy một trò" (Hybrid KD)](#15-ý-tưởng-hybrid-kd)
16. [Chuyện vận hành: chạy máy nhiều ngày, sự cố, tăng tốc](#16-chuyện-vận-hành)
17. [Demo, bản sao mang sang máy khác, GitHub, CV](#17-demo-bản-sao-github-cv)
18. [Bản đồ các file quan trọng](#18-bản-đồ-các-file)
19. [Những giới hạn cần nói thật](#19-giới-hạn)
20. [Việc có thể làm tiếp](#20-việc-có-thể-làm-tiếp)
21. [Dòng thời gian](#21-dòng-thời-gian)

---

## 1. Đọc nhanh trong 1 phút

- **Bài toán:** nhìn ảnh chụp từ drone (máy bay không người lái) hoặc camera trên tháp, máy tính phải **tô đúng những chỗ có khói cháy rừng**. Mô hình phải nhỏ và nhanh để chạy ngay trên drone.
- **Việc 1 — làm lại bài báo gốc (WACV 2025):** thành công. Chạy lại mô hình của tác giả cho **đúng từng con số** trong bài báo. Tự train lại được **0.608** (bài báo: **0.594**) — chênh lệch nằm trong mức "may rủi" bình thường.
- **Việc 1 còn tìm ra 4 lỗi/sai lệch** trong bài báo và code: code tắt mất bước "học trước trên ImageNet", bài báo ghi sai tốc độ học (1e-3, thật ra là 1e-4), một hàm "loss viền" luôn bằng 0, và một bài báo khác ghi nhầm số của 80 ảnh thành 40 ảnh.
- **Việc 2 — so sánh 5 phương pháp** trên cùng dữ liệu: FoSp 0.613, PIDNet-S gốc 0.594–0.608, Mask2Former 0.571, SegFormer-B2 0.485 (đều ở ngưỡng mặc định).
- **Việc 3 — phương pháp cải tiến BRRC** (thêm một "luật chấm điểm" tên Tversky khi train): trung bình 3 lần chạy **0.612** so với mốc cùng điều kiện **0.588**.
- **Việc 4 — chọn lại "ngưỡng tự tin"** (không cần train lại): BRRC lên **0.624**, mốc lên **0.597**, chênh lệch **+0.027** và lần này **chắc chắn về mặt thống kê** (p = 0.005). Lưu ý: bộ đề kiểm tra (test) đã từng được dùng trước đó nên kết quả có thể hơi "lạc quan".
- **Luôn trung thực:** không sửa dữ liệu, "niêm phong" bộ đề kiểm tra, viết luật trước khi làm, giữ lại cả kết quả xấu.

---

## 2. Từ điển

| Từ | Giải thích dễ hiểu |
|---|---|
| **Pixel (điểm ảnh)** | Ảnh số được ghép từ hàng triệu ô vuông màu rất nhỏ. Mỗi ô là một pixel. Ảnh 1080×1920 có hơn 2 triệu pixel. |
| **Phân đoạn ảnh (segmentation)** | Cho máy tính "tô màu" từng pixel: pixel này là **khói** hay **không phải khói (nền)**. Giống bài tập tô màu nhưng máy phải tự đoán chỗ nào cần tô. |
| **Mask (mặt nạ)** | Một tấm ảnh đen-trắng cùng kích thước ảnh gốc: trắng = khói, đen = nền. Là "đáp án tô màu". |
| **Nhãn (label)** | Đáp án đúng do con người (hoặc máy) làm sẵn để mô hình học theo. |
| **Mask vẽ tay** | Đáp án do **con người** tô cẩn thận — chính xác nhất. Dự án chỉ có 80 ảnh loại này (dùng làm đề kiểm tra). |
| **Bounding box (khung chữ nhật)** | Con người chỉ kẻ một hình chữ nhật quanh đám khói (nhanh hơn tô từng pixel rất nhiều). |
| **SAM** | Một mô hình AI rất lớn của Meta. Đưa cho nó một khung chữ nhật, nó tự tô mask bên trong. Nhanh nhưng **hay tô thiếu khói** (khói mỏng ở rìa hay bị bỏ). |
| **Pseudo-label (nhãn giả)** | Đáp án do máy (SAM) làm thay người. Gần đúng nhưng có lỗi. |
| **Train / Validation / Test** | Ba "chồng ảnh" tách riêng. **Train** = sách bài tập để học. **Validation (val)** = đề luyện thi để tự chọn cách học tốt nhất. **Test** = đề thi thật, chỉ mở một lần lúc cuối. |
| **Mô hình (model)** | Chương trình AI có hàng triệu "núm vặn" (tham số). Train là quá trình vặn các núm cho dự đoán đúng hơn. |
| **PIDNet-S** | Mô hình nhỏ và nhanh (7,7 triệu tham số) — đủ nhẹ để chạy trên drone. Là "học trò" trong bài báo gốc. |
| **Teacher–student (thầy–trò)** | Mô hình lớn (thầy, ví dụ SAM) làm đáp án, mô hình nhỏ (trò, PIDNet-S) học theo. Khi dùng thật chỉ cần trò → nhanh. |
| **Epoch** | Một lượt học hết toàn bộ sách bài tập. Train 50 epoch = học đi học lại 50 lượt. |
| **Batch** | Số ảnh học cùng lúc trước khi "vặn núm" một lần. Bài báo dùng 16. |
| **Micro-batch / tích lũy gradient** | Máy yếu không chứa nổi 16 ảnh một lúc, nên chia nhỏ (ví dụ 3+3+3+3+2+2) rồi cộng dồn kết quả trước khi vặn núm. Kết quả gần như nhau, chỉ khác một chi tiết nhỏ tên BatchNorm (bên dưới). |
| **BatchNorm** | Một bộ phận trong mô hình tính "điểm trung bình" của các ảnh đang học cùng lúc. Chia nhỏ batch làm nó thấy ít ảnh hơn → kết quả lệch chút xíu. Vì vậy mọi phép so sánh công bằng phải dùng **cùng** cách chia. |
| **Loss (hàm mất mát)** | "Điểm phạt" cho mỗi lần đoán sai. Train = tìm cách làm điểm phạt nhỏ nhất. Đổi cách tính điểm phạt có thể làm mô hình học khác đi. |
| **BCE, Tversky** | Hai cách tính điểm phạt. BCE phạt từng pixel sai. Tversky nhìn cả vùng và có thể phạt "bỏ sót khói" nặng hơn "tô thừa". |
| **Learning rate (tốc độ học)** | Mỗi lần vặn núm thì vặn mạnh hay nhẹ. Quá mạnh thì học loạn, quá nhẹ thì học chậm. |
| **ImageNet / học trước (pretrain)** | Cho mô hình học nhận biết đồ vật trên 1 triệu ảnh trước, rồi mới học khói. Giống học chữ cái trước khi học đọc. |
| **Augmentation** | Lật, xoay, đổi màu ảnh khi học để mô hình không "học vẹt". Chỉ làm trong lúc học, không lưu ra ổ cứng. |
| **Seed (hạt giống ngẫu nhiên)** | Máy dùng "tung xúc xắc" ở nhiều chỗ khi học. Seed là cách chọn bộ xúc xắc. Đổi seed → kết quả hơi khác. Chạy nhiều seed để biết đâu là "may mắn", đâu là "thật sự giỏi". |
| **Checkpoint** | "Ảnh chụp" các núm vặn của mô hình ở một thời điểm, lưu thành file để dùng lại hoặc học tiếp. |
| **IoU** | Đo độ trùng giữa vùng máy tô và vùng khói thật. IoU = (phần trùng nhau) ÷ (gộp cả hai vùng). Trùng khít = 1; không trùng chút nào = 0. **Ví dụ:** máy tô 100 pixel, khói thật 100 pixel, trùng 60 pixel → gộp lại 140 pixel → IoU = 60/140 ≈ 0.43. |
| **mIoU** | Trung bình IoU của mọi ảnh trong đề thi. **Chỉ số chính** của dự án. Ảnh không có khói mà máy cũng không tô gì → tính 1 điểm. |
| **Precision (độ chính xác)** | Trong những chỗ máy nói "có khói", bao nhiêu phần là khói thật? Cao = ít báo nhầm. |
| **Recall (độ bao phủ)** | Trong toàn bộ khói thật, máy tìm ra được bao nhiêu phần? Cao = ít bỏ sót. |
| **F1** | Điểm trung hòa giữa precision và recall. |
| *Ví dụ dễ nhớ* | Tưởng tượng thả lưới bắt cá: **precision** = trong lưới có bao nhiêu cá thật (không phải rác); **recall** = bắt được bao nhiêu phần trong tổng số cá dưới hồ. |
| **Ngưỡng (threshold)** | Với mỗi pixel, máy nói "tôi chắc 70% đây là khói". Ngưỡng 0.5 nghĩa là "chắc trên 50% thì tô". Hạ ngưỡng → tô nhiều hơn (bắt thêm khói nhưng có thể báo nhầm). |
| **Độ lệch chuẩn (±)** | Đo các lần chạy khác nhau bao nhiêu. "0.612 ± 0.015" = trung bình 0.612, thường lệch khoảng 0.015. |
| **p-value** | Xác suất thấy chênh lệch lớn như vậy **chỉ do may rủi**. p nhỏ hơn 0.05 thường được coi là "khá chắc chắn là thật". |
| **Ablation** | Thử bật/tắt từng phần của phương pháp để biết phần nào thật sự có ích. |
| **Đăng ký trước (pre-registration)** | Viết ra luật chơi **trước khi** làm thí nghiệm, để không ai "sửa luật sau khi biết kết quả". |
| **Khóa test, SHA-256** | SHA-256 là "dấu vân tay" của một file: đổi một chữ thì dấu vân tay khác hẳn. Trước khi chấm đề thi, dự án ghi dấu vân tay của code, mô hình và dữ liệu vào một file "niêm phong". Chương trình chấm từ chối chạy nếu có gì thay đổi, và từ chối chấm lần hai. |
| **GPU, VRAM** | GPU = card đồ họa giúp AI tính nhanh. VRAM = bộ nhớ riêng của GPU. Máy dự án có 6 GB VRAM, người dùng yêu cầu chỉ dùng tối đa 5 GB. |
| **Real-time** | Đủ nhanh để xử lý video ngay lập tức (bài báo gốc: khoảng 25 khung hình/giây trên máy tính nhỏ gắn drone). |
| **Knowledge distillation (KD, chưng cất kiến thức)** | Thầy lớn không chỉ đưa đáp án đúng/sai mà đưa cả "mức độ chắc chắn", trò học theo. |

---

## 3. Dự án này để làm gì?

Cháy rừng càng phát hiện sớm càng dễ dập. Khói thường xuất hiện trước khi thấy lửa. Drone bay trên rừng có thể chụp ảnh liên tục, nhưng cần một chương trình **tự nhận ra khói** — và phải chạy **ngay trên drone** (máy tính nhỏ, yếu), không gửi về máy chủ.

Dự án có 3 mục tiêu lớn (theo yêu cầu ban đầu của người dùng):

1. **Làm lại đúng một bài báo khoa học** (WACV 2025) như "mượn bài của người khác về chạy lại", không thay đổi gì trừ những chỗ máy yếu bắt buộc phải đổi.
2. **So sánh** với các phương pháp khác trên **cùng dữ liệu, cùng cách chấm**.
3. **Thử cải tiến** và báo cáo trung thực, kể cả khi cải tiến không hiệu quả.

---

## 4. Bài báo gốc (WACV 2025)

- **Tên:** *Detecting Wildfires on UAVs with Real-Time Segmentation Trained by Larger Teacher Models* — tác giả Pesonen và cộng sự (Phần Lan), hội nghị WACV 2025.
- **Ý tưởng:** con người chỉ cần kẻ **khung chữ nhật** quanh khói. **SAM** (thầy) tự tô mask trong khung. **PIDNet** (trò, nhỏ và nhanh) học từ các mask đó. Khi dùng thật chỉ cần PIDNet → chạy khoảng 25 khung hình/giây trên máy Jetson Orin NX gắn drone.
- **Kết quả chính bài báo công bố** (đề thi 80 ảnh mask vẽ tay):
  - PIDNet-S: mIoU **0.594**, precision 0.891, recall 0.645, F1 0.707.
  - Tách nguồn: ảnh drone Boreal **0.689**, ảnh camera tháp AIFM **0.498**.
  - PIDNet-M 0.606, PIDNet-L 0.594. Mask SAM so với mask vẽ tay: 0.636 (recall chỉ 0.693 → SAM tô thiếu).
  - Tốt nhất trong bài: thầy Swin-B (học từ khung) → trò PIDNet-M **0.643**.
- **Code** công khai trên GitLab (giấy phép MIT), kèm 4 file mô hình đã train sẵn.

---

## 5. Dữ liệu

### 5.1 Nguồn ảnh

| Nguồn | Là gì | Tải và kiểm tra |
|---|---|---|
| **Boreal Forest Fire Subset C** | Ảnh drone chụp các đám cháy thí nghiệm ở rừng Phần Lan (kho dữ liệu Fairdata, giấy phép CC BY 4.0) | Gói zip 479 MB. **Cả 4 392 file khớp đúng dấu vân tay SHA-256** do kho công bố: 0 sai, 0 thiếu, 0 thừa. |
| **AI For Mankind (bản sắp xếp lại của tác giả)** | Ảnh camera đặt trên tháp quan sát ở Mỹ | Zip 246 MB từ Google Drive của tác giả. Không có dấu vân tay chính thức để so, chỉ kiểm tra được số lượng và cấu trúc khớp bài báo. |
| Croatia FESB (41 ảnh) | Dùng cho Bảng 6 bài báo | ❌ Không lấy được, bài báo cũng không ghi rõ 8 ảnh nào bị loại. |
| AIFM không có khói (623 ảnh) | Dùng cho Bảng 7 (đo báo nhầm) | ❌ Không lấy được. |

### 5.2 Cách chia dữ liệu (gọi là **Protocol P**) — đúng y bài báo, không chia lại

| Chồng ảnh | AIFM | Boreal | Tổng | Đáp án |
|---|---|---|---|---|
| Train (học) | 2 068 | 1 184 | **3 252** | Mask SAM (nhãn giả) |
| Validation (luyện thi) | 453 | 248 | **701** | Mask SAM |
| Test (thi thật) | 40 | 40 | **80** | **Mask vẽ tay** |

- Bài báo chia sao cho ảnh gần giống nhau không nằm ở hai chồng khác nhau (ảnh Boreal cách nhau khoảng 120 giây; ảnh AIFM không chung vị trí/hướng nhìn).
- Có danh sách file kèm dấu vân tay: `data/manifests/protocol_P_manifest.csv`.
- **Protocol B** (chỉ ảnh Boreal, 1184/248/40) cũng đã chuẩn bị nhưng **không dùng để train**, để không trộn hai kiểu so sánh.

### 5.3 Những điểm lạ trong dữ liệu (ghi lại, **không sửa**)

- 906 ảnh train + 210 ảnh val Boreal có kích thước 2048×1080 (bài báo ghi 1080×1920). Ảnh AIFM 640×480. Code gốc kéo giãn tất cả về 1080×1920 → hình bị méo nhẹ. Dự án giữ nguyên như code gốc.
- 34 ảnh train và 21 ảnh val không có mask SAM → được coi là "ảnh không có khói".
- 1 ảnh (`evoDJI_0001_frame23`) có khung rỗng nhưng lại có mask SAM.
- Khói ở ảnh Boreal chiếm trung bình khoảng 22% ảnh; ở AIFM chỉ khoảng 0,5% (khói rất nhỏ, ở xa) → AIFM khó hơn nhiều.
- Mask SAM chỉ phủ khoảng 47–48% diện tích khung người kẻ (trung vị) → thêm bằng chứng SAM "tô dè dặt".

### 5.4 Đề thi được bảo vệ ra sao

Ảnh và mask của 80 ảnh test **chỉ được tính dấu vân tay**, không mở ra xem, không thống kê, cho tới đúng lúc chấm chính thức. Không tạo ảnh giả, không nhân bản ảnh, không bỏ ảnh khó, không đổi danh sách.

---

## 6. Luật chơi trung thực

Đây là phần quan trọng nhất — giống luật thi cử:

1. **Không sửa dữ liệu:** không thêm, bớt, đổi nhãn hay chia lại ảnh.
2. **Niêm phong đề thi (khóa test):** trước mỗi lần chấm test, ghi dấu vân tay SHA-256 của code, mô hình, dữ liệu vào một file khóa (`reports/locks/`). Chương trình chấm (`research_extension/eval/final_test_eval.py`) **từ chối chạy** nếu có gì thay đổi, và **từ chối chấm lần thứ hai**.
3. **Chỉ chọn bằng đề luyện thi (validation):** mọi lựa chọn (mô hình nào, checkpoint nào, ngưỡng nào) đều dựa trên validation, không bao giờ dựa trên test.
4. **Viết luật trước (đăng ký trước):** ví dụ `BRRC_DESIGN_PREREGISTRATION.md`, `FINAL_EVALUATION_LOCK.md`, `THRESHOLD_CALIBRATION_PREREG.md`.
5. **Giữ mọi kết quả**, kể cả lần chạy hỏng hay kết quả xấu (`reports/EXPERIMENT_LEDGER.csv` — sổ ghi chép thí nghiệm, hiện có 23 dòng).
6. **Ghi mọi sai khác** so với bài báo kèm lý do (`reports/PROTOCOL_LOCK.md`).
7. **Không tuyên bố quá mức** (không nói "đầu tiên trên thế giới" khi chưa chắc).

**Sự cố đã ghi lại thật thà (12/10):** hai lần niêm phong đầu bị lỗi đường dẫn file, chương trình dừng **trước khi** đọc bất kỳ ảnh test nào. Sửa lỗi làm đổi dấu vân tay code, nên hai khóa cũ bị đánh dấu "VOID" (hủy) và làm khóa mới (`reports/STAGE1_TEST_LOCK.md`).

---

## 7. Máy tính và phần mềm

| Thành phần | Thông tin |
|---|---|
| Máy | Laptop Windows 11, CPU AMD Ryzen 7 7840HS, RAM 15,3 GB |
| GPU | NVIDIA RTX 3050 Laptop 6 GB (Windows chiếm sẵn khoảng 0,8–1 GB) |
| Giới hạn do người dùng đặt | Dùng tối đa **5 GB VRAM** (vì còn chạy dự án khác), CPU chạy nhẹ nhất có thể |
| Python / thư viện chính | Python 3.8.20, PyTorch 2.4.1 (CUDA 11.8), torchvision 0.19.1, torchmetrics 1.5.2, torcheval 0.0.7, OpenCV 4.10 |
| Môi trường riêng | `envs/wfseg_py38` (PIDNet), `envs/cmp_py38` (thêm transformers 4.46.3, mmcv 1.6.2 cho SegFormer/Mask2Former/FoSp), `envs/docs` (đọc PDF, làm báo cáo Word) |
| Công cụ mang theo | Git bản portable (máy không có git), `uv` để cài Python |

Danh sách thư viện đầy đủ: `configs/requirements_lock_*.txt`, mô tả: `reports/environment.md`.

---

## 8. Giai đoạn 1: làm lại bài báo gốc

### 8.1 Các bước

1. **Tải code** của tác giả (bản ngày 14/08/2025). Kiểm tra: từ lúc bài báo ra đến nay, code học/chấm **không đổi**.
2. **Đọc hết code** và so từng chi tiết với bài báo (bảng so sánh: `configs/paper_config_vs_actual_config.csv`).
3. **Chấm lại 4 mô hình tác giả công bố** → khớp **tuyệt đối** mọi con số trong Bảng 2, 4, 8 của bài báo. Điều này chứng minh dữ liệu, cách chia và cách chấm của dự án là đúng.
4. **Tự train lại** PIDNet-S hai kiểu (E0 và E0-IN).

### 8.2 Các phát hiện về bài báo và code

| Mã | Phát hiện | Ý nghĩa |
|---|---|---|
| D-1 | Code phát hành **tắt** bước học trước ImageNet (`if False:`) | Ai chạy y nguyên code sẽ được kết quả kém (0.474) |
| D-2 | **"Loss viền" luôn bằng 0**: nhãn viền bị chia 255 nên thành 0 hoặc 0,004, mà hàm loss chỉ đếm pixel có giá trị đúng bằng 1 | Nhánh dự đoán viền của PIDNet không bao giờ được học. Hai dòng "đầy đủ" và "bỏ loss viền" ở Bảng 8 thật ra là **cùng một phép tính**, vậy mà điểm test khác nhau 0.594 và 0.633 → **chỉ riêng may rủi đã làm lệch khoảng 0.04** |
| D-3 | Bài báo chọn mô hình theo điểm val cao nhất, nhưng code chấm lại nạp mô hình có "điểm phạt" val thấp nhất | Dự án báo cáo **cả hai** |
| D-4 | Tham số xác suất augmentation bị truyền sai chỗ → chọn đều 12 kiểu biến đổi | Ghi nhận, không sửa |
| D-5 | Kiểu biến đổi "cắt ảnh" không bao giờ chạy (gõ sai tên `crop` ≠ `random_crop`) | Ghi nhận, không sửa |
| D-6 | Code dùng `pos_weight=2.5` (phạt bỏ sót khói nặng hơn) — bài báo không nhắc | Giữ như code |
| D-7 | Bài báo ghi tốc độ học **1e-3**, code ghi **1e-4** | Đã điều tra (bên dưới) |
| D-8 | Ảnh không có khói → IoU = 1 bất kể dự đoán | Giữ như code |

### 8.3 "Điều tra pháp y" checkpoint của tác giả

Giống thám tử: không có nhật ký train của tác giả, nên soi chính file mô hình họ công bố.

- **Tốc độ học thật là 1e-4:** do loss viền = 0, một số núm vặn của nhánh viền không bao giờ được học, chỉ bị "co nhỏ" dần theo một công thức cố định (weight decay). Mô phỏng lại công thức từng bước cho kết quả **khớp đến từng bit** khi tốc độ học = 1e-4 — và tính ra luôn mô hình của tác giả dừng ở **epoch 37** (bản M: 50, bản L: 21). Với 1e-3 thì không khớp.
- **Tác giả có học trước ImageNet:** lớp đầu tiên của mô hình tác giả có "hoa văn" giống hệt mô hình đã học ImageNet (độ giống 0.964, còn mô hình học từ đầu chỉ 0.0006).
- **Phát hiện phụ:** bài báo dữ liệu Scientific Data ghi chất lượng SAM "trên 40 ảnh" là 0.636 — thực ra đó là số của 80 ảnh. Đo đúng trên 40 ảnh Boreal là **0.646**.

### 8.4 Kết quả Giai đoạn 1 (đề thi 80 ảnh)

| Mô hình | mIoU | Boreal | AIFM | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| Bài báo công bố (PIDNet-S) | 0.594 | 0.689 | 0.498 | 0.891 | 0.645 | 0.707 |
| Mô hình tác giả, dự án chấm lại | **khớp tuyệt đối** | | | | | |
| E0: chạy y nguyên code (không ImageNet) | 0.474 | 0.738 | 0.210 | 0.678 | 0.524 | 0.561 |
| **E0-IN: bật lại ImageNet như tác giả thật sự làm** | **0.608** | 0.697 | 0.518 | 0.877 | 0.656 | 0.719 |
| E0-IN (checkpoint phụ) | 0.593 | 0.719 | 0.466 | 0.859 | 0.626 | 0.699 |
| Mask SAM so với mask vẽ tay | 0.636 | 0.646 | 0.626 | 0.912 | 0.693 | 0.754 |

Validation: mô hình tác giả 0.540 (bài báo ghi 0.540 ✓), E0-IN 0.525, E0 0.376.

**Kết luận:** làm lại **thành công** (0.608 so với 0.594, chênh 0.014 — nhỏ hơn mức may rủi 0.04).

### 8.5 Phần không làm lại được

Thầy BoxSnake (không có code), đo tốc độ trên Jetson (không có máy), Bảng 6 và 7 (thiếu dữ liệu), train lại PIDNet-M/L (tốn quá nhiều thời gian GPU).

---

## 9. Khảo sát 10 phương pháp

Đọc các bài báo liên quan (file `reports/literature_review.md`, bảng `reports/method_comparison.csv`). Hầu hết **không so trực tiếp được** vì dùng dữ liệu khác, cách chấm khác.

| Phương pháp | Năm | Ý chính | So trực tiếp được? |
|---|---|---|---|
| PIDNet teacher–student (WACV) | 2025 | Bài gốc, thầy SAM → trò PIDNet | ✅ chính là bài gốc |
| FCRF-Net | 2026 | Mạng "định tuyến" theo độ không chắc chắn, thử trên Boreal (IoU 0.86) | ❌ ảnh 512 px, không rõ đáp án test, không có code |
| FSSNet | 2026 | Phân đoạn cả lửa và khói từ drone | ❌ không đọc được toàn văn |
| SegFormer | 2021 | Mô hình transformer phổ biến | (đã chạy trong dự án) |
| CoSW | 2024 | Xử lý nhãn khói bị sai | ❌ không có code |
| DSA | 2024 | Loss giúp phân biệt khói/nền | (đã cài lại và chạy) |
| FoSp | 2024 | Mạng chuyên khói nhỏ (tách khói khỏi nền) | (đã chạy bằng code gốc) |
| Trans-BVM | 2022 | Đo độ không chắc chắn khi gán nhãn | ❌ dữ liệu khác |
| FCSNet | 2025 | Lai Transformer–CNN, xử lý tần số | ❌ chỉ có tóm tắt |
| Mask2Former | 2022 | Mô hình phân đoạn đa năng | (đã chạy trong dự án) |

Thêm: bài **MultiNatSmoke** (WACV 2026) — nguồn "công thức train" cho SegFormer/Mask2Former; các bài về loss (Tversky 2017, Focal Tversky, SVLS, ADELE…). Tất cả PDF tải được nằm trong `paper/` (bản PDF không đưa lên GitHub vì bản quyền).

---

## 10. Tìm "chỗ trống" để cải tiến

(File `reports/research_gap.md`.) Chỉ dùng số bài báo công bố + dữ liệu train/val, **không** dùng điểm test tự tính.

- Đáp án train/val là của **SAM** (tô thiếu: precision 0.912, recall 0.693), còn đề thi là **mask vẽ tay**.
- Học trò PIDNet **thừa hưởng** tật tô thiếu (recall chỉ 0.645 — điểm yếu nhất).
- Các cách xử lý cũ thường làm mềm viền **đều hai phía** với độ rộng cố định.
- → Ý tưởng **BRRC**: (1) giảm phạt ở dải nền **ngay ngoài** mask SAM (nơi khói bị bỏ sót hay nằm), độ rộng dải **theo kích thước đám khói**; (2) thêm loss **Tversky** để phạt bỏ sót nặng hơn.
- **Nói thật:** cả hai ý đều **đã có người làm** ở dạng gần giống → không gọi là thuật toán mới, chỉ là một **nghiên cứu thực nghiệm có kiểm soát**.

---

## 11. Giai đoạn 2a: so sánh 5 phương pháp

### 11.1 Người dùng chọn

PIDNet-S (mốc), **SegFormer-B2**, **DSA**, **FoSp**, **Mask2Former** — và yêu cầu không vượt 5 GB VRAM, CPU nhẹ. Tất cả dùng **cùng Protocol P**, cùng 80 ảnh test, cùng chương trình chấm.

### 11.2 Mỗi phương pháp được chạy thế nào

| Phương pháp | Lấy từ đâu | Cách train | Điều chỉnh bắt buộc do máy yếu |
|---|---|---|---|
| **Mốc PIDNet-S 5 GB** (E0IN-m3) | Code gốc WACV | Như E0-IN | Chia batch 16 thành micro-batch 3 (E0-IN dùng 4 và hơi vượt 5 GB) |
| **SegFormer-B2** | Thư viện Hugging Face, theo "công thức" bài MultiNatSmoke | Ảnh 512×512, 20 epoch, batch 32 | Micro-batch 2. Bài MultiNatSmoke chọn mô hình trên **test** — dự án chọn trên validation |
| **Mask2Former Swin-T** | Hugging Face, công thức MultiNatSmoke | 512×512, 20 epoch, batch 32 | Micro-batch 2 (không có BatchNorm nên kết quả y hệt) |
| **FoSp** | **Code chính thức**, config gốc | 40 000 bước, batch 6, ảnh 512 | Micro-batch 2×3. Thêm vài "miếng vá" môi trường để code cũ chạy được trên PyTorch mới (không đổi phép tính). Code gốc **thiếu** hàm chấm "SmokeSeg" dùng để chọn mô hình → phải dựng lại |
| **DSA** | **Tự viết lại** (tác giả không công bố code) | Như mốc PIDNet + loss DSA | Hai chi tiết (ε, vị trí lấy đặc trưng) phải tự đoán |

Vì sao SegFormer/Mask2Former không lấy repo gốc: repo gốc cần thư viện rất cũ phải tự biên dịch (mmcv-full cũ, detectron2), không chạy được trên Windows + PyTorch 2.4 không có trình biên dịch.

### 11.3 Kết quả (đề thi 80 ảnh, ngưỡng mặc định, mỗi phương pháp 1 seed)

| Phương pháp | mIoU | Boreal | AIFM | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| FoSp (ngưỡng 0.4 của config gốc) | **0.613** | 0.674 | **0.551** | 0.864 | 0.663 | **0.724** |
| FoSp (ngưỡng 0.5) | 0.600 | 0.659 | 0.539 | 0.868 | 0.635 | 0.712 |
| DSA trên PIDNet-S | 0.594 | 0.693 | 0.496 | 0.829 | 0.666 | 0.706 |
| Mốc PIDNet-S 5 GB | 0.584 | 0.665 | 0.502 | 0.851 | 0.633 | 0.698 |
| Mask2Former | 0.571 | 0.694 | 0.448 | 0.850 | 0.604 | 0.674 |
| SegFormer-B2 | 0.485 | 0.672 | 0.298 | 0.811 | 0.522 | 0.590 |

**Sau đó (30/10):** người dùng quyết định **bỏ DSA** khỏi so sánh chính (vì chỉ là bản tự viết lại); kết quả DSA vẫn được giữ trong báo cáo, không xóa.

**Phát hiện thêm (30/10):** FoSp có "tung xúc xắc" ngay cả khi dự đoán (dòng 173 file `FOSP_main.py` dùng `np.random.randn`). Cùng một ảnh, hai lần chạy cho diện tích khói 7,28% và 7,11%. Khi cố định seed, điểm test FoSp ở ngưỡng 0.4 là 0.6123 (lần trước không cố định: 0.6134) → dao động khoảng 0.001.

### 11.4 Mức độ "làm lại chuẩn" của từng phương pháp

- **Làm lại chuẩn (clone code gốc + chạy + so số bài báo):** chỉ **PIDNet-S WACV**.
- **Chạy bằng code gốc nhưng trên dữ liệu khác:** FoSp (bài báo FoSp dùng bộ SmokeSeg).
- **Tự cài lại:** SegFormer-B2, Mask2Former (theo công thức bài khác), DSA (từ mô tả bài báo).
- Các bài báo gốc **đều chỉ báo cáo 1 lần chạy**, không nói seed.

---

## 12. Giai đoạn 2b: phương pháp BRRC

### 12.1 Thiết kế (viết trước khi train — `reports/BRRC_DESIGN_PREREGISTRATION.md`)

BRRC = mốc PIDNet-S 5 GB + một hoặc hai thứ sau, **không sửa nhãn**, chỉ đổi cách phạt:

- **BR (giảm phạt dải nền ngoài viền):** dải rộng r = ρ×√(diện tích khói), giới hạn 3–40 pixel. Pixel nền trong dải được phạt nhẹ dần khi càng gần khói.
- **RC (Tversky):** α = 0.3, β = 0.7 (phạt bỏ sót nặng hơn tô thừa), nhân hệ số λ.

### 12.2 Các lần thử (mỗi lần 50 epoch)

| Mã | Thử gì | Val mIoU tốt nhất | Recall | Precision |
|---|---|---|---|---|
| Mốc (3 seed: 42/7/2026) | — | 0.527 / 0.527 / 0.529 (TB 0.528 ± 0.001) | 0.62–0.66 | 0.74–0.76 |
| E1a | BR, ρ = 0.10 | 0.507 | 0.632 | 0.803 |
| E1b | BR, ρ = 0.25 | 0.520 | 0.626 | 0.745 |
| E2a | Tversky λ = 1 | 0.553 | 0.696 | 0.760 |
| **E2b** | **Tversky λ = 5** | **0.587** | 0.700 | 0.788 |
| E3 | BR ρ=0.25 + Tversky λ=5 | 0.561 | 0.663 | 0.768 |
| E2b seed 7 / seed 2026 | — | 0.575 / 0.558 | | |

Máy **tự chọn** theo validation: ρ tốt nhất = 0.25, λ tốt nhất = 5, biến thể tốt nhất = **E2b** (E3 kém hơn). Từ đây "BRRC" = mốc + Tversky λ=5.

### 12.3 Chấm test một lần (khóa `FINAL_BRRC`, 30/10)

| Lần chạy | mIoU | Boreal | AIFM |
|---|---|---|---|
| E1a | 0.617 | 0.712 | 0.521 |
| E1b | 0.608 | 0.698 | 0.519 |
| E2a | 0.571 | 0.628 | 0.514 |
| E2b (seed 42) | 0.624 | 0.689 | 0.559 |
| E3 | 0.614 | 0.673 | 0.554 |
| BRRC seed 7 | 0.595 | 0.681 | 0.509 |
| BRRC seed 2026 | 0.616 | 0.689 | 0.544 |

(E1a điểm test cao dù điểm val thấp nhất → minh họa: luyện thi bằng đáp án SAM và thi bằng đáp án vẽ tay **không giống nhau hoàn toàn**. Không được dùng điểm test để chọn lại.)

### 12.4 So sánh chính: BRRC với mốc, mỗi bên 3 seed (ngưỡng 0.5)

| Chỉ số | Mốc | BRRC | Chênh | p |
|---|---|---|---|---|
| mIoU | 0.588 ± 0.004 | **0.612 ± 0.015** | +0.024 | 0.10 |
| Precision | 0.829 | 0.900 | **+0.071** | 0.013 |
| Recall | 0.658 | 0.659 | +0.001 | 0.97 |
| F1 | 0.700 | 0.730 | +0.030 | 0.06 |
| AIFM | 0.484 | 0.538 | +0.054 | 0.05 |
| Boreal | 0.692 | 0.686 | −0.006 | 0.77 |

**Kết luận theo luật đã viết trước:** mIoU tăng (đạt), **nhưng recall không tăng** (không đạt vế này), p = 0.10 nên **chưa đủ chắc chắn**. BRRC giúp vì **giảm báo nhầm** (precision tăng), đặc biệt ở ảnh AIFM — **ngược với dự định** ban đầu là tăng recall. Phần BR (giảm phạt dải viền) là **kết quả âm** (không có ích).

---

## 13. Vòng 2: chọn lại ngưỡng

Ngày 31/10. Ý tưởng: thay vì luôn "chắc trên 50% mới tô", tìm mức tự tin tốt nhất cho từng mô hình — **không cần train lại**.

- **Luật viết trước:** `reports/THRESHOLD_CALIBRATION_PREREG.md`.
- **Cách làm:** thử 19 ngưỡng 0.05–0.95 trên **701 ảnh validation**, chọn ngưỡng cho mIoU cao nhất. Rồi chấm test **một lần** (khóa `R2_THRESHOLD`).
- **Kiểm tra độ tin cậy:** ở ngưỡng 0.5, điểm validation khớp tuyệt đối số ghi lúc train; điểm test của 9 mô hình khớp tuyệt đối các lần chấm trước.

| Mô hình | Ngưỡng chọn | mIoU ở 0.5 | **mIoU ở ngưỡng mới** | Thay đổi |
|---|---|---|---|---|
| Mốc 5 GB (3 seed) | 0.40 / 0.30 / 0.30 | 0.588 ± 0.004 | **0.597 ± 0.003** | +0.009 |
| **BRRC (3 seed)** | 0.55 / 0.25 / 0.40 | 0.612 ± 0.015 | **0.624 ± 0.006** | +0.012 |
| PIDNet-S làm lại (E0-IN) | 0.35 | 0.608 | 0.630 | +0.023 |
| FoSp | 0.35 | 0.612 (ở 0.4) | 0.617 | +0.005 |
| Mask2Former | 0.25 | 0.571 | 0.625 | +0.054 |
| SegFormer-B2 | 0.25 | 0.485 | 0.561 | +0.076 |

**BRRC so với mốc, cả hai ở ngưỡng mới:** mIoU **+0.027 (p = 0.005 — khá chắc chắn)**, F1 +0.030 (p < 0.001), precision +0.109 (p = 0.03), recall −0.031 (không chắc), AIFM +0.068, Boreal −0.013.

**Điều học được:**
- Độ dao động của BRRC giữa các seed giảm từ 0.015 xuống 0.006 → phần lớn "may rủi" trước đây chỉ là do mỗi lần chạy có "mức tự tin" khác nhau.
- Hầu hết mô hình cần ngưỡng **thấp hơn 0.5**, vì đáp án SAM tô thiếu khiến mô hình "rụt rè".
- SegFormer và Mask2Former được lợi nhiều nhất → so ở ngưỡng 0.5 cố định đã hơi bất lợi cho chúng.
- Không phải ai cũng lợi: BRRC seed 42 giảm 0.624 → 0.619.
- **Giới hạn:** đề thi 80 ảnh **đã được xem ở vòng trước** → đây là "thi lại đề cũ", có thể hơi lạc quan.

---

## 14. Những việc đã hủy hoặc chưa làm

| Việc | Tình trạng |
|---|---|
| **Làm lại FoSp trên bộ dữ liệu gốc SmokeSeg** | Đã tải SmokeSeg (637 MB, 6 144 ảnh, chia 5344/300/500), kiểm tra, viết cấu hình, train tới bước 3 000/120 000 rồi **hủy theo quyết định người dùng (30/10)** — muốn mọi mô hình chỉ dùng Protocol P. Đề thi SmokeSeg **chưa từng chấm**. |
| Train lại PIDNet-M/L | Không làm (tốn GPU) |
| Chạy thêm seed cho FoSp/SegFormer/Mask2Former | Đã tính: khoảng 66 giờ trên máy hiện tại; chưa làm |
| Vòng cải tiến đề xuất: sửa loss viền, tăng λ lên 10, EMA/SWA, loss Lovász | Đã giải thích, chưa chạy |
| Cách nhanh khác: trộn trọng số 3 seed, lật ảnh khi dự đoán, hậu xử lý, ghép 3 mô hình, train ngắn 10 epoch | Đã đề xuất, chưa chạy (mới làm "chọn lại ngưỡng") |

---

## 15. Ý tưởng Hybrid KD

### 15.1 Ý tưởng (file `reports/HYBRID_KD_FRAMEWORK.md`)

"Hai thầy dạy một trò": trò PIDNet-S học từ **SAM** (đáp án cứng: có/không) **và** **FoSp** (đáp án mềm: "khoảng 30% là khói"). Khi dùng thật chỉ cần trò → vẫn nhanh. Có công thức loss, bước kiểm tra trước (nếu FoSp chỉ chép lại SAM thì dừng), kế hoạch thí nghiệm, ước tính 1,7 ngày GPU.

### 15.2 Thẩm định độc lập (file `thamdinh_novelty_hybrid_sam_fosp_pidnet.md`, 31/10)

- **Từng mảnh đều đã có người làm:** WISE 2026 (thầy cho đáp án mềm theo vùng, ảnh vệ tinh), Boxes2Pixels 2026 (dùng khung + SAM, tự sửa chỗ SAM bỏ sót — dự án đã kiểm tra tóm tắt bài này), DeTD 2026, MICCAI 2026, ASDT, FOTF… Chưa thấy ai làm **đúng tổ hợp** SAM + FoSp + ràng buộc khung + PIDNet-S cho khói drone.
- **Tên tạm:** CBD-KD (học từ thầy được train chéo, ràng buộc theo khung, xử lý chỗ hai thầy bất đồng).
- **4 vấn đề phải sửa trước:** (1) FoSp đã học chính các ảnh train nên có thể chép lại SAM → cần train FoSp **chéo** (chia phần); (2) đáp án mềm và đáp án cứng có thể "kéo ngược nhau"; (3) công thức có `logit(0)` = vô cực → phải kẹp giá trị; (4) cách đặt trọng số lại bỏ qua đúng vùng khói mỏng cần học.
- Dự án đã kiểm tra một số điểm: "mâu thuẫn 0.608 vs 0.588" **không phải mâu thuẫn** (hai cấu hình khác nhau, cùng cách chấm); cách xử lý màu ảnh của FoSp và PIDNet tương đương; cần cố định seed vì FoSp ngẫu nhiên.
- **Chi phí ước tính** nếu làm đủ: khoảng 4,7 ngày trên máy hiện tại. **Chưa chạy.**

---

## 16. Chuyện vận hành

### 16.1 Hệ thống chạy tự động

- **Hàng đợi** (`tools/scripts/queue_runner.py`, danh sách việc `configs/queue.json`, 22 việc): tự train, tự chấm test có khóa, tự chạy tiếp sau khi máy tắt, tự ghi báo cáo CSV/Word mỗi ngày (`reports/STATUS_REPORT_*.docx`), tự lưu git.
- **Lệnh dễ dùng:** `train.cmd` (chạy/chạy tiếp), `stop.cmd` (dừng an toàn — đợi lưu xong epoch đang chạy), `stop.cmd now` (dừng ngay), `watch.cmd` (xem tiến độ trực tiếp).
- Người dùng tạm dừng/chạy lại **rất nhiều lần** (máy còn dùng việc khác); mỗi lần đều chạy tiếp từ checkpoint, chỉ mất tối đa phần epoch đang dở.

### 16.2 Sự cố đã gặp và cách xử lý

| Sự cố | Xử lý |
|---|---|
| Lần train đầu (E0) sập vì hết bộ nhớ ảo Windows (lỗi 1455) khi dùng quá nhiều luồng đọc ảnh | Giảm luồng, thêm khả năng chạy tiếp từ checkpoint đầy đủ |
| GPU treo và máy khởi động lại giữa chừng (epoch 27 của E0-IN) | Chạy tiếp từ checkpoint |
| Lỗi đường dẫn khi niêm phong test lần đầu | Hủy khóa (VOID), làm khóa mới — không ảnh test nào bị đọc |
| SegFormer hết bộ nhớ với micro-batch 8 và 4 | Dùng micro-batch 2 |
| FoSp: mmcv mới không hợp, thiếu thư viện, plugin tự biên dịch lại liên tục làm GPU chỉ chạy 4% | Dùng mmcv 1.6.2, thêm các "miếng vá" không đổi phép tính |
| FoSp chạy lại từ đầu thay vì chạy tiếp (tùy chọn chạy tiếp trong config bị code gốc ghi đè) | Truyền đúng cờ `--auto-resume`; dừng kịp trước khi ghi đè gì |
| Hàng đợi đếm nhầm việc "máy tắt" thành "lỗi" | Sửa để coi là tạm dừng |
| Hàng đợi vô tình lưu 4 file FoSp (mỗi file khoảng 760 MB) vào git | Bỏ khỏi git (file vẫn còn trên ổ) |
| Mất vài phút đến 12 phút train mỗi khi máy tắt trước lúc lưu epoch | Sửa script dừng: nếu vừa lưu dưới 3 phút thì dừng ngay; nếu việc mới bắt đầu thì đợi lưu epoch đầu |

### 16.3 Tăng tốc (không làm đổi kết quả)

- Đọc ảnh validation bằng 2 luồng thay vì 1: một epoch PIDNet từ khoảng 830 giây xuống khoảng 655 giây (một lần train 50 epoch còn khoảng 9 giờ thay vì 11,5 giờ).
- Mask2Former micro-batch 1 → 2 (không có BatchNorm nên kết quả y hệt).
- Đã đo và **không** dùng: cuDNN benchmark (không nhanh hơn), tính toán độ chính xác thấp (nhanh nhưng làm khác kết quả).
- Không tăng tốc độ học hay cắt epoch, vì sẽ phá tính so sánh.

### 16.4 Thời gian train đo thật (RTX 3050)

PIDNet-S/BRRC: khoảng 9,3 giờ một lần. FoSp: khoảng 24 giờ. Mask2Former: 5,1 giờ. SegFormer-B2: 3,7 giờ. Trên card RTX 5070 Ti/5080 16 GB ước tính nhanh hơn khoảng 5–7 lần (chưa đo).

---

## 17. Demo, bản sao, GitHub, CV

- **Demo** (`demo\demo.cmd`): đưa ảnh vào, ra ảnh ghép 6 ô (ảnh gốc + 5 mô hình, khói tô đỏ) và file `summary.csv`. 6 ảnh mẫu lấy từ **validation**. Tự chuyển sang CPU nếu GPU đang bận train.
- **Bản sao mang sang máy khác:** thư mục `D:\wildfire_research_portable` (2,71 GB) và file zip. Bỏ môi trường Python (khoảng 11 GB), lịch sử git (khoảng 2 GB), checkpoint trung gian (khoảng 9 GB). Có script `setup_new_machine.ps1` tự cài, tự kiểm tra dữ liệu, tự nhận GPU (dòng RTX 50 cần PyTorch mới). Đã thử demo trên bản sao → khớp bản gốc (riêng FoSp lệch nhẹ do tự ngẫu nhiên).
- **GitHub** (`github.com/ducsenpai000-creator/wildfire_research`, đẩy ngày 24/10): 154 file gồm code, báo cáo, README tiếng Anh cho nhà tuyển dụng. **Chưa cập nhật** các kết quả sau ngày 24/10 (FoSp, BRRC 3 seed, chọn lại ngưỡng).
- **CV** (`Tran_Minh_Duc.pdf`): dựng lại theo mẫu CV có sẵn, thêm dự án wildfire với số liệu thật; tìm danh sách việc thực tập AI/dữ liệu ở TP.HCM. (Các file PDF cá nhân không đưa vào git/GitHub.)

---

## 18. Bản đồ các file

| File | Nội dung |
|---|---|
| `reports/final_report.md` | Báo cáo kỹ thuật cuối (bản đầy đủ cho người trong ngành) |
| `reports/PROTOCOL_LOCK.md` | Luật chơi, cấu hình, mọi sai khác so với bài báo, các phiên bản bổ sung |
| `reports/data_integrity.md` | Kiểm tra dữ liệu |
| `reports/environment.md` | Máy và phần mềm |
| `reports/baseline_reproduction.md`, `reproduction_gaps.md`, `baseline_comparison.csv` | Giai đoạn 1 |
| `reports/literature_review.md`, `method_comparison.csv` | Khảo sát 10 phương pháp |
| `reports/research_gap.md`, `gap_evidence_train_sam_vs_bbox.json` | Chỗ trống nghiên cứu |
| `reports/BRRC_DESIGN_PREREGISTRATION.md`, `FINAL_EVALUATION_LOCK.md` | Luật viết trước cho BRRC |
| `reports/THRESHOLD_CALIBRATION_PREREG.md`, `threshold_calibration_val.json/.csv`, `R2_threshold_test_summary.csv` | Vòng chọn lại ngưỡng |
| `reports/HYBRID_KD_FRAMEWORK.md`, `thamdinh_novelty_hybrid_sam_fosp_pidnet.md` (thư mục gốc) | Ý tưởng Hybrid KD và thẩm định |
| `reports/EXPERIMENT_LEDGER.csv` | Sổ ghi mọi lần chạy (23 dòng) |
| `reports/locks/`, `reports/test_results/` | File niêm phong và kết quả chấm test |
| `reports/STATUS_REPORT*.csv/.docx` | Báo cáo tiến độ hằng ngày |
| `research_extension/` | Code của dự án (train, chấm, BRRC, DSA, so sánh, pháp y) |
| `third_party/` | Code gốc WACV và FoSp — **không sửa** |
| `configs/` | Cấu hình, hàng đợi, danh sách thư viện |
| `experiments/` | Nhật ký từng lần train (`epochs.csv`, …) và checkpoint |
| `demo/` | Demo |
| `PORTABLE_README.md` (trong bản sao) | Hướng dẫn chạy trên máy khác |

---

## 19. Giới hạn

1. **Đáp án luyện thi là của SAM** (tô thiếu) nên chọn mô hình/ngưỡng theo validation có thể lệch so với đáp án vẽ tay.
2. **Đề thi nhỏ** (80 ảnh, mỗi nguồn 40) nên kết quả dao động; chính bài báo gốc cho thấy may rủi khoảng 0.04.
3. **Đề thi đã dùng lại** ở vòng chọn ngưỡng.
4. **Phần lớn phương pháp so sánh chỉ 1 seed**; chỉ mốc và BRRC có 3 seed.
5. **Máy yếu** buộc chia nhỏ batch → khác bài báo một chút (BatchNorm).
6. **FoSp tự ngẫu nhiên** khi dự đoán.
7. **SegFormer/Mask2Former không theo repo gốc**, DSA tự viết lại.
8. **Không đo tốc độ trên thiết bị drone thật.**
9. BRRC **không phải thuật toán mới**; lý do nó giúp (tăng precision) khác với dự định (tăng recall).

---

## 20. Việc có thể làm tiếp

- Thử các cách nhanh còn lại: trộn trọng số 3 seed, hậu xử lý, lật ảnh khi dự đoán.
- Vòng cải tiến: sửa loss viền, tăng λ, EMA/SWA.
- Hybrid KD (CBD-KD) theo các điều chỉnh của bản thẩm định.
- Chạy thêm seed cho FoSp/SegFormer/Mask2Former để so sánh công bằng hơn.
- **Tự vẽ thêm một bộ đề thi nhỏ mới** (mask vẽ tay, ảnh chưa dùng) để có đánh giá độc lập thật sự.
- Cập nhật README trên GitHub với kết quả mới.
- Đo dao động của FoSp trên validation (khoảng 10 phút).

---

## 21. Dòng thời gian

| Ngày (2026) | Việc chính |
|---|---|
| 11/10 | Tải code + dữ liệu, kiểm tra 4 392 file, viết luật chơi (PROTOCOL_LOCK v1), bắt đầu train E0 |
| 12/10 | Pháp y: tìm ra tốc độ học 1e-4, ImageNet, loss viền = 0. Chấm test Giai đoạn 1 (sự cố khóa VOID → khóa v2) |
| 17/10 | E0-IN xong: 0.608 → làm lại thành công. Đọc phụ lục bài báo. Người dùng chọn 5 phương pháp, đặt giới hạn 5 GB, giao toàn quyền |
| 18/10 | Đăng ký trước BRRC; SegFormer xong (0.485) |
| 20/10 | DSA xong (0.594) |
| 19–23/10 | Các lần BRRC E1a/E1b/E2a/E2b; tăng tốc validation (22/10) |
| 24/10 | Mask2Former xong (0.571); đẩy lên GitHub; làm CV |
| 25/10 | FoSp xong (0.613); bắt đầu E3 |
| 26–30/10 | E3, các seed của mốc và BRRC; chấm test cuối `FINAL_BRRC` (30/10) |
| 30/10 | Viết báo cáo cuối; demo; thử FoSp trên SmokeSeg rồi hủy; bỏ DSA khỏi so sánh chính; tạo bản sao mang sang máy khác |
| 31/10 | Thẩm định Hybrid KD; vòng chọn lại ngưỡng → BRRC 0.624 vs mốc 0.597 (p = 0.005) |
| 01/11 | Tài liệu tổng hợp này |
