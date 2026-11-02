# wildfire_research — bản sao để chạy trên máy khác

Bản sao gọn của `D:\wildfire_research` (tạo bằng `tools\scripts\make_portable.ps1`). Đủ để: train tiếp (seed mới, vòng cải tiến 2 / chưng cất FoSp → PIDNet-S), chấm test có khóa, chạy demo. Dữ liệu và cách chia **giữ nguyên** (Protocol P), kiểm tra được bằng SHA-256.

## Có gì trong bản sao

| Thư mục | Nội dung |
|---|---|
| `research_extension\`, `tools\scripts\`, `configs\`, `demo\` | toàn bộ code, config, hàng đợi (`configs\queue.json`), demo |
| `third_party\` | code gốc WACV 2025 (PIDNet) và FoSp — **không sửa** |
| `data\protocol_P\` | 3252 train / 701 val / 80 test (ảnh, nhãn SAM, mask vẽ tay, bbox) |
| `data\raw\bff\`, `data\raw\aifm\` | dữ liệu gốc dùng cho chấm test tách nguồn Boreal/AIFM |
| `data\manifests\` | manifest SHA-256 |
| `checkpoints\pidnet_imagenet_converted\` | trọng số khởi tạo ImageNet cho PIDNet-S |
| `experiments\` | log, `epochs.csv`, `run_meta*.json`, `summary.json` của **mọi** lần chạy đã xong; trọng số chỉ giữ 6 file: PIDNet-S tái thực nghiệm, baseline 5 GB, BRRC E2b, SegFormer-B2, Mask2Former, FoSp (`best_mf_beta_iter_75000_weights_only.pth` = bản bỏ trạng thái optimizer, dự đoán giống hệt) |
| `reports\` | toàn bộ báo cáo, khóa test, kết quả test, ledger |
| `tools\hf_cache\` | trọng số gốc SegFormer (`nvidia/mit-b2`), Mask2Former (Swin-T ADE20K) — chạy offline |
| `tools\torch_hub\` | trọng số ImageNet MiT-B3 cho FoSp |
| `tools\uv\`, `tools\mingit\` | trình cài Python/gói (uv) và git portable |

## Đã bỏ (và cách lấy lại nếu cần)

| Bỏ | Dung lượng gốc | Lấy lại |
|---|---|---|
| `envs\` (3 môi trường Python) | ~11 GB | `setup_new_machine.ps1` cài lại tự động (cần Internet) |
| `.git` (lịch sử) | ~2 GB | máy gốc giữ lịch sử; bản sao tạo repo mới |
| checkpoint trung gian, `*_state.pt`, `*_last.pt`, checkpoint các seed/ablation | ~9 GB | còn trên máy gốc; không cần để train tiếp |
| `checkpoints\official_wacv\`, `checkpoints\pidnet_imagenet_mmseg\` | ~0.6 GB | chỉ dùng cho Giai đoạn 1 (đã xong) |
| `data\views\fosp_P_trainval\` | ~1.3 GB | `setup_new_machine.ps1` dựng lại (hardlink, kiểm tra từng pixel) |
| `data\raw\smokeseg\`, `experiments\FoSp_SmokeSeg_seed2077\` | ~4 GB | đã hủy theo quyết định 2026-10-30 |
| PDF paper, CV cá nhân, `demo\output\` | — | không cần để chạy |

## Cài đặt trên máy mới (Windows + GPU NVIDIA)

1. Giải nén vào **`D:\wildfire_research`** nếu có ổ D (không cần sửa đường dẫn). Ở vị trí khác vẫn được — script tự sửa đường dẫn tuyệt đối trong config.
2. Mở PowerShell tại thư mục đó, chạy:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File setup_new_machine.ps1
   ```
   Script: sửa đường dẫn → cài Python + 3 môi trường (`wfseg_py38`, `cmp_py38`, `docs`) → chép trọng số MiT-B3 vào cache torch → kiểm tra SHA-256 dữ liệu → dựng lại thư mục VOC cho FoSp → tạo git mới → kiểm tra GPU → đo tốc độ (`probe_speed.py`).
3. Chạy: `train.cmd` (hàng đợi), `stop.cmd` (dừng an toàn), `watch.cmd` (xem tiến độ), `demo\demo.cmd` (demo).

## Lưu ý quan trọng

- **GPU RTX 50xx (Blackwell)**: bộ thư viện gốc (Python 3.8, torch 2.4.1+cu118) **không chạy** trên Blackwell. Script tự chọn bộ `cu128` (Python 3.10, torch 2.7.1+cu128). Phép tính giống nhau nhưng phiên bản thư viện khác → **ghi vào `reports\PROTOCOL_LOCK.md`** trước khi train; nên chạy lại 1 seed baseline trên máy mới để kiểm tra độ lệch. Bộ `cu128` chưa được thử trên máy gốc. GPU đến RTX 40xx dùng bộ `cu118` = y hệt máy gốc.
- **Giữ nguyên micro-batch 3 và các siêu tham số** dù GPU có nhiều VRAM hơn — đổi micro-batch làm khác thống kê BatchNorm và phá tính so sánh với các run đã có. Tham số `--max-vram-gb 5` có thể giữ nguyên.
- Nên tăng `--val-num-workers` (đọc ảnh validation; không đổi kết quả). Tăng `--num-workers` của train cũng giúp nhanh hơn nhưng đổi luồng ngẫu nhiên của augmentation (khác biệt cỡ nhiễu seed) → ghi lại nếu đổi.
- **Mang kết quả về máy gốc**: chép các thư mục mới trong `experiments\` và `reports\` (test_results, locks, ledger, status) về; không chép đè các run cũ.
- Hàng đợi coi mọi job cũ là đã xong (dựa vào `summary.json` / kết quả test có sẵn) → chỉ chạy job mới thêm vào `configs\queue.json`.
