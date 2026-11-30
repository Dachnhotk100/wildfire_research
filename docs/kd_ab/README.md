# docs/kd_ab — Hướng a + b: SAM + FoSp → PIDNet-S

Thư mục này gom mọi thứ của giai đoạn nghiên cứu mới (bắt đầu 30/11/2026). Đọc theo thứ tự:

| File | Dùng để |
|---|---|
| `01_DU_LIEU.md` | **Đọc đầu tiên.** Dữ liệu có gì, nhãn sinh ra thế nào, chỗ nào nguy hiểm |
| `02_PAPERS.md` | Paper của hướng a, b; link; mức độ đã kiểm chứng; ma trận "đã có ai làm chưa" |
| `03_INTRODUCTION.md` | Bản nháp phần Giới thiệu |
| `04_QUY_TRINH_VA_HOI_DAP.md` | Quy trình từ một câu → 6 bước → chi tiết từng bước; câu hỏi thầy có thể hỏi |
| `05_PREREG_KD.md` | Luật đã viết trước: chia fold, G0, luật GO/STOP, ablation |
| `06_NHAT_KY_CHAY.md` | Mỗi job ghi kết quả ở đâu, đọc log thế nào, nhật ký buổi chạy |
| `07_GEMINI_PROMPTS.md` | Điểm chưa chắc + prompt để research sâu |
| `BAO_CAO_KD_AB.md` | Báo cáo tiến độ gửi thầy |

## Bản đồ thư mục của cả repo (cho giai đoạn này)

| Muốn tìm | Ở đâu |
|---|---|
| Báo cáo | `docs/kd_ab/BAO_CAO_KD_AB.md`; báo cáo các vòng trước ở `reports/` |
| Dữ liệu (danh sách + SHA-256, chia fold) | `data/manifests/` (ảnh không lên GitHub; nằm trên SSD ở `data/protocol_P/`) |
| Paper | `docs/kd_ab/02_PAPERS.md`, `paper/README.md` |
| Introduction | `docs/kd_ab/03_INTRODUCTION.md` |
| Kết quả và log từng lần chạy | `experiments/<tên job>/`, `reports/kd/`, `reports/heartbeat/`, `reports/queue_status.json` |
| Code mới | `research_extension/kd/` |
| Chạy / dừng | `NIGHT_RUN_KD.cmd`, `STOP_KD.cmd` (ở gốc repo) |

## Chạy trên máy net 5060 Ti (ổ cứng bị xóa khi tắt máy)
Lưu trữ lâu dài nằm ở hai nơi: **GitHub** (code, log, kết quả nhỏ) và **Google Drive** (dữ liệu, checkpoint lớn). Máy net chỉ là chỗ tính.

Chuẩn bị một lần (từ máy có SSD):
1. Nén thư mục `protocol_P` (có `images`, `labels`, `sam_masks`, `manual_masks`) thành `protocol_P.zip` (~700 MB).
2. Trên drive.google.com tạo thư mục `wildfire_kd/data/` trong My Drive, upload `protocol_P.zip` vào đó.
3. (Tùy chọn) upload checkpoint FoSp cũ vào `wildfire_kd/data/FoSp_P_seed2077/`.

Mỗi lần bật máy net:
1. `git clone https://github.com/Dachnhotk100/wildfire_research` vào ổ còn trống nhiều nhất (cần khoảng 30 GB).
2. Chạy `NIGHT_RUN_KD_DRIVE.cmd`. Một trình duyệt sẽ mở để đăng nhập Google (cho rclone) và có thể thêm một lần đăng nhập GitHub.
3. Script tự tải dữ liệu, kiểm SHA-256, khôi phục checkpoint của phiên trước, cài môi trường, rồi chạy. Mỗi giờ checkpoint được sao lưu lên Drive; mỗi 30 phút log được push lên GitHub.
4. Muốn tắt máy: chạy `STOP_KD.cmd` (dừng ở checkpoint, sao lưu lên Drive, push GitHub). Nếu máy tắt đột ngột: mất tối đa khoảng một giờ.

Dung lượng Drive cần: dưới 10 GB (dữ liệu 0,7 GB; mỗi fold FoSp giữ 2 checkpoint × ~760 MB; bản đồ teacher và checkpoint PIDNet vài trăm MB). Không cần 200 GB.

Máy có ổ cứng giữ được (laptop 3050 với SSD): chạy `NIGHT_RUN_KD.cmd` (không có `_DRIVE`), dữ liệu đặt sẵn ở `data\protocol_P`.
