# 02 — Paper cho hướng a và hướng b

Cột **Kiểm chứng** cho biết mình chắc đến đâu:
- **Đã kiểm (30/11)**: đã mở trang chính thức (CVF, NeurIPS, nhà xuất bản, arXiv, GitHub tác giả) trong phiên này.
- **Theo repo**: lấy từ `thamdinh_novelty_hybrid_sam_fosp_pidnet.md` (31/10) hoặc `reports/method_comparison.csv`; chưa mở lại trong phiên này.
- **Chưa kiểm**: chỉ thấy qua Gemini hoặc tóm tắt bên thứ ba. Không trích số liệu từ các bài này cho đến khi kiểm xong (xem `07_GEMINI_PROMPTS.md`).

PDF không đưa lên GitHub (bản quyền); chỉ lưu đường link. `paper/README.md` là danh mục cũ của dự án.

## Hai hướng là gì (một dòng mỗi hướng)

- **Hướng a — nhãn giả từ SAM là nhãn nhiễu.** Mask SAM bỏ sót khoảng 30% pixel khói. Câu hỏi: làm sao để student không học theo chỗ thiếu đó?
- **Hướng b — chưng cất từ nhiều teacher.** Ngoài SAM (đáp án cứng), dùng thêm FoSp (mô hình chuyên khói, cho xác suất mềm) làm teacher thứ hai cho PIDNet-S. Khi suy luận chỉ chạy PIDNet-S.
- **Kết hợp a + b:** dùng FoSp để *phát hiện và sửa có điều kiện* chỗ SAM bỏ sót, thay vì tin mù quáng vào bất kỳ teacher nào.

## Hướng a — nhãn giả SAM / nhãn nhiễu

| # | Paper | Nơi đăng | Vai trò với đề tài | Kiểm chứng |
|---|---|---|---|---|
| a1 | Pesonen et al., *Detecting Wildfires on UAVs with Real-Time Segmentation Trained by Larger Teacher Models* — [CVF](https://openaccess.thecvf.com/content/WACV2025/html/Pesonen_Detecting_Wildfires_on_UAVs_with_Real-Time_Segmentation_Trained_by_Larger_WACV_2025_paper.html), [arXiv 2408.10843](https://arxiv.org/abs/2408.10843), [code](https://gitlab.com/fgi_nls/public/wildfire-real-time-segmentation) | WACV 2025, tr. 5166–5176 | **Baseline trực tiếp.** bbox → SAM → PIDNet. Tự nêu hạn chế: nhiều báo động giả, phụ thuộc chất lượng nhãn SAM, gợi ý đổi prompt SAM hoặc tinh chỉnh SAM cho khói | Đã kiểm (30/11) |
| a2 | Pesonen et al., *Boreal Forest Fire: UAV-collected Wildfire Detection and Smoke Segmentation Dataset* — [DOI 10.1038/s41597-025-05634-0](https://doi.org/10.1038/s41597-025-05634-0) | Scientific Data 12, 1419 (2025) | Mô tả dữ liệu; đo chất lượng mask SAM: mIoU 0,636, P 0,912, R 0,693 trên 40 ảnh vẽ tay | Đã kiểm (đọc toàn văn) |
| a3 | Kirillov et al., *Segment Anything* — [arXiv 2304.02643](https://arxiv.org/abs/2304.02643) | ICCV 2023 | Teacher 1 (tạo mask từ bbox) | Kiến thức ổn định |
| a4 | Yao et al., *CoSW: Conditional Sample Weighting for Smoke Segmentation with Label Noise* — [NeurIPS](https://proceedings.neurips.cc/paper_files/paper/2024/hash/c1366167e310460f2386c36152a897d6-Abstract-Conference.html), DOI 10.52202/079017-3389 | NeurIPS 2024 | **Gần nhất cho hướng a**: gán trọng số pixel theo prototype để chống nhãn nhiễu trong phân đoạn khói. Không dùng SAM, không dùng teacher thứ hai | Đã kiểm |
| a5 | Lendering, Akdag, Bondarev, *Boxes2Pixels: Learning Defect Segmentation from Noisy SAM Masks* — [arXiv 2604.11162](https://arxiv.org/abs/2604.11162), [code](https://github.com/CLendering/Boxes2Pixels) | CVPR Workshop 2026 (theo repo) | **Tiền lệ trực tiếp** cho "bbox → SAM là teacher nhiễu → student nhỏ" và "tự sửa vùng SAM bỏ sót" (one-sided self-correction). Khác miền: lỗi bề mặt công nghiệp | arXiv: đã kiểm; nơi đăng: theo repo |
| a6 | Liu et al., *ADELE: Adaptive Early-Learning Correction for Segmentation from Noisy Annotations* — [arXiv 2110.03740](https://arxiv.org/abs/2110.03740) | CVPR 2022 | Sửa nhãn nhiễu sau giai đoạn học sớm | Theo repo |
| a7 | Salehi et al., *Tversky loss function for image segmentation* — [arXiv 1706.05721](https://arxiv.org/abs/1706.05721) | MLMI 2017 | Loss dùng trong BRRC (vòng trước) | Theo repo |
| a8 | Wang M., luận văn thạc sĩ VU Amsterdam 2026 (IJmond) — [Hugging Face](https://huggingface.co/Minggg0518/ijmond-smoke-segmentation) | Luận văn, **không bình duyệt** | **Kết quả âm:** trọng số mềm theo pixel không thắng baseline khi chạy nhiều seed. Lý do để mình bắt buộc có ablation và 3 seed | Đã kiểm (trang HF) |

## Hướng b — chưng cất tri thức từ nhiều teacher

| # | Paper | Nơi đăng | Vai trò với đề tài | Kiểm chứng |
|---|---|---|---|---|
| b1 | Yao et al., *FoSp: Focus and Separation Network for Early Smoke Segmentation* — [arXiv 2306.04474](https://arxiv.org/abs/2306.04474), [code](https://github.com/LujianYao/FoSp), DOI 10.1609/aaai.v38i7.28484 | AAAI 2024 | **Teacher 2.** Trên Protocol P, FoSp đạt 0,613 test (cao nhất trong 5 phương pháp của dự án), nhưng nặng và chậm | Đã kiểm |
| b2 | Hinton, Vinyals, Dean, *Distilling the Knowledge in a Neural Network* — [arXiv 1503.02531](https://arxiv.org/abs/1503.02531) | 2015 | Nền tảng KD, nhiệt độ τ | Kiến thức ổn định |
| b3 | Xu et al., *PIDNet* — [arXiv 2206.02066](https://arxiv.org/abs/2206.02066) | CVPR 2023 | Student. PIDNet-S 7,72M tham số (repo đếm 7.716.291) | Đã kiểm |
| b4 | Li et al., *AusSmoke meets MultiNatSmoke* — [arXiv 2604.23542](https://arxiv.org/abs/2604.23542), [GitHub](https://github.com/henryzhao0615/MultiNatSmoke) | WACV 2026, tr. 7996–8006 | Theo repo, họ tạo nhãn bằng SAM từ bbox + **FoSp tự huấn luyện** + người duyệt lại. Tức là FoSp đã được dùng để làm tốt nhãn SAM — **nhưng để làm nhãn có người duyệt, không phải chưng cất vào student nhẹ**. Phải trích và phân biệt rõ | Bài: đã kiểm; chi tiết quy trình nhãn: theo repo |
| b5 | Lu et al., *WISE: A Lightweight, Weakly-Supervised Model for Onboard Fire Smoke Detection and Localization* — [arXiv 2609.18227](https://arxiv.org/abs/2609.18227) | 2026, ScienceDirect (theo repo) | Teacher offline cho bản đồ không gian mềm → student khói nhẹ. Ảnh vệ tinh, nhãn mức ô | Theo repo |
| b6 | *Decoupled Topology Distance Distillation for Lightweight Smoke Detection in Aerial Remote Sensing Images* (DeTD) — [MDPI Fire 9(8):340](https://www.mdpi.com/2571-6255/9/8/340) | Fire 2026 | KD cho **phát hiện** (bbox) khói trên không, không phải phân đoạn | Theo repo + Gemini |
| b7 | *Dual-Teacher Knowledge Distillation with SAM and Learnable Prototype Guidance for Semi-supervised 3D Medical Segmentation* — [MICCAI](https://papers.miccai.org/miccai-2026/0318-Paper3395.html) | MICCAI 2026 | Hai teacher (có SAM) → một student phân đoạn. Khác miền (y tế 3D) | Theo repo |
| b8 | Zhang et al., *Weakly Supervised Semantic Segmentation via Alternate Self-Dual Teaching* — DOI 10.1109/TIP.2023.3343112 | IEEE TIP | Hai teacher / một student, KD chọn lọc | Theo repo (năm đăng cần xem lại) |
| b9 | *Focus on the Fog: Leveraging Student Uncertainty for Guided KD in Semantic Segmentation* — [IEEE Xplore](https://ieeexplore.ieee.org/abstract/document/11630418/) | ICIP 2026 | KD có trọng số theo độ bất định của student | Theo repo |

## Bối cảnh (không phải hướng a/b nhưng thầy có thể hỏi)

| Paper | Nơi đăng | Vì sao cần biết | Kiểm chứng |
|---|---|---|---|
| Zhao, Li, Ji, Barnes, *False Alarm Rectification for Early Smoke Segmentation* (SmokeCPC) — [WACV poster](https://wacv.thecvf.com/virtual/2026/poster/715) | WACV 2026 | Giảm báo động giả bằng bộ phân loại mức ảnh. **Số IoU/FPR chưa xác minh** (hai nguồn mâu thuẫn: 0,28% và 30,31%) | Có trong danh sách accepted; số liệu chưa kiểm |
| Xie et al., *SegFormer* | NeurIPS 2021 | Backbone MiT của FoSp | Kiến thức ổn định |

## Ma trận "đã có ai làm chưa" cho tổ hợp của đề tài

| Thành phần | Đã có tiền lệ? | Ở đâu |
|---|---|---|
| bbox → SAM → student phân đoạn | Có | a1, a5 |
| Coi SAM là teacher nhiễu, sửa vùng SAM bỏ sót | Có (khác miền) | a5 |
| Chống nhãn nhiễu trong phân đoạn khói | Có | a4 |
| FoSp dùng để làm tốt nhãn SAM (có người duyệt) | Có | b4 |
| Teacher mềm offline → student khói nhẹ | Có (vệ tinh, nhãn ô) | b5 |
| Hai teacher (có SAM) → một student phân đoạn | Có (y tế) | b7, b8 |
| **SAM cứng + FoSp mềm *cross-fitted* + chỉ cho FoSp sửa SAM trong bbox khi đủ tin cậy → PIDNet-S cho khói UAV/camera tháp** | **Chưa thấy** trong các lượt tìm đến 30/11 | — |

Kết luận trung thực: đóng góp tiềm năng là **cách kết hợp có điều kiện và kiểm chứng có kiểm soát** trên bài toán khói, không phải một nguyên lý KD mới. Không dùng các câu "lần đầu tiên dùng KD cho khói", "lần đầu dùng hai teacher", "lần đầu sửa nhãn SAM".
