# Báo cáo tiến độ: Chưng cất từ hai nguồn nhãn (SAM và FoSp) cho phân đoạn khói thời gian thực

*Phiên bản 30/11/2026. Trạng thái: đã hoàn tất thiết kế, mã nguồn giai đoạn teacher và các kiểm thử; thực nghiệm bắt đầu chạy. Chưa có kết quả của phương pháp mới.*

## Tóm tắt

Đề tài kế thừa quy trình của Pesonen và cộng sự (WACV 2025): hộp bao người vẽ được SAM chuyển thành mặt nạ, rồi dùng làm nhãn huấn luyện mạng thời gian thực PIDNet-S. Mặt nạ SAM có độ chính xác cao (0,912) nhưng độ phủ thấp (0,693), nên mô hình học từ nó cũng bỏ sót khói. Đề tài kết hợp hai hướng: (a) coi nhãn SAM là nhãn nhiễu và (b) thêm mô hình chuyên khói FoSp làm nguồn nhãn mềm thứ hai. Để tránh việc FoSp chỉ lặp lại SAM, FoSp được huấn luyện theo kiểu cross-fitting theo video; một cổng kiểm tra đăng ký trước (G0) quyết định có tiếp tục chưng cất hay không. Khi suy luận chỉ chạy PIDNet-S (7.716.291 tham số), nên tốc độ không đổi.

## 1. Giới thiệu
Xem bản nháp đầy đủ tại `03_INTRODUCTION.md`. Tóm lược: dữ liệu khói nhãn pixel khan hiếm; nhãn giả từ SAM giúp tránh vẽ pixel nhưng bỏ sót khoảng 30% diện tích khói; các nghiên cứu gần đây hoặc giảm ảnh hưởng nhãn nhiễu (CoSW, NeurIPS 2024; Boxes2Pixels, 2026), hoặc chưng cất từ mô hình thầy mạnh hơn. Chưa thấy nghiên cứu có kiểm soát về việc dùng một mô hình chuyên khói đã cross-fit để sửa có điều kiện nhãn SAM cho mô hình thời gian thực.

## 2. Dữ liệu
Chi tiết tại `01_DU_LIEU.md`.

| Tập | Số ảnh | AIFM (camera tháp) | Boreal (UAV) | Nhãn |
|---|---:|---:|---:|---|
| Huấn luyện | 3.252 | 2.068 | 1.184 | mặt nạ SAM |
| Kiểm định | 701 | 453 | 248 | mặt nạ SAM |
| Kiểm tra | 80 | 40 | 40 | mặt nạ vẽ tay |

Đặc điểm cần lưu ý: khói AIFM rất nhỏ (trung vị 0,12% diện tích ảnh), khói Boreal lớn (trung vị 16,6%). Phần Boreal được chia theo thời gian trong video nên 11/15 video của tập kiểm tra có khung hình trong tập huấn luyện; phần AIFM không có hiện tượng này. Toàn bộ dữ liệu dùng là 732 MB và được kiểm tra SHA-256 trên mỗi máy trước khi chạy.

## 3. Phương pháp

### 3.1 Quy trình tổng quát
1. **Nhãn SAM** (kế thừa).
2. **Teacher FoSp cross-fitted** (mới về quy trình): chia tập huấn luyện thành 3 fold theo video/chuỗi ảnh; mỗi fold được dự đoán bởi một FoSp huấn luyện trên hai fold còn lại.
3. **Cổng G0** (mới về quy trình): đo mức giống nhau giữa FoSp và SAM và lượng thông tin mềm; quyết định GO/STOP theo ngưỡng đăng ký trước.
4. **Tạo mục tiêu theo vùng** (đề xuất chính, đang chốt): FoSp chỉ được lấn át SAM ở vùng SAM = nền, FoSp = khói, nằm trong hộp bao và dự đoán ổn định.
5. **Huấn luyện PIDNet-S** với loss gốc của WACV cộng thêm thành phần chưng cất.
6. **Chọn mô hình theo tập kiểm định, chấm tập kiểm tra một lần** dưới khóa SHA-256 (kế thừa).

### 3.2 Chi tiết các bước mới

**Bước 2 — Cross-fitting.** Checkpoint FoSp sẵn có đã học trên chính 3.252 ảnh huấn luyện với nhãn SAM, nên dự đoán lại trên các ảnh đó có nguy cơ chỉ chép SAM. Chia theo video (không theo ảnh) vì các khung trong cùng video gần như giống nhau. Kết quả chia (tất định): fold 1 có 1.098 ảnh, fold 2 có 1.091, fold 3 có 1.063; mỗi fold cân bằng hai nguồn. Cấu hình FoSp giữ nguyên như lần chạy trước, chỉ thay danh sách ảnh huấn luyện và thư mục lưu. Do FoSp có lấy mẫu ngẫu nhiên ngay khi suy luận, bộ sinh số ngẫu nhiên được cố định trước mỗi ảnh.

**Bước 3 — Cổng G0.** Hai đại lượng quyết định: IoU trung bình theo ảnh giữa [p > 0,5] và mặt nạ SAM (STOP nếu ≥ 0,95) và tỷ lệ diện tích có 0,2 < p < 0,8 (STOP nếu < 1%). Ngoài ra báo cáo diện tích FoSp đề xuất là khói trong hộp bao mà SAM bỏ sót. Cổng này chỉ đo sự khác biệt, không chứng minh FoSp đúng hơn SAM.

**Bước 4 — Mục tiêu theo vùng.** Bản nháp công thức và năm vấn đề cần giải quyết (giá trị vô hạn của logit, xung đột giữa hai loss, trọng số tin cậy, vùng ngoài hộp bao, hiệu chỉnh hệ số) được nêu trong `05_PREREG_KD.md`, phần B. Phần này sẽ được chốt và đăng ký trước khi huấn luyện mô hình học sinh đầu tiên.

## 4. Thiết kế thực nghiệm
- Ablation tuần tự: A0 (baseline chạy lại trên máy mới) → A1 (FoSp in-sample) → A2 (FoSp cross-fitted) → A3 (+ hộp bao) → A4 (+ luật theo vùng, đề xuất chính) → A5 (+ Tversky của vòng trước).
- Ba seed (42, 7, 2026) cho A0 và đề xuất chính; so sánh ghép cặp theo seed.
- Mọi lựa chọn dựa trên tập kiểm định. Tập kiểm tra 80 ảnh đã được dùng ở vòng trước nên kết quả được ghi là đánh giá dùng lại.

## 5. Tiến độ và kết quả

| Hạng mục | Trạng thái |
|---|---|
| Kiểm tra dữ liệu, đếm nhóm, chia fold | Xong |
| Mã nguồn: chia fold, sinh bản đồ teacher, cổng G0, thêm job vào hàng đợi | Xong; kiểm thử đơn vị đạt |
| Hạ tầng chạy trên máy thuê: kiểm tra dữ liệu, cài môi trường, theo dõi phần cứng, tự đẩy tiến độ lên GitHub | Xong |
| Huấn luyện FoSp cross-fitted (3 fold) | Bắt đầu chạy |
| Cổng G0 | Chờ kết quả |
| Mã thành phần chưng cất cho PIDNet-S | Chưa làm |
| Huấn luyện học sinh và đánh giá | Chưa làm |

Kết quả của các vòng trước (để đối chiếu, nguồn `TONG_HOP_DU_AN.md`): tái thực nghiệm PIDNet-S đạt 0,608 mIoU (bài báo 0,594); baseline PIDNet-S giới hạn 5 GB VRAM 0,588 ± 0,004 (3 seed); BRRC 0,612 ± 0,015; sau khi chọn lại ngưỡng trên tập kiểm định, BRRC 0,624 ± 0,006 so với baseline 0,597 ± 0,003 (tập kiểm tra dùng lại); FoSp 0,613.

## 6. Hạn chế đã biết
- Cross-fitting loại bỏ việc học thuộc từng ảnh nhưng không loại bỏ thiên lệch chung của nhãn SAM.
- Không có tập kiểm định vẽ tay độc lập, nên không đo trực tiếp được FoSp có đúng hơn SAM ở vùng bất đồng hay không.
- Tập kiểm tra đã dùng lại và có video trùng với tập huấn luyện (phần Boreal).
- Thí nghiệm chạy trên máy khác với vòng trước (RTX 5060 Ti, thư viện cu128 so với RTX 3050, cu118); baseline được chạy lại để so sánh cùng điều kiện.
- Thời gian huấn luyện trên máy mới chưa đo; ước lượng trên RTX 3050 là khoảng 24 giờ cho một lần FoSp và 9,3 giờ cho một lần PIDNet-S.

## 7. Kế hoạch đến hạn 20/12/2026

| Thời gian | Việc |
|---|---|
| 30/11 – 03/12 | Huấn luyện 3 fold FoSp, cổng G0; song song viết và kiểm thử thành phần chưng cất, chốt phần B |
| 04/12 – 12/12 | A0 chạy lại, A2, A3, A4 (1 seed); sau đó thêm seed cho A0 và A4 |
| 13/12 – 17/12 | Chấm tập kiểm tra có khóa, phân tích, viết |
| 18/12 – 20/12 | Hoàn thiện báo cáo |

Nếu cổng G0 cho kết quả STOP, các tuần sau chuyển sang hướng a thuần (khai thác độ tin cậy của chính mô hình học sinh hoặc biến thể prompt SAM) và G0 được báo cáo như một kết quả.

## Tài liệu tham khảo
Danh sách đầy đủ kèm đường dẫn và mức độ kiểm chứng: `02_PAPERS.md`.
