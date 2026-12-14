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
