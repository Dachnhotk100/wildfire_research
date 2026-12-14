# Phần B — thích nghi sang Việt Nam (nghiên cứu riêng, báo cáo riêng)

Phần B **tách hoàn toàn** khỏi bài chính (phần A, `docs/kd_ab/05_PREREG_KD.md`): mã ở `research_extension/vn/`,
kết quả ở `reports/vn_b/`, báo cáo riêng. Kết luận phần A không phụ thuộc phần B. Nếu không kịp, phần B không được báo cáo.

## 14/12/2026 23:55 — ghi nhận trước khi train
- **Kiểm tra rò rỉ của WSDataset** (`reports/analysis/wsdataset_leak_check.json`): cách chia "theo video" của bộ dữ liệu là theo
  *đoạn cắt*, không theo *bản ghi gốc*. Khung test của smoke_65/66/67 có khung train giống hệt (dHash khoảng cách 0) cùng bản ghi
  camera_16preset_2_08-15-2022-11h19m40s; smoke_30/45/60 có khung train cách 1–4 cùng bản ghi camera_4_12_07_2022_15_03_00;
  các đoạn smoke_01/02/08 (tên `frame_N`) có số khung liên tiếp với các đoạn train smoke_03…09, tức nhiều khả năng cắt từ cùng một video.
  Không ảnh hưởng phần A (phần A không train trên WSDataset). Với phần B, mọi khung train thuộc cùng bản ghi gốc hoặc gần trùng
  (dHash) với bất kỳ khung nào của các đoạn test VN phải bị loại.
- **Đêm 14/12 chỉ chạy sinh nhãn SAM** (ViT-H, prompt hộp, giống `sam_vn_quality.py`) cho toàn bộ khung train WSDataset. Bước này không
  có lựa chọn thiết kế nào; nhãn SAM không bao giờ được cho người vẽ xem và không dùng làm hay điền sẵn mask test.
- Chưa train mô hình nào. Thiết kế train (nhóm bản ghi, tập loại trừ, valid tách theo bản ghi, lấy mẫu khung, B1/B2, lịch học, chọn
  checkpoint) sẽ được ghi ở mục sau **trước khi** train, sau khi thống nhất với giảng viên hướng dẫn.

## 15/12/2026 02:00 — thiết kế phần B (cố định trước khi train)
Tác giả giao cho Claude chốt thiết kế và chạy phần B trong đêm (tin nhắn 01:28). Ghi trung thực: lúc viết mục này đã có kết quả
chấm phần A trên VN-40 (00:41), trong đó nhãn SAM từ hộp WSDataset đạt IoU 0,225 so với mask vẽ tay (recall 0,27). Thiết kế dưới đây
**giữ nguyên** kế hoạch đã viết trong tài liệu quy trình lúc 00:15 (trước khi có các số đó); không có lựa chọn nào được đổi theo số VN.

- **Tập dữ liệu** (`research_extension/vn/build_vnb.py`, docstring là đặc tả): khóa bản ghi gốc theo mã camera + ngày giờ, luồng
  vlc-record, toàn bộ tệp `frame_N` là một bản ghi; loại mọi bản ghi xuất hiện trong tập test WSDataset, trong VN-40 hoặc trong 60 ảnh
  mới; loại mọi khung có dHash ≤ 10 so với bất kỳ khung test WSDataset, VN-40 hay 60 ảnh mới; lấy 1/5 khung theo thứ tự tên, tối đa
  300 khung mỗi bản ghi; khung không khói = 20 % tập; valid = 15 % số bản ghi có khói (seed 2026). Nhãn = mask SAM ViT-H từ hộp.
  Dừng phần B nếu còn < 300 khung có khói để train.
- **60 ảnh test mới** được chọn trong cùng script, đúng quy tắc sửa đổi 14/12 21:50, trước khi train; danh sách ghi ở
  `reports/vn_b/vn_new60_manifest.csv`. Ảnh được vẽ tay sau; chưa mô hình nào chạy trên chúng.
- **Nhánh:** B2 = khởi tạo từ checkpoint E0-IN-m3 `_miou.pt` cùng seed; B1 = khởi tạo ImageNet. Cả hai dùng đúng công thức E0-IN-m3:
  lr 1e-4, weight decay 1e-2, pos-weight 2,5, 50 epoch, batch 16, micro-batch 4, ngưỡng 0,5. Seed 42, 7, 2026; thứ tự chạy B2-42,
  B1-42, B2-7, B1-7, B2-2026, B1-2026. Checkpoint chấm = `_miou.pt` (IoU valid cao nhất, nhãn SAM), như phần A.
- **Chấm:** một lần, cần `reports/vn_b/APPROVE_B_TEST`; VN-40 là chính, VN-100 bổ sung khi 60 ảnh mới đã khóa. Chỉ số và bootstrap
  theo chuỗi/bản ghi như B11. Phép so: B2 − BASE (chính), B1 − BASE, B2 − B1. Báo cáo mọi seed đã xong; không chọn seed theo kết quả.

## 15/12/2026 03:20 — sửa thiết kế trước khi train: leave-one-recording-out (thay mục 02:00)
**Phát hiện khi chạy kiểm tra số bản ghi** (`research_extension/vn/diag_recordings.py`, trước khi tạo bất kỳ tập train nào):
tập train WSDataset chỉ có **4 bản ghi gốc có khói** — camera_16preset_2_08-15-2022-11h19m40s (4 800 khung, 3 đoạn), chuỗi `frame_N`
(2 484 khung, 20 đoạn), camera_4_12_07_2022_15_03_00 (2 237 khung, 34 đoạn), vlc-record-2024-01-21-15h05m23s (918 khung, 1 đoạn).
Ba bản ghi đầu chứa toàn bộ khung có khói của tập test, tức cả VN-40. Thiết kế 02:00 (một tập train sạch cho mọi ảnh test) vì vậy
**không thực hiện được**: sau khi loại, chỉ còn 1 bản ghi.

**Thiết kế thay thế (cố định trước khi train): leave-one-recording-out**, `research_extension/vn/build_vnb_loro.py` (docstring là đặc tả).
Ba fold, mỗi fold ứng với một bản ghi của VN-40 (cam16: smoke_65/66/67; cam4: smoke_30/45/60; frameseq: smoke_01/02/08/14_1). Mô hình
của fold R train trên các bản ghi khác R (loại thêm mọi khung dHash ≤ 10 với khung test/VN-40 của R) và **chỉ được chấm trên các khung
VN-40 của R**. Gộp dự đoán 3 fold thành một bộ 35 khung có khói để so với phần A trên đúng các khung đó. Lấy mẫu, khung không khói,
nhãn SAM, công thức train, B1/B2, seed như mục 02:00; valid = 15 % số đoạn có khói (chỉ để chọn checkpoint).
Câu hỏi đổi thành: *mô hình học thêm dữ liệu Việt Nam từ các camera khác có tốt hơn trên một camera Việt Nam chưa thấy không?*

**VN-100:** quy tắc chọn 60 ảnh (14/12 21:50) chỉ còn đúng 1 bản ghi đủ điều kiện, nên **không lập được VN-100 theo quy tắc đó**;
không chọn ảnh mới đêm nay. VN-40 là bộ test duy nhất của phần B. Việc có mở rộng theo cách khác hay không để tác giả và giảng viên quyết định.

**Hạn chế ghi trước:** chỉ 3 camera được kiểm tra; khung `frame_N` có thể gồm nhiều camera nhưng bị gộp làm một (cách bảo thủ);
khoảng tin cậy sẽ rộng.
