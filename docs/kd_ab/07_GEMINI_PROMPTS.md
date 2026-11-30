# 07 — Những điểm chưa chắc và prompt cho Gemini Deep Research

Mỗi prompt độc lập, dán riêng từng cái vào Gemini Deep Research. Khi có kết quả, dán lại cho Claude để kiểm chứng link và cập nhật `02_PAPERS.md`. Không đưa số liệu nào từ Gemini vào báo cáo trước khi kiểm.

| # | Điểm chưa chắc | Ảnh hưởng nếu sai |
|---|---|---|
| G1 | Số IoU / FPR và backbone của SmokeCPC (WACV 2026); hai nguồn mâu thuẫn (FPR 0,28% và 30,31%) | Sai khi so sánh hướng giảm báo động giả |
| G2 | MultiNatSmoke dùng FoSp thế nào khi làm nhãn (tự huấn luyện, người duyệt) | Có thể trùng ý tưởng hướng b |
| G3 | Nơi đăng / năm của Boxes2Pixels, WISE, DeTD, Dual-Teacher MICCAI, ASDT, FOTF | Trích dẫn sai nơi đăng |
| G4 | Có bài accepted nào làm đúng tổ hợp SAM + teacher chuyên biệt + cross-fitting → student nhẹ chưa | Mất tính mới |
| G5 | Cặp P 0,912 / R 0,693 của SAM trong WACV 2025 đo trên 80 ảnh hay 40 ảnh | Sai số liệu trong phần Dữ liệu |
| G6 | FoSp (mmcv 1.6.2, MMSeg 0.x) chạy được trên PyTorch 2.7 cu128, Python 3.10, RTX 50 không | Đêm chạy thất bại |
| G7 | Cách thiết kế loss KD khi nhãn cứng và nhãn mềm mâu thuẫn; quy ước τ² cho sigmoid | Thiết kế phần B sai |
| G8 | Cách so sánh thống kê khi chỉ có 3 seed ghép cặp | Kết luận thống kê sai |

---

## Prompt G1 + G5 (số liệu cần lấy từ bảng)

```
Tôi cần SỐ LIỆU CHÍNH XÁC lấy từ bảng trong toàn văn (PDF) của hai bài sau. Mở PDF chính thức, không dùng tóm tắt bên thứ ba.

1) "False Alarm Rectification for Early Smoke Segmentation", Zhao, Li, Ji, Barnes, WACV 2026
   PDF: https://openaccess.thecvf.com/content/WACV2026/papers/Zhao_False_Alarm_Rectification_for_Early_Smoke_Segmentation_WACV_2026_paper.pdf
   - Backbone của phương pháp đề xuất (MiT-B?, DINOv3?), số tham số, tốc độ nếu có.
   - Bảng kết quả chính: IoU / F-beta / mIoU và FPR (false positive rate) của phương pháp đề xuất và của FoSp trên SmokeSeg. Ghi rõ số bảng, tên cột, định nghĩa FPR (theo ảnh hay theo pixel).
   - Con số "30.31%" và "0.28%" xuất hiện ở đâu, thuộc dòng nào (baseline hay đề xuất)?
   - Code có công khai không, link.

2) "Detecting Wildfires on UAVs with Real-Time Segmentation Trained by Larger Teacher Models", Pesonen et al., WACV 2025
   PDF: https://openaccess.thecvf.com/content/WACV2025/papers/Pesonen_Detecting_Wildfires_on_UAVs_with_Real-Time_Segmentation_Trained_by_Larger_WACV_2025_paper.pdf
   - Bảng 2: dòng "SAM*" và dòng SAM→PIDNet-S: precision, recall, mIoU, F1. Đo trên bao nhiêu ảnh (80 ảnh test gồm 40 AIFM + 40 Boreal, hay chỉ 40 Boreal)?
   - Bảng tham số PIDNet-S/M/L (số tham số, GFLOPs, FPS trên Jetson).

Định dạng: mỗi số kèm số trang, số bảng và đoạn trích ngắn. Ghi [ĐÃ XÁC MINH] / [KHÔNG TÌM THẤY]. Không suy đoán. Trả lời tiếng Việt.
```

## Prompt G2 + G3 + G4 (trùng lặp ý tưởng và nơi đăng)

```
Tôi làm đề tài: huấn luyện mạng phân đoạn khói thời gian thực PIDNet-S từ hai "thầy": (1) mặt nạ SAM sinh từ bounding box người vẽ, (2) bản đồ xác suất mềm của FoSp (AAAI 2024). FoSp được train theo kiểu cross-fitting / out-of-fold theo từng video, và chỉ được phép sửa nhãn SAM trong bounding box khi dự đoán ổn định. Tôi cần kiểm tra tính mới. Chỉ tính bài đã được hội nghị/tạp chí chấp nhận (2023–2026); bài chỉ có arXiv thì liệt kê riêng.

A. Kiểm tra nơi đăng, năm, DOI/link chính thức và tóm tắt cơ chế (2–3 câu) của:
   - Boxes2Pixels: Learning Defect Segmentation from Noisy SAM Masks (arXiv 2604.11162) — có phải CVPR Workshop 2026 không?
   - WISE: A Lightweight, Weakly-Supervised Model for Onboard Fire Smoke Detection and Localization (arXiv 2609.18227) — tạp chí nào?
   - Decoupled Topology Distance Distillation for Lightweight Smoke Detection in Aerial Remote Sensing Images (Fire, MDPI 2026)
   - Dual-Teacher Knowledge Distillation with SAM and Learnable Prototype Guidance for Semi-supervised 3D Medical Segmentation (MICCAI 2026)
   - Weakly Supervised Semantic Segmentation via Alternate Self-Dual Teaching (IEEE TIP, DOI 10.1109/TIP.2023.3343112) — năm xuất bản chính thức
   - Focus on the Fog: Leveraging Student Uncertainty for Guided Knowledge Distillation in Semantic Segmentation (ICIP 2026)

B. "AusSmoke meets MultiNatSmoke" (WACV 2026, arXiv 2604.23542): mô tả CHÍNH XÁC quy trình tạo nhãn (SAM từ bbox? FoSp tự huấn luyện? bao nhiêu vòng? người duyệt lại bao nhiêu ảnh?). Trích đoạn ngắn kèm số mục.

C. Tìm bài accepted (mọi lĩnh vực, ưu tiên khói/cháy) có ĐỦ các yếu tố: nhãn giả từ SAM + một teacher chuyên biệt cho xác suất mềm + chưng cất sang mạng nhẹ. Và riêng: bài nào dùng teacher cross-fitted / out-of-fold để tạo nhãn mềm cho knowledge distillation trong segmentation.

Định dạng: bảng (tên bài | tác giả | nơi đăng + năm | link chính thức | cơ chế | điểm giống/khác với đề tài của tôi). Mỗi mục ghi [ĐÃ XÁC MINH] / [MỘT PHẦN] / [KHÔNG TÌM THẤY]. Không bịa tên bài, tác giả, số liệu hay link. Trả lời tiếng Việt.
```

## Prompt G6 (môi trường cho FoSp trên RTX 50)

```
Tôi cần chạy FoSp (https://github.com/LujianYao/FoSp, dựa trên MMSegmentation 0.x và mmcv 1.x) trên GPU RTX 5060 Ti (kiến trúc Blackwell, compute capability 12.0) dưới Windows.
Môi trường dự kiến: Python 3.10, PyTorch 2.7.1 + CUDA 12.8 (cu128), mmcv==1.6.2 cài với MMCV_WITH_OPS=0 (không có CUDA ops).
Hãy tìm (GitHub issues của mmcv/mmsegmentation, diễn đàn PyTorch, tài liệu chính thức):
1. mmcv 1.6.2 bản không ops có cài và import được với Python 3.10 + PyTorch 2.7 không? Lỗi thường gặp và cách sửa.
2. MMSegmentation 0.x có những chỗ gọi API PyTorch đã bị bỏ ở 2.x (ví dụ torch._six, torch.nn.parallel._functions._get_stream) không?
3. PyTorch 2.7 cu128 có hỗ trợ đầy đủ sm_120 (RTX 50) trên Windows không?
Ghi nguồn cho từng ý; nếu không có thông tin thì ghi KHÔNG TÌM THẤY. Trả lời tiếng Việt.
```

## Prompt G7 + G8 (thiết kế loss và thống kê)

```
Tôi chưng cất tri thức cho bài toán phân đoạn nhị phân (khói) với hai nguồn giám sát mâu thuẫn: nhãn cứng (mặt nạ SAM, hay bỏ sót) và xác suất mềm từ một teacher (sigmoid, không phải softmax).
1. Tìm bài báo đã được chấp nhận (2019–2026) đề xuất cách KẾT HỢP nhãn cứng nhiễu và nhãn mềm của teacher khi chúng mâu thuẫn ở mức pixel (gating, one-sided relaxation, confidence-based selection, co-teaching cho segmentation). Tóm tắt công thức chính.
2. Với KD dùng sigmoid nhị phân có nhiệt độ τ: quy ước có nhân τ² vào loss không? Nguồn nào nêu rõ?
3. Thực hành khuyến nghị khi so sánh hai phương pháp chỉ với 3 seed ghép cặp (paired seeds): kiểm định nào phù hợp, cách báo cáo khoảng tin cậy, cảnh báo về lực thống kê. Ưu tiên nguồn uy tín (bài hướng dẫn thực hành ML, NeurIPS/ICML reproducibility).
Mỗi ý kèm nguồn chính thức; không có thì ghi KHÔNG TÌM THẤY. Trả lời tiếng Việt.
```
