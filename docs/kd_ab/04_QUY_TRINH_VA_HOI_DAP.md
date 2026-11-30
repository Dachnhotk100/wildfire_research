# 04 — Quy trình từ tổng quát đến chi tiết, và câu hỏi thầy có thể hỏi

Đọc theo thứ tự: mức 0 (một câu) → mức 1 (sơ đồ 6 bước) → mức 2 (từng bước: vào, ra, file, công thức, đã có hay mới) → hỏi đáp.

## Mức 0 — một câu

Dạy một mô hình nhỏ chạy thời gian thực (**PIDNet-S, 7,72 triệu tham số**) tô vùng khói, học từ hai "thầy": **SAM** cho đáp án cứng nhưng hay bỏ sót khói mỏng, **FoSp** cho đáp án mềm; chỉ cho FoSp sửa SAM ở chỗ đáng tin, và kiểm tra trước xem FoSp có thật sự khác SAM không.

## Mức 1 — sáu bước

```mermaid
flowchart TD
  A["① Dữ liệu + nhãn SAM<br/>bbox người vẽ → SAM → mask 0/1<br/>(kế thừa Pesonen 2025)"] --> B["② Teacher FoSp cross-fitted<br/>3 fold theo video/chuỗi<br/>(mới về quy trình)"]
  B --> C["③ Cổng G0<br/>FoSp có khác SAM? có thông tin mềm?<br/>(mới về quy trình)"]
  C -- STOP --> X["Dừng hướng b,<br/>báo cáo G0, về hướng a thuần"]
  C -- GO --> D["④ Tạo target cho student<br/>so SAM với FoSp theo vùng, trong bbox<br/>(ĐỀ XUẤT CHÍNH, chưa chốt)"]
  D --> E["⑤ Train PIDNet-S<br/>L = L_WACV + λ·L_KD<br/>(loss gốc kế thừa; L_KD mới)"]
  E --> F["⑥ Chọn theo valid, chấm test 1 lần có khóa<br/>(kế thừa quy trình dự án)"]
```

| Bước | Trạng thái 30/11 | Kế thừa hay mới |
|---|---|---|
| ① | Có sẵn (dữ liệu 732 MB, mask SAM của tác giả) | Kế thừa |
| ② | Code xong, chạy đêm nay | Kỹ thuật cross-fitting đã có trong ML; **áp vào teacher khói là việc của đề tài** |
| ③ | Code xong + test đơn vị | Bước kiểm tra do dự án đặt ra |
| ④ | Mới là bản nháp (xem `05_PREREG_KD.md` phần B) | **Chỗ đề xuất chính** |
| ⑤ | Chưa code phần L_KD | Loss gốc kế thừa; thêm L_KD |
| ⑥ | Hạ tầng có sẵn (khóa test SHA-256) | Kế thừa |

## Mức 2 — từng bước

### ① Dữ liệu và nhãn SAM (kế thừa)
- **Vào:** 4.033 ảnh, bbox người vẽ. **Ra:** mask SAM cho train/valid; mask vẽ tay cho 80 ảnh test.
- **File:** `data/protocol_P/`, `data/manifests/protocol_P_manifest.csv`.
- **Điều phải nhớ:** SAM chính xác nhưng bỏ sót (P 0,912, R 0,693). Khói AIFM rất nhỏ (trung vị 0,12% ảnh). Chi tiết: `01_DU_LIEU.md`.

### ② Teacher FoSp cross-fitted (OOF)
- **Vấn đề nó giải quyết:** checkpoint FoSp cũ đã học trên chính 3.252 ảnh train với nhãn SAM. Cho nó dự đoán lại chính các ảnh đó thì nó dễ "chép bài" SAM (in-sample bias), nên bản đồ mềm không mang thêm thông tin.
- **Cách làm:** chia train thành 3 phần theo video/chuỗi. Train FoSp trên 2 phần, dự đoán phần còn lại. Lặp 3 lần → mọi ảnh train có một bản đồ từ một FoSp *chưa từng thấy* ảnh đó.
- **Tại sao chia theo video:** các khung cùng một video gần như giống nhau; nếu chia ngẫu nhiên theo ảnh, FoSp vẫn "thấy" ảnh gần giống → chép bài lại.
- **File:** `research_extension/kd/make_oof_folds.py`, `configs/fosp_P_oof_f{1,2,3}.py` (sinh tự động), `research_extension/kd/fosp_prob_maps.py`.
- **Chi phí:** 3 lần train FoSp. Trên RTX 3050 mỗi lần khoảng 24 giờ (đo thật); trên 5060 Ti chưa đo, heartbeat sẽ cho biết.
- **Giới hạn:** OOF chỉ bỏ được việc chép *từng ảnh*, không bỏ được thiên lệch chung của nhãn SAM (các fold kia vẫn học từ SAM).

### ③ Cổng G0
- **Câu hỏi:** FoSp OOF có khác SAM đủ nhiều và có đủ vùng "lưỡng lự" để đáng chưng cất không?
- **Hai con số quyết định:** `iou_mean_img` (giống nhau bao nhiêu, ≥ 0,95 là gần như chép) và `soft_frac` (phần diện tích có 0,2 < p < 0,8, < 1% là gần như không có thông tin mềm).
- **Con số để hiểu (không quyết định):** `cand_fn_in_box` = FoSp đề xuất bao nhiêu khói *trong bbox* mà SAM bỏ sót, tính theo diện tích SAM. Đây chính là "phần tiềm năng" của hướng a + b.
- **File:** `research_extension/kd/g0_gate.py`, kết quả `reports/kd/G0_*.json`.
- **Đã kiểm chứng code:** `test_kd_tools.py` dựng ảnh giả có đáp số tính tay (IoU 0,5; soft 5%; ...) và kiểm từng con số.

### ④ Tạo target cho student (đề xuất chính)
- **Ý tưởng:** chia pixel thành 5 vùng theo (SAM nói gì, FoSp nói gì, có trong bbox không, FoSp có ổn định không). Chỉ ở vùng "SAM = nền, FoSp = khói, ổn định, trong bbox" mới cho FoSp thắng SAM. Bảng vùng: `05_PREREG_KD.md` mục B4.
- **Vì sao không dùng thẳng FoSp:** FoSp cũng có lỗi (báo nhầm mây/sương). Bbox do người vẽ là bằng chứng độc lập: khói thật phải nằm trong bbox.
- **Khác Boxes2Pixels:** họ cho student *tự sửa* khi student tự tin; ở đây nguồn sửa là *một teacher chuyên khói đã cross-fit*, bị khóa trong bbox. Có khác về cơ chế, nhưng phải chứng minh bằng ablation (A2 → A3 → A4).

### ⑤ Train student
- **Loss gốc của WACV:** 0,4·BCE(đầu phụ) + 20·BCE(đầu chính) + loss biên (thực tế = 0 trong code gốc, lỗi D-2) + BAS.
- **Thêm:** λ_KD · L_KD với nhiệt độ τ = 2. Công thức nháp ở `05_PREREG_KD.md` B2.
- **Kiểm tra bắt buộc trước khi chạy dài:** với λ_KD = 0 thì loss và gradient phải giống hệt baseline.

### ⑥ Chọn mô hình và chấm điểm
- Chọn checkpoint theo valid mIoU. Test chấm **một lần**, mỗi lần chấm tạo một file khóa (SHA-256 của code, checkpoint, config, manifest).
- Báo cáo mIoU, precision, recall, F1, tách AIFM / Boreal, recall theo cỡ khói.

## Hạ tầng chạy trên máy net (vì sao không mất dữ liệu)

```mermaid
flowchart LR
  GD["Google Drive:<br/>protocol_P.zip, checkpoint lớn"] -->|đầu phiên: tải + kiểm SHA-256| PC["Máy net 5060 Ti<br/>(ổ bị xóa khi tắt)"]
  PC -->|mỗi giờ: checkpoint| GD
  PC -->|mỗi job xong + mỗi 30 phút: log, kết quả| GH["GitHub"]
  HB["heartbeat.ps1:<br/>nhiệt độ, tải GPU, VRAM, RAM, ổ đĩa"] --> GH
```
- Checkpoint FoSp ghi mỗi 1.000 lượt cập nhật, PIDNet ghi mỗi epoch; heartbeat đẩy checkpoint mới nhất lên Drive mỗi giờ. Máy tắt đột ngột thì mất tối đa khoảng một giờ.
- Phiên sau: `NIGHT_RUN_KD_DRIVE.cmd` tải lại dữ liệu, khôi phục checkpoint từ Drive, các job đã xong được bỏ qua, job dở chạy tiếp.

## Câu hỏi thầy có thể hỏi (và câu trả lời ngắn)

1. **Dữ liệu bao nhiêu ảnh, nhãn từ đâu?** 4.033 ảnh (AIFM 2.561, Boreal 1.472). Train/valid dùng mask SAM từ bbox người vẽ; 80 ảnh test có mask vẽ tay.
2. **Vì sao nhãn SAM có vấn đề?** Đo trên 40 ảnh vẽ tay: precision 0,912 nhưng recall 0,693 → SAM bỏ sót khoảng 30% khói. Student học theo nên cũng bỏ sót.
3. **Vì sao cần FoSp?** Là mô hình chuyên khói nhỏ, mờ; trên cùng protocol đạt 0,613 test, cao nhất trong 5 mô hình. Nhưng nặng → chỉ dùng làm thầy lúc train.
4. **OOF là gì, tại sao phải tốn 3 lần train?** FoSp cũ đã học chính ảnh train → dự đoán lại thì chép SAM. OOF bảo đảm mỗi bản đồ đến từ một FoSp chưa thấy ảnh đó.
5. **Tại sao chia theo video?** Khung cùng video gần giống nhau; chia theo ảnh thì vẫn rò rỉ.
6. **G0 = 0,95 lấy từ đâu?** Ngưỡng do nhóm đặt trước, không phải chuẩn. Viết ra trước để không chỉnh theo kết quả.
7. **Có gì mới?** Không phải nguyên lý KD mới. Mới ở cách kết hợp có điều kiện (OOF + bbox + luật theo vùng) cho khói, và kiểm chứng có kiểm soát (ablation, 3 seed, khóa test).
8. **Test có sạch không?** Không hoàn toàn: 80 ảnh đã được chấm ở vòng trước, và 11/15 video Boreal của test có khung trong train. Kết quả sẽ ghi là "đánh giá dùng lại".
9. **PIDNet-S bao nhiêu tham số?** 7.716.291 (≈ 7,72M), khớp paper. File checkpoint float32 ≈ 31 MB.
10. **Nếu G0 ra STOP thì sao?** Đó vẫn là kết quả: chứng minh FoSp không bổ sung thông tin so với SAM trên dữ liệu này. Chuyển sang hướng a thuần.
