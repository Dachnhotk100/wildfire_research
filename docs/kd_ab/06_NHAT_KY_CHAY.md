# 06 — Nhật ký chạy và cách đọc log

Mỗi job trong hàng đợi để lại dấu vết ở các chỗ dưới đây. Hàng đợi tự commit và push sau mỗi sự kiện; heartbeat push mỗi 30 phút. Vì vậy chỉ cần mở GitHub là thấy tiến độ, kể cả khi máy net đã tắt.

## Bảng tiến độ (cập nhật tay sau mỗi buổi chạy)

| Job | Việc | Kết quả nằm ở | Trạng thái |
|---|---|---|---|
| kd_maps_insample | Bản đồ FoSp cũ trên 3.252 ảnh train (nếu có checkpoint cũ) | `reports/kd/maps_insample.json` | chưa chạy |
| kd_g0_insample | G0 tham khảo | `reports/kd/G0_insample.json` | chưa chạy |
| train_FoSp_oof_f1 / f2 / f3 | Train FoSp trên 2 fold | `experiments/FoSp_P_oof_f{k}_seed2077/` | chưa chạy |
| kd_maps_oof_f1 / f2 / f3 | Bản đồ cho fold còn lại | `reports/kd/maps_oof_f{k}.json` | chưa chạy |
| kd_g0_oof_f1 / f2 / f3 | G0 từng fold (tham khảo) | `reports/kd/G0_oof_f{k}.json` | chưa chạy |
| kd_g0_oof | **G0 quyết định GO/STOP** | `reports/kd/G0_oof.json` | chưa chạy |
| train_A0rerun | Baseline PIDNet-S chạy lại trên máy mới | `experiments/A0rerun_E0IN_m3_P_pidnet_s_seed42/` | chưa chạy |

## Đọc từng loại file

| File | Nội dung | Đọc thế nào |
|---|---|---|
| `reports/queue_status.json` | Trạng thái mọi job, sự kiện có giờ | `current_exp` = job đang chạy; `events` cuối = việc mới nhất; `FAILED` kèm đuôi log lỗi |
| `experiments/<exp>/*.log.json` (FoSp) | Mỗi dòng một bản ghi mmseg | dòng `"mode": "val"` có `mf_beta` (F-β trên valid) sau mỗi 1.000 lượt cập nhật; `iter` cho biết tiến độ trên 120.000 lượt lặp (= 40.000 cập nhật × 3) |
| `experiments/<exp>/epochs.csv` (PIDNet) | Mỗi dòng một epoch | `val_iou` (mIoU valid), `epoch_sec` (thời gian) |
| `experiments/<exp>/attempts.log` | Mỗi lần chạy / chạy lại | nhiều dòng "attempt" = đã sập và tự chạy tiếp |
| `experiments/<exp>/summary.json` | Có file này = job xong | checkpoint tốt nhất theo valid |
| `reports/kd/G0_*.json` | Kết quả cổng G0 | xem `ALL.iou_mean_img`, `ALL.soft_frac`, `ALL.cand_fn_in_box`, `decision` |
| `reports/kd/logs/*.log` | Log của các bước script, smoke test, night_run | lỗi cài đặt nằm ở đây |
| `reports/heartbeat/hb_<máy>_<giờ>.csv` | Mỗi phút một dòng: nhiệt độ, tải GPU, VRAM, công suất, CPU, RAM, ổ trống | cột `warning`: `GPU_HOT` (≥ 85°C), `GPU_IDLE_WHILE_TRAINING`, `LOG_STALE_60MIN`, `DISK_LOW` |
| `reports/kd/data_check_<máy>.json` | Kiểm tra SHA-256 dữ liệu trên máy đó | `problems` phải bằng 0 |

## Nhật ký buổi chạy

| Ngày | Máy | Ai chạy | Việc | Ghi chú |
|---|---|---|---|---|
| 30/11/2026 | capj (RTX 5060 Ti 8 GB, máy net) | — | Chuẩn bị script, chưa chạy | |
