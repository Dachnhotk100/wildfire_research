# 01 — Hiểu dữ liệu (đọc trước tiên)

Mọi con số trong file này lấy từ chính repo: `data/manifests/protocol_P_manifest.csv` (đếm trực tiếp), `reports/data_integrity.md` (kiểm tra ngày 11/10/2026), `reports/gap_evidence_train_sam_vs_bbox.json`, và bài Scientific Data 2025 của nhóm Boreal (đã đọc toàn văn ngày 30/11/2026). Chỗ nào chưa chắc được ghi rõ.

## 1. Bài toán trong một câu

Cho một ảnh RGB chụp từ UAV hoặc từ camera tháp, tô từng pixel là **khói (1)** hay **nền (0)**. Đây là phân đoạn nhị phân. Không có lớp "bỏ qua".

## 2. Hai nguồn ảnh

| | AI For Mankind (AIFM) | Boreal Forest Fire, Subset C (BFF) |
|---|---|---|
| Góc chụp | Camera cố định trên tháp (mạng HPWREN, California) | UAV DJI Phantom 4 bay 10–200 m, cách đám cháy < 500 m, Phần Lan |
| Kích thước gốc | 640×480 | 2048×1080 hoặc 1920×1080 (giảm từ video 4K) |
| Đặc điểm khói | Rất nhỏ, ở xa: khói chiếm trung vị **0,12%** diện tích ảnh (trung bình 0,52%) | Lớn, ở gần: trung vị **16,6%** diện tích ảnh (trung bình 22,4%) |
| Nhãn bbox người vẽ | Pascal VOC `.xml` (tọa độ pixel 640×480) | YOLO `.txt` (tọa độ chuẩn hóa) |
| Giấy phép | AIFM: CC BY-NC-SA 4.0 (phi thương mại) theo bảng của MultiNatSmoke | CC BY 4.0 |
| Nguồn tải | Google Drive trong README của Pesonen (`gdown`), không có checksum chính thức | Fairdata, zip 479 MB, 4.392 file khớp SHA-256 của máy chủ |

Hệ quả quan trọng: **"khói nhỏ, khó" gần như đồng nghĩa với ảnh AIFM**, "khói lớn" gần như đồng nghĩa với ảnh Boreal. Mọi phân tích theo kích thước khói phải tách theo nguồn, nếu không sẽ lẫn hai hiệu ứng.

## 3. Cách chia (Protocol P — giống bài Pesonen WACV 2025)

| Tập | Số ảnh | AIFM | BFF | Nhóm ghi hình* | Nhãn dùng |
|---|---:|---:|---:|---:|---|
| train | 3.252 | 2.068 | 1.184 | 40 (20 + 20) | mask SAM (3.218 ảnh có mask; 34 ảnh không có → coi là ảnh không khói) |
| valid | 701 | 453 | 248 | 17 (5 + 12) | mask SAM (680 có mask; 21 không) |
| test | 80 | 40 | 40 | 20 (5 + 15) | **mask vẽ tay** (80) |
| **Tổng** | **4.033** | **2.561** | **1.472** | | |

\* *Nhóm ghi hình* = một chuỗi ảnh AIFM có cùng tiền tố số (có lẽ cùng một camera/sự kiện; suy từ tên file, chưa có metadata xác nhận), hoặc cùng một video UAV Boreal. Suy ra từ tên file (`10_117` → chuỗi 10; `ruokolahti_DJI_0089_frame90` → video DJI_0089 ở Ruokolahti).

Dung lượng: ảnh 714 MB, mask SAM 16 MB, bbox 2 MB → **toàn bộ Protocol P ≈ 732 MB**. Bộ Boreal đầy đủ (kể cả video 4K) là 116,5 GB, nhưng đề tài **không cần** phần video.

### Phát hiện khi đếm nhóm (quan trọng khi bảo vệ)

- Phần **AIFM** được chia theo chuỗi: không chuỗi nào của valid/test xuất hiện trong train (0/5 và 0/5).
- Phần **Boreal** thì khác: **11/15 video của test** và **7/12 video của valid** cũng có khung hình trong train. Subset C được chia theo thời gian trong cùng video (các khung cách nhau khoảng 120 giây, theo Scientific Data), **không chia theo video**. Ảnh test Boreal vì vậy có thể khá giống ảnh train cùng video. Đây là đặc điểm của protocol gốc; mình **không sửa** để còn so sánh được với bài báo, nhưng phải nói rõ là hạn chế: điểm test phần Boreal có thể lạc quan hơn so với một video hoàn toàn mới.
- Vì lý do đó, khi chia fold cho teacher FoSp (mục 6), mình chia **theo nhóm**: cả một video hoặc cả một camera nằm trọn trong một fold.

## 4. Nhãn được tạo ra như thế nào (gốc của "nhiễu nhãn" — hướng a)

```
Người vẽ bbox quanh đám khói  ──►  SAM (ViT-H) nhận ảnh + bbox  ──►  mask nhị phân 0/255 (PNG)
(train, valid, test)                (zero-shot, không train lại)       = "nhãn giả" dùng để train
Riêng 80 ảnh test: người vẽ tay từng pixel  ──►  "nhãn thật" chỉ dùng để chấm điểm cuối
```

Chất lượng mask SAM so với mask vẽ tay (Scientific Data 2025, đo trên **40 ảnh Boreal** vẽ tay): mIoU **0,636**, precision **0,912**, recall **0,693**, F1 0,754. Đọc: khi SAM nói "khói" thì gần như đúng (precision cao), nhưng SAM **bỏ sót khoảng 30% pixel khói** (recall thấp). Tác giả gọi là mask "bảo thủ".

> Chưa chắc: `reports/research_gap.md` ghi cặp số P 0,912 / R 0,693 là "WACV Bảng 2, 80 ảnh test", còn Scientific Data ghi đo trên 40 ảnh Boreal. Cần mở Bảng 2 của WACV để xác nhận (đã đưa vào `07_GEMINI_PROMPTS.md`).

Trên train (không cần nhãn thật), mask SAM chỉ phủ **trung vị 47–48% diện tích bbox** và chỉ 1–5% nằm ngoài bbox (`gap_evidence_train_sam_vs_bbox.json`). Bbox rộng hơn khói thật nên con số này không đo trực tiếp recall, nhưng nhất quán với nhận xét "SAM bảo thủ".

**Đây là lý do của cả hai hướng:** student học từ nhãn thiếu → student cũng thiếu (recall của PIDNet-S trong bài WACV là 0,645, là điểm yếu nhất).

## 5. Tiền xử lý khi train (theo code gốc WACV, không sửa)

- Ảnh và mask đều bị **resize về 1080×1920** (méo tỉ lệ với ảnh 640×480 và 2048×1080 — đúng như code gốc).
- Ảnh chia 255 rồi chuẩn hóa ImageNet; mask resize rồi làm tròn về 0/1.
- Teacher FoSp dùng pipeline riêng của nó (resize giữ tỉ lệ cạnh dài 512), sau đó bản đồ xác suất được đưa về 1080×1920 để khớp với student.

## 6. Dữ liệu mới sinh ra trong đề tài a + b

| Thứ | Ở đâu | Có lên GitHub không |
|---|---|---|
| Chia 3 fold theo nhóm | `data/manifests/oof_folds_P_K3.csv` | Có (nhỏ, tái tạo được: script phải ra đúng file này) |
| Danh sách ảnh cho từng fold | `data/views/fosp_P_trainval/ImageSets/Segmentation/train_oof_f{k}.txt`, `holdout_f{k}.txt` | Không (sinh lại được) |
| Bản đồ xác suất FoSp (teacher) | `data/teacher_maps/fosp_oof_K3/*.png` (8 bit, giá trị = 255·p) + `maps_manifest.csv` có SHA-256 | Không (lớn); nằm trên SSD |
| Kiểm tra dữ liệu trên từng máy | `reports/kd/data_check_<máy>.json` | Có |

Chia fold (đã chạy, tất định, không dùng số ngẫu nhiên):

| Fold | AIFM | BFF | Số nhóm |
|---|---:|---:|---:|
| 1 | 698 | 400 | 13 |
| 2 | 704 | 387 | 15 |
| 3 | 666 | 397 | 12 |

## 7. Những thứ không bao giờ làm với dữ liệu

- Không dùng ảnh test để train, tạo nhãn, chọn checkpoint, chọn ngưỡng hay chọn biến thể. Mọi script mới gọi `assert_not_test()`.
- Không thêm, bỏ, sửa nhãn, hay chia lại train/val/test của Protocol P.
- Bản đồ teacher ghi vào thư mục riêng, không ghi đè mask SAM.
- Mỗi máy mới phải chạy lại kiểm tra SHA-256 toàn bộ 12.115 file của manifest trước khi train (`night_run_kd.ps1` bước 3 làm việc này).
