# HANDOFF — mở lại dự án và làm tiếp

Cập nhật: 05/11/2026. File này dành cho **chính bạn hoặc Claude** khi mở lại dự án sau một thời gian.

## 1. Mở lại với Claude Code

1. Clone repo, đặt dữ liệu và (nếu cần) code bên thứ ba theo mục 4.
2. Mở thư mục dự án trong VS Code, mở Claude Code và gửi:
   > Đọc `HANDOFF.md`, `TONG_HOP_DU_AN.md`, `reports/final_report.md`, `reports/PROTOCOL_LOCK.md` và lướt `docs/chat/CHAT_TRANSCRIPT.md` để nắm bối cảnh, rồi tiếp tục từ mục 3 của HANDOFF.
3. `docs/chat/CHAT_TRANSCRIPT.md` là toàn bộ cuộc trao đổi trước đây: mọi yêu cầu của người dùng và mọi câu trả lời, theo thời gian. Kết quả công cụ, suy luận ẩn và thông tin cá nhân đã được bỏ.

## 2. Trạng thái hiện tại

- **Không có job nào đang chạy.** Hàng đợi (`configs/queue.json`, 22 job) đã xong toàn bộ. Không có cờ tạm dừng.
- **Giai đoạn 1 (tái thực nghiệm WACV 2025):** xong. E0-IN đạt 0.608 (bài báo 0.594). Các phát hiện pháp y nằm ở `reports/reproduction_gaps.md`.
- **So sánh 5 phương pháp:** xong. FoSp 0.613, PIDNet-S 0.608 / 0.584 (5 GB), Mask2Former 0.571, SegFormer-B2 0.485. DSA (0.594) bị loại khỏi so sánh chính theo quyết định ngày 30/10.
- **BRRC** (Tversky λ=5, 3 seed): 0.612 ± 0.015 so với mốc 0.588 ± 0.004 (p = 0.10). Khóa test `FINAL_BRRC`.
- **Vòng 2 – chọn lại ngưỡng trên validation:** BRRC 0.624 ± 0.006 so với mốc 0.597 ± 0.003 (p = 0.005). Khóa `R2_THRESHOLD`. **Lưu ý: tập test này đã dùng lại.**
- **Báo cáo đã có:**
  - `reports/final_report.md` (kỹ thuật);
  - `reports/BaoCao_WildfireResearch.docx` (Word 21 trang);
  - `reports/BaoCao_PhanDoanKhoiChayRung_TheoMau.pdf` (báo cáo nộp theo mẫu, 42 trang);
  - `TONG_HOP_DU_AN.md` (bản dễ đọc).
- **Đã hủy:** tái thực nghiệm FoSp trên SmokeSeg. Đã chạy tới iter 3000/120000; tập test SmokeSeg chưa từng được chấm.

## 3. Việc có thể làm tiếp (chưa làm)

| Việc | Chi phí (RTX 3050) | Ghi chú |
|---|---|---|
| Trộn trọng số 3 seed (model soup), hậu xử lý, lật ảnh khi suy luận | ~30 phút mỗi cách | Không cần train, chọn trên validation |
| Thêm seed cho FoSp, SegFormer, Mask2Former | ~66 giờ | Để có độ lệch chuẩn cho mọi phương pháp |
| Vòng cải tiến: sửa loss biên, λ = 10, EMA/SWA, Lovász | ~9,3 giờ mỗi lần chạy | Xem `reports/final_report.md` §10 |
| Hybrid KD (SAM + FoSp → PIDNet-S, "CBD-KD") | ~4,7 ngày | Đọc `reports/HYBRID_KD_FRAMEWORK.md` và `thamdinh_novelty_hybrid_sam_fosp_pidnet.md` trước. Còn **4 vấn đề phải sửa** trước khi train. |
| Tạo tập test vẽ tay mới, độc lập | công gán nhãn | Để có đánh giá không dùng lại tập test |
| Đo dao động FoSp trên validation | ~10 phút | FoSp suy luận có yếu tố ngẫu nhiên (`np.random.randn`) |

## 4. Những thứ KHÔNG có trên GitHub và nơi lấy

| Thứ | Ở đâu |
|---|---|
| Dữ liệu (~1,4 GB) | Boreal Forest Fire Subset C (Fairdata) và AIFM (link Google Drive trong README của repo WACV). Kiểm tra bằng `tools/scripts/verify_manifest.py`. Bản đầy đủ có trong gói nộp `D:\2386400013.zip` trên máy gốc. |
| Code bên thứ ba | `third_party/`: clone WACV @2382c295 và FoSp @02b9fd1 (lệnh trong README) |
| Trọng số SegFormer, Mask2Former, FoSp (> 100 MB) | Chỉ có trên máy gốc (`experiments/*`) và trong bản sao `D:\wildfire_research_portable.zip` (FoSp ở dạng chỉ trọng số) |
| Môi trường Python | Cài lại bằng `tools/scripts/setup_new_machine.ps1` hoặc từ `configs/requirements_lock_*.txt` |
| File chat gốc (JSONL, có siêu dữ liệu tài khoản) | Chỉ ở máy gốc: `C:\Users\<user>\.claude\projects\d--wildfire-research\` |

## 5. Quy tắc phải giữ khi làm tiếp

1. Không sửa dữ liệu, nhãn, cách chia (Protocol P: 3252 / 701 / 80).
2. Chọn mọi thứ chỉ trên validation. Test chỉ chấm qua `research_extension/eval/final_test_eval.py` có file khóa, mỗi khóa một lần.
3. Viết đăng ký trước cho mỗi vòng mới, theo mẫu `reports/*PREREG*.md`.
4. Giữ micro-batch 3 và các siêu tham số khi so sánh với các lần chạy cũ.
5. Ghi mọi lần chạy vào `reports/EXPERIMENT_LEDGER.csv`, giữ cả kết quả xấu.
6. Tập test 80 ảnh đã dùng 2 vòng. Mọi số test mới phải ghi rõ là "test dùng lại".

## 6. Lệnh thường dùng

```bat
train.cmd                     :: chạy / tiếp tục hàng đợi (configs\queue.json)
stop.cmd                      :: dừng an toàn (đợi checkpoint); stop.cmd now = dừng ngay
watch.cmd                     :: xem tiến độ trực tiếp
demo\demo.cmd <ảnh|thư mục>   :: dự đoán của 5 mô hình
powershell -File tools\scripts\sync_github.ps1    :: chép phần công khai sang bản clone GitHub
powershell -File tools\scripts\make_portable.ps1  :: tạo bản sao mang sang máy khác
python tools\scripts\export_chat.py <session.jsonl> docs\chat\CHAT_TRANSCRIPT.md   :: xuất lại chat
```
