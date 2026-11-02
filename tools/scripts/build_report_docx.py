"""Build the Word report reports/BaoCao_WildfireResearch.docx (python-docx). All numbers come from the locked test
results, the calibration JSON, epochs.csv files and reports/*.md (see the source notes in each section)."""
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT  # noqa: F401
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
FIG = ROOT / "reports" / "figures"
OUT = ROOT / "reports" / "BaoCao_WildfireResearch.docx"

doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
sec.left_margin = sec.right_margin = Cm(2.2)
sec.top_margin = sec.bottom_margin = Cm(2.0)

st = doc.styles["Normal"]
st.font.name = "Times New Roman"
st.font.size = Pt(12)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.space_after = Pt(4)
st.paragraph_format.line_spacing = 1.15
for lvl, size in ((1, 16), (2, 13.5), (3, 12)):
    h = doc.styles[f"Heading {lvl}"]
    h.font.name = "Times New Roman"
    h.font.size = Pt(size)
    h.font.bold = True
    h.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
    h.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    h.paragraph_format.space_before = Pt(12 if lvl == 1 else 8)
    h.paragraph_format.space_after = Pt(4)

FIGNO = [0]
TABNO = [0]


def H(text, lvl=1):
    doc.add_heading(text, level=lvl)


def P(text="", bold_prefix=None, italic=False, size=None, align=None):
    p = doc.add_paragraph()
    if bold_prefix:
        r = p.add_run(bold_prefix)
        r.bold = True
    r = p.add_run(text)
    r.italic = italic
    if size:
        r.font.size = Pt(size)
    if align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "justify":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    return p


def B(items, style="List Bullet"):
    for it in items:
        p = doc.add_paragraph(style=style)
        if isinstance(it, tuple):
            r = p.add_run(it[0])
            r.bold = True
            p.add_run(it[1])
        else:
            p.add_run(it)


def N(items):
    """Numbered list restarting at 1 (explicit numbers: Word's List Number style continues across sections)."""
    for i, it in enumerate(items, 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.9)
        p.paragraph_format.first_line_indent = Cm(-0.6)
        p.add_run(f"{i}.  ")
        p.add_run(it)


def EQ(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.font.name = "Cambria Math"
    r.font.size = Pt(11.5)
    r.italic = True


def shade(cell, color="D9E2F3"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def T(caption, header, rows, widths=None, size=9.5, bold_rows=()):
    TABNO[0] += 1
    cp = doc.add_paragraph()
    r = cp.add_run(f"Bảng {TABNO[0]}. {caption}")
    r.bold = True
    r.font.size = Pt(10.5)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        run = c.paragraphs[0].add_run(str(h))
        run.bold = True
        run.font.size = Pt(size)
        shade(c)
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(v))
            run.font.size = Pt(size)
            if ri in bold_rows:
                run.bold = True
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


def F(path, caption, width=16):
    FIGNO[0] += 1
    doc.add_picture(str(path), width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"Hình {FIGNO[0]}. {caption}")
    r.italic = True
    r.font.size = Pt(10)


def TOC():
    p = doc.add_paragraph()
    run = p.add_run()
    for tag, txt in (("begin", None), (None, 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None), (None, "x"), ("end", None)):
        if tag:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), tag)
            run._r.append(fc)
        elif txt == "x":
            t = OxmlElement("w:t")
            t.text = "Mục lục — trong Word: bấm chuột phải → Update Field nếu chưa hiện."
            run._r.append(t)
        else:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = txt
            run._r.append(it)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ================================================================ COVER
for _ in range(4):
    doc.add_paragraph()
P("BÁO CÁO DỰ ÁN NGHIÊN CỨU", size=14, align="center").runs[0].bold = True
t = P("PHÂN ĐOẠN KHÓI CHÁY RỪNG THỜI GIAN THỰC TỪ ẢNH UAV:", size=18, align="center")
t.runs[0].bold = True
t = P("TÁI THỰC NGHIỆM WACV 2025, SO SÁNH PHƯƠNG PHÁP VÀ CẢI TIẾN HÀM MẤT MÁT BRRC", size=16, align="center")
t.runs[0].bold = True
doc.add_paragraph()
P("Bài báo nền tảng: Pesonen et al., “Detecting Wildfires on UAVs with Real-Time Segmentation Trained by "
  "Larger Teacher Models”, WACV 2025", italic=True, align="center")
for _ in range(6):
    doc.add_paragraph()
P("Sinh viên thực hiện: ……………………………………", align="center")
P("Giảng viên hướng dẫn: ……………………………………", align="center")
P("Thời gian thực hiện: 11/10/2026 – 01/11/2026", align="center")
P("Kho mã nguồn: github.com/ducsenpai000-creator/wildfire_research", align="center", size=10)
page_break()

# ================================================================ ABSTRACT
H("Tóm tắt")
P("Dự án nghiên cứu bài toán phân đoạn khói cháy rừng (phân loại từng điểm ảnh là khói hay nền) trên ảnh chụp từ "
  "UAV và camera tháp quan sát, với ràng buộc mô hình phải đủ nhẹ để chạy thời gian thực trên thiết bị bay. "
  "Công việc gồm ba phần. (1) Tái thực nghiệm bài báo WACV 2025 của Pesonen và cộng sự: mô hình học sinh PIDNet-S "
  "(7,72 triệu tham số) học từ nhãn giả do SAM tạo trong khung chữ nhật. Chấm lại 4 checkpoint của tác giả khớp "
  "tuyệt đối số công bố; tự huấn luyện lại đạt mIoU 0,608 so với 0,594 công bố. Phân tích pháp y checkpoint phát "
  "hiện code phát hành tắt khởi tạo ImageNet, tốc độ học thật là 1e-4 (bài báo ghi 1e-3) và hàm mất mát biên luôn "
  "bằng 0. (2) So sánh 5 phương pháp trên cùng giao thức dữ liệu (3 252 / 701 / 80 ảnh) và cùng bộ chấm. "
  "(3) Đề xuất BRRC — bổ sung số hạng Tversky (λ = 5) vào hàm mất mát — và đánh giá có đăng ký trước, khóa tập "
  "test bằng SHA-256, 3 seed. Ở ngưỡng 0,5, BRRC đạt 0,612 ± 0,015 so với mốc cùng điều kiện 0,588 ± 0,004 "
  "(p = 0,10). Sau khi chọn ngưỡng quyết định trên tập validation, BRRC đạt 0,624 ± 0,006 so với 0,597 ± 0,003 "
  "(+0,027, Welch p = 0,005; tập test đã được dùng lại). Cải thiện đến từ precision (+0,07 đến +0,11) và ảnh khói "
  "nhỏ AIFM, không phải từ recall như giả thuyết ban đầu; thành phần giảm trọng số vùng biên cho kết quả âm.",
  align="justify")
P("Từ khóa: phân đoạn khói, cháy rừng, UAV, PIDNet, SAM, nhãn giả, teacher–student, hàm mất mát Tversky, "
  "tái thực nghiệm, hiệu chỉnh ngưỡng.", italic=True)
TOC()
page_break()

# ================================================================ 1. INTRODUCTION
H("1. Giới thiệu")
H("1.1 Bối cảnh và động lực", 2)
P("Cháy rừng phát hiện càng sớm càng dễ khống chế; khói thường xuất hiện trước khi nhìn thấy lửa. UAV (drone) có "
  "thể giám sát diện rộng, nhưng cần thuật toán tự nhận diện khói chạy ngay trên máy tính nhúng của UAV "
  "(ví dụ NVIDIA Jetson Orin NX) thay vì gửi ảnh về máy chủ. Phân đoạn ảnh (segmentation) cho biết chính xác vùng "
  "khói ở đâu, hữu ích hơn phân loại cả ảnh.", align="justify")
P("Khó khăn chính: (a) gán nhãn từng điểm ảnh rất tốn công; (b) khói mỏng, biên mờ, có khi chỉ vài chục điểm ảnh "
  "ở xa; (c) mô hình phải nhỏ và nhanh. Bài báo WACV 2025 giải quyết (a) bằng cách để người chỉ kẻ khung chữ nhật, "
  "để mô hình lớn SAM tô mask trong khung (nhãn giả), rồi huấn luyện mô hình nhỏ PIDNet-S.", align="justify")
H("1.2 Câu hỏi nghiên cứu", 2)
N(["RQ1 — Có tái lập được kết quả của bài báo WACV 2025 bằng code và dữ liệu công khai không? Nếu không, vì sao?",
   "RQ2 — Trên cùng giao thức dữ liệu và cùng bộ chấm, PIDNet-S so với các phương pháp phân đoạn khói/tổng quát "
   "khác (FoSp, SegFormer-B2, Mask2Former, DSA) như thế nào?",
   "RQ3 — Nhãn giả SAM bảo thủ (recall thấp). Thay đổi hàm mất mát (BRRC) có giúp học sinh real-time học tốt hơn "
   "mà không thay đổi dữ liệu, nhãn hay kiến trúc không?",
   "RQ4 — Những cải tiến chi phí thấp (không huấn luyện lại) như chọn lại ngưỡng quyết định có giá trị không?"])
H("1.3 Đóng góp", 2)
B([("Tái thực nghiệm đầy đủ, có kiểm chứng: ", "khớp tuyệt đối số công bố khi chấm checkpoint của tác giả; tự "
    "huấn luyện lại đạt 0,608 (công bố 0,594)."),
   ("Phát hiện 8 sai khác giữa bài báo và code, ", "trong đó 3 phát hiện quan trọng được chứng minh bằng pháp y "
    "trọng số: tốc độ học thật 1e-4 (khớp đến từng bit), có dùng khởi tạo ImageNet, hàm mất mát biên luôn bằng 0; "
    "và một số liệu bị ghi nhầm trong bài báo dữ liệu Scientific Data."),
   ("Bộ so sánh 5 phương pháp ", "trên cùng dữ liệu, cùng 80 ảnh test và cùng bộ chấm có khóa."),
   ("BRRC: ", "nghiên cứu thực nghiệm có kiểm soát (đăng ký trước, lưới ablation, 3 seed) về điều chỉnh hàm mất mát "
    "cho nhãn giả SAM bảo thủ — kèm kết quả âm được báo cáo đầy đủ."),
   ("Hiệu chỉnh ngưỡng trên validation: ", "cải tiến không tốn huấn luyện, giảm dao động giữa các seed và giúp "
    "khác biệt BRRC – mốc đạt ý nghĩa thống kê."),
   ("Hạ tầng tái lập: ", "hàng đợi thí nghiệm tự động, khóa test SHA-256, sổ ghi thí nghiệm, demo, bản đóng gói "
    "chuyển máy.")])
H("1.4 Phạm vi", 2)
P("Chỉ dùng giao thức dữ liệu của bài báo (Protocol P). Không thêm dữ liệu ngoài, không tạo lại nhãn, không chia lại "
  "tập. Phần cứng: một laptop RTX 3050 6 GB (giới hạn 5 GB VRAM theo yêu cầu). Không tái lập: teacher BoxSnake (không "
  "có code), đo tốc độ trên Jetson (không có thiết bị), Bảng 6–7 của bài báo (không có dữ liệu), huấn luyện lại "
  "PIDNet-M/L (thời gian GPU).", align="justify")

# ================================================================ 2. BACKGROUND
H("2. Cơ sở lý thuyết")
H("2.1 Phân đoạn ngữ nghĩa nhị phân", 2)
P("Đầu vào là ảnh RGB; đầu ra là bản đồ xác suất p(x) ∈ [0, 1] cho mỗi điểm ảnh x là khói. Mask dự đoán là "
  "p(x) > t, với ngưỡng t (mặc định 0,5). Nhãn là mask nhị phân y(x) ∈ {0, 1}.", align="justify")
H("2.2 PIDNet", 2)
P("PIDNet (Xu và cộng sự, CVPR 2023) là mạng phân đoạn thời gian thực lấy cảm hứng từ bộ điều khiển PID, gồm ba "
  "nhánh: P (chi tiết, độ phân giải cao), I (ngữ cảnh, tổng hợp toàn cục) và D (biên). Nhánh D hướng dẫn việc trộn "
  "hai nhánh P và I. Mạng có 3 đầu ra: đầu phụ của nhánh P, đầu chính, và đầu dự đoán biên. Bản nhỏ nhất PIDNet-S có "
  "7 716 291 tham số (khớp 7,72M của bài báo).", align="justify")
H("2.3 SAM và nhãn giả từ khung chữ nhật", 2)
P("Segment Anything Model (SAM, ViT-H) nhận một khung chữ nhật làm gợi ý và trả về mask của vật thể trong khung. "
  "Nhãn do SAM tạo là nhãn giả (pseudo-label): nhanh nhưng có sai số. So với mask vẽ tay trên 80 ảnh test, nhãn SAM "
  "có precision 0,912 nhưng recall chỉ 0,693 — tức là tô thiếu khói (bảo thủ).", align="justify")
H("2.4 Mô hình thầy – trò (teacher–student)", 2)
P("Mô hình lớn (thầy) tạo giám sát cho mô hình nhỏ (trò). Khi triển khai chỉ cần trò, nên giữ được tốc độ. Trong "
  "WACV 2025, thầy là SAM (hoặc Mask R-CNN huấn luyện bằng BoxSnake), trò là PIDNet.", align="justify")
H("2.5 Hàm mất mát", 2)
P("Hàm mất mát gốc của WACV (theo code phát hành):", bold_prefix="")
EQ("L_WACV = 0,4·BCE(đầu P, y) + 20·BCE(đầu chính, y) + 1·L_biên + 1·L_BAS")
B(["BCE (binary cross-entropy) với pos_weight = 2,5 — phạt bỏ sót khói nặng hơn 2,5 lần (không có trong bài báo).",
   "L_biên: weighted BCE trên nhãn biên (Canny trên mask, giãn 4×4). Trong code luôn bằng 0 (xem mục 6.1).",
   "L_BAS (boundary-aware): BCE chỉ tính ở điểm ảnh mà đầu biên dự đoán > 0,8."])
P("Hàm mất mát Tversky (Salehi và cộng sự, 2017), tính mềm trên xác suất của đầu chính, theo từng ảnh:")
EQ("L_T = 1 − (TP + 1) / (TP + α·FP + β·FN + 1),   TP = Σ p·y,  FP = Σ p·(1−y),  FN = Σ (1−p)·y")
P("Với α = 0,3 và β = 0,7 (β > α), bỏ sót khói (FN) bị phạt nặng hơn tô thừa (FP).")
H("2.6 Chỉ số đánh giá", 2)
P("Theo Eq. 1 của bài báo và code eval.py, mọi chỉ số tính cho từng ảnh rồi lấy trung bình trên N ảnh test:")
EQ("IoU_i = TP_i / (TP_i + FP_i + FN_i);     mIoU = (1/N)·Σ IoU_i   (ảnh không có khói thật → IoU_i = 1)")
EQ("Precision = TP/(TP+FP),   Recall = TP/(TP+FN),   F1 = 2TP/(2TP+FP+FN),   Accuracy = (TP+TN)/(P+N)")
P("Chỉ số chính là mIoU ở ngưỡng 0,5. Báo cáo riêng cho 40 ảnh Boreal (UAV) và 40 ảnh AIFM (camera tháp). Khi "
  "huấn luyện, chỉ số chọn checkpoint là IoU gộp điểm ảnh trên từng lô 16 ảnh của validation (giống code gốc).",
  align="justify")
H("2.7 Kiểm định thống kê", 2)
P("So sánh hai phương pháp, mỗi phương pháp 3 seed, bằng Welch t-test (không giả định phương sai bằng nhau). Với "
  "n = 3, lực kiểm định thấp; p-value được dùng như bằng chứng bổ trợ, không phải kết luận tuyệt đối. Mức dao động "
  "giữa các lần chạy được ước lượng từ chính bài báo: hai cấu hình thực chất giống hệt cho test 0,594 và 0,633 "
  "(≈ 0,04).", align="justify")

# ================================================================ 3. RELATED WORK
H("3. Tổng quan nghiên cứu liên quan")
T("Các phương pháp đã khảo sát (chi tiết: reports/literature_review.md, method_comparison.csv)",
  ["Phương pháp", "Hội nghị/năm", "Ý chính", "Dữ liệu", "So trực tiếp với Protocol P?"],
  [["PIDNet teacher–student", "WACV 2025", "Thầy SAM/BoxSnake → trò PIDNet, real-time", "AIFM + Boreal", "Có (bài gốc)"],
   ["PIDNet", "CVPR 2023", "Mạng 3 nhánh P/I/D", "Cityscapes, CamVid", "Là kiến trúc của trò"],
   ["FoSp", "AAAI 2024", "Focus + Separation cho khói nhỏ, MiT-B3", "SmokeSeg, SMOKE5K", "Đã chạy trên P"],
   ["DSA", "ECCV 2024", "Loss phân biệt (scatter matrix) cho khói sớm", "SmokeSeg, SMOKE5K", "Tự cài lại, chạy trên P"],
   ["SegFormer", "NeurIPS 2021", "Transformer phân cấp + decoder MLP", "ADE20K, Cityscapes", "Đã chạy trên P"],
   ["Mask2Former", "CVPR 2022", "Masked-attention, phân đoạn đa năng", "COCO, ADE20K", "Đã chạy trên P"],
   ["MultiNatSmoke", "WACV 2026", "Bộ dữ liệu khói lớn, công thức train SegFormer/M2F", "70 818 ảnh", "Nguồn công thức"],
   ["CoSW", "NeurIPS 2024", "Trọng số mẫu cho nhãn khói nhiễu", "SmokeSeg", "Không (không có code)"],
   ["Trans-BVM", "AAAI 2022", "Bayesian, đo độ bất định", "SMOKE5K", "Không"],
   ["FCRF-Net", "FAIA 2026", "Định tuyến đặc trưng theo bất định", "FLAME, Boreal", "Không (512 px, không rõ nhãn test)"],
   ["FCSNet", "JEIT 2025", "Lai Transformer–CNN miền tần số", "RealSmoke, SMOKE5K", "Không (chỉ có tóm tắt)"],
   ["FSSNet", "EAAI 2026", "Phân đoạn lửa + khói từ UAV", "FLAME-SMOKE", "Không (không đọc được toàn văn)"]],
  widths=[3.0, 2.2, 5.0, 3.0, 3.4], size=8.5)
P("Các công trình về hàm mất mát và nhãn nhiễu có liên quan tới BRRC: Tversky (2017), Focal Tversky (2019), SVLS "
  "(IPMI 2021, làm mềm nhãn theo không gian), vùng ignore quanh biên (Khoreva 2017), ADELE (CVPR 2022). Kết luận: hai "
  "thành phần của BRRC đều đã có tiền lệ, nên BRRC được trình bày như một nghiên cứu thực nghiệm có kiểm soát, không "
  "phải thuật toán mới. Về chưng cất tri thức cho khói/lửa: WISE (2026, ảnh vệ tinh), Boxes2Pixels (CVPRW 2026, SAM "
  "làm thầy nhiễu), DeTD (Fire 2026, phát hiện khói), cùng các công trình dual-teacher và KD theo độ bất định "
  "(chi tiết ở mục 10).", align="justify")

# ================================================================ 4. DATA
H("4. Dữ liệu")
H("4.1 Nguồn và kiểm tra toàn vẹn", 2)
T("Nguồn dữ liệu (reports/data_integrity.md)",
  ["Nguồn", "Nội dung", "Kiểm tra"],
  [["Boreal Forest Fire Subset C (Fairdata, CC BY 4.0)", "Ảnh UAV các đám cháy thí nghiệm ở Phần Lan",
    "Zip 479 MB, SHA-256 khớp máy chủ; 4 392/4 392 file khớp SHA-256 từng file"],
   ["AI For Mankind — bản sắp xếp lại của tác giả", "Ảnh camera tháp (HPWREN, Mỹ)",
    "Zip 246 MB; không có checksum chính thức → chỉ kiểm tra số lượng/cấu trúc"],
   ["FESB Croatia (41 ảnh)", "Bảng 6 của bài báo", "Không lấy được"],
   ["AIFM ảnh không khói (623)", "Bảng 7 (tỉ lệ báo nhầm)", "Không lấy được"]],
  widths=[5.0, 5.0, 6.6])
H("4.2 Giao thức chia dữ liệu (Protocol P)", 2)
T("Số ảnh theo tập (khớp Bảng 1 của bài báo)",
  ["Tập", "AIFM", "Boreal", "Tổng", "Nhãn", "Khung (bbox)", "Mask SAM"],
  [["Train", "2 068", "1 184", "3 252", "Nhãn giả SAM", "3 243", "3 218"],
   ["Validation", "453", "248", "701", "Nhãn giả SAM", "701", "680"],
   ["Test", "40", "40", "80", "Mask vẽ tay", "80", "80"]])
P("Tập chia do tác giả công bố, không chia lại: ảnh Boreal cách nhau khoảng 120 giây để tránh trùng; ảnh AIFM chia "
  "sao cho không chung vị trí/hướng nhìn. Danh sách file kèm SHA-256: data/manifests/protocol_P_manifest.csv. "
  "Protocol B (chỉ Boreal, 1 184/248/40) được chuẩn bị nhưng không dùng để huấn luyện.", align="justify")
H("4.3 Đặc điểm và bất thường (chỉ thống kê trên train/validation)", 2)
B(["Kích thước: AIFM 640×480; Boreal 2 048×1 080 (906 ảnh train, 210 val) hoặc 1 920×1 080. Code gốc đổi mọi ảnh "
   "về 1 080×1 920 nên có méo tỉ lệ nhẹ — giữ nguyên như code.",
   "Tỉ lệ điểm ảnh khói trung bình (trung vị): Boreal 22,4% (16,6%) train; AIFM chỉ 0,52% (0,12%) — khói AIFM rất nhỏ.",
   "34 ảnh train và 21 ảnh val không có mask SAM → được coi là ảnh không khói (theo loader gốc). Ảnh evoDJI_0001_frame23 "
   "có khung rỗng nhưng có mask SAM.",
   "Mask SAM phủ trung vị 47–48% diện tích khung người kẻ, chỉ 1–5% nằm ngoài khung → bằng chứng nhãn bảo thủ.",
   "Mask SAM nhị phân {0, 255}; không có nhãn ignore."])
H("4.4 Tiền xử lý và tăng cường dữ liệu", 2)
B(["Ảnh: đổi kích thước 1 080×1 920 (antialias) → chia 255 → chuẩn hóa ImageNet. Mask: đổi kích thước rồi làm tròn.",
   "Tăng cường (chỉ khi train, không lưu ra đĩa): lật ngang 50% + chọn ngẫu nhiên đều 1 trong 12 lựa chọn: không đổi, "
   "crop (thực tế không chạy do sai tên khóa), lật dọc, xoay 30°, phối cảnh, xóa ngẫu nhiên, ảnh xám, làm mờ, đảo màu, "
   "giảm/tăng độ nét, đổi màu.",
   "Nhãn biên: Canny trên mask, cắt viền 6 px, giãn 4×4."])
H("4.5 Bảo vệ tập test", 2)
P("Ảnh và mask test chỉ được băm SHA-256 theo byte cho đến lúc chấm chính thức; không giải mã, không hiển thị, không "
  "thống kê điểm ảnh. Không tạo ảnh tổng hợp, không nhân bản mẫu, không bỏ mẫu khó, không lọc theo dự đoán.",
  align="justify")

# ================================================================ 5. METHOD & SETUP
H("5. Phương pháp và thiết kế thực nghiệm")
F(FIG / "report_pipeline.png", "Quy trình tổng thể: nhãn giả SAM từ khung → huấn luyện PIDNet-S → chọn trên validation "
  "→ chấm test một lần có khóa.", 16)
H("5.1 Quy trình đánh giá trung thực", 2)
N(["Khóa giao thức trước khi chạy (reports/PROTOCOL_LOCK.md, có các phiên bản bổ sung, không sửa đè).",
   "Mã huấn luyện chỉ được dựng tập train/validation (hàm assert_not_test chặn tập khác).",
   "Đăng ký trước thiết kế và quy tắc chọn (BRRC_DESIGN_PREREGISTRATION.md, FINAL_EVALUATION_LOCK.md, "
   "THRESHOLD_CALIBRATION_PREREG.md).",
   "Chọn checkpoint/biến thể/ngưỡng chỉ theo validation.",
   "Trước mỗi lần chấm test: tạo file khóa ghi SHA-256 của code, checkpoint, config, manifest. Bộ chấm từ chối chạy nếu "
   "sai khác hoặc nếu khóa đã có kết quả (chấm đúng một lần). Chỉ lưu số tổng hợp.",
   "Ghi mọi lần chạy vào sổ thí nghiệm (reports/EXPERIMENT_LEDGER.csv, 23 dòng), kể cả lần lỗi.",
   "Sự cố: hai khóa đầu tiên bị lỗi đường dẫn trước khi đọc dữ liệu test → đánh dấu VOID, tạo khóa v2 (minh bạch)."])
H("5.2 Cấu hình mô hình mốc", 2)
T("Siêu tham số: bài báo ↔ code phát hành ↔ thực tế (PROTOCOL_LOCK.md §3)",
  ["Mục", "Bài báo", "Code phát hành", "Dự án dùng"],
  [["Kiến trúc", "PIDNet-S", "PIDNet-S (7 716 291 tham số)", "Như code"],
   ["Khởi tạo", "ImageNet", "Tắt (if False:) → từ đầu", "E0: từ đầu; E0-IN: ImageNet (nhánh P/I)"],
   ["Optimizer", "AdamW lr 1e-3, wd 1e-2", "AdamW lr 1e-4, wd 1e-2", "lr 1e-4 (pháp y xác nhận tác giả dùng 1e-4)"],
   ["Epoch / batch", "50 / 16", "50 / 16", "50 / 16 = micro-batch 4×4 (E0, E0-IN) hoặc 3,3,3,3,2,2 (5 GB)"],
   ["Đầu vào", "1 080×1 920", "1 080×1 920", "Như code"],
   ["Loss", "0,4/20/1/1, biên Gated-SCNN", "Như trên + pos_weight 2,5; biên ≡ 0", "Như code"],
   ["Tăng cường", "Kiểu TrivialAugment", "Đều 12 lựa chọn, crop không chạy", "Như code (không sửa)"],
   ["Seed", "Không nêu", "numpy 42, torch không seed", "numpy/torch/random 42 (+7, 2026)"],
   ["Chọn checkpoint", "Val mIoU tốt nhất", "eval.py nạp val loss thấp nhất", "Chính: val mIoU; phụ: val loss (báo cả hai)"],
   ["Độ chính xác số", "—", "fp32", "fp32 (không AMP)"]],
  widths=[3.0, 3.6, 4.6, 5.4], size=9)
H("5.3 Điều chỉnh bắt buộc do phần cứng", 2)
B(["GPU RTX 3050 Laptop 6 GB (Windows chiếm 0,8–1 GB); người dùng giới hạn 5 GB VRAM và yêu cầu CPU tải nhẹ.",
   "Batch 16 thực hiện bằng tích lũy gradient. Hệ quả duy nhất về toán: BatchNorm tính thống kê trên ≤ 4 ảnh thay vì 16. "
   "Mọi phép so sánh BRRC/DSA/mốc dùng cùng micro-batch 3 để công bằng.",
   "Trọng số ImageNet PIDNet-S lấy từ bản chuyển đổi của OpenMMLab (link gốc đã hỏng), đã xác minh tương ứng "
   "với khởi tạo của tác giả (cosine 0,964).",
   "Thư viện: Python 3.8.20, PyTorch 2.4.1+cu118, torchvision 0.19.1, torchmetrics 1.5.2, torcheval 0.0.7, "
   "OpenCV 4.10; tác giả không công bố phiên bản họ dùng.",
   "Tăng tốc không đổi kết quả: đọc ảnh validation bằng 2 luồng (epoch từ ~830 s xuống ~655 s); không dùng AMP, không đổi "
   "tốc độ học/epoch vì sẽ phá tính so sánh."])
H("5.4 Các phương pháp so sánh", 2)
T("Cấu hình các phương pháp so sánh (đăng ký trước, PROTOCOL_LOCK.md phiên bản 3)",
  ["Phương pháp", "Nguồn code", "Cấu hình", "Điều chỉnh", "Đỉnh VRAM"],
  [["Mốc PIDNet-S 5 GB", "Code gốc WACV", "Như E0-IN", "Micro-batch 3", "3,63 GiB"],
   ["SegFormer-B2", "Hugging Face, theo MultiNatSmoke", "nvidia/mit-b2, 512×512, BCE, AdamW 1e-4/0,01, 20 epoch, batch 32",
    "Micro-batch 2 (BN đầu ra thấy 2 ảnh); chọn trên val (MultiNatSmoke chọn trên test)", "2,85 GiB"],
   ["Mask2Former Swin-T", "Hugging Face, theo MultiNatSmoke", "ADE20K, 512, BCE, AdamW 1e-4, 20 epoch, batch 32",
    "Micro-batch 2 (không có BN → tương đương)", "4,44 GiB"],
   ["FoSp", "Code chính thức (không sửa)", "MiT-B3, 512, AdamW 6e-5 poly, 40k bước, batch 6, ngưỡng 0,4",
    "Micro 2×3; vá môi trường mmcv/yapf; dựng lại hàm chấm SmokeSeg bị thiếu", "≈4,9 GB"],
   ["DSA", "Tự cài lại (không có code)", "K = 5, λ = 0,4, γ = 1e-5, Sinkhorn 3 vòng",
    "ε = 0,05 và vị trí embedding là giả định", "3,86 GiB"]],
  widths=[2.8, 3.0, 4.6, 4.4, 1.8], size=8.5)
P("Lý do SegFormer/Mask2Former không dùng repo gốc: repo NVlabs/SegFormer cần mmcv-full 1.2.x + PyTorch 1.7, "
  "Mask2Former cần detectron2 và biên dịch CUDA — không chạy được trên Windows + PyTorch 2.4 không có trình biên dịch. "
  "DSA sau đó được loại khỏi so sánh chính (quyết định ngày 30/10, vì không có code gốc); kết quả vẫn được báo cáo.",
  align="justify")
H("5.5 Phương pháp đề xuất BRRC", 2)
P("BRRC (Boundary-Reliability and Recall-Calibrated loss) giữ nguyên mô hình mốc và chỉ thay hàm mất mát; nhãn không "
  "bị sửa. Gồm hai thành phần có thể bật/tắt:", align="justify")
B([("BR — giảm tin cậy dải nền ngoài biên (một phía): ", "với mỗi ảnh, bán kính r = clip(ρ·√A, 3, 40) px (A = diện tích "
    "khói). Điểm nền cách vùng khói d ≤ r có trọng số w = d/r; các điểm khác w = 1. Khoảng cách tính bằng giãn nở "
    "max-pool trên GPU. Áp vào hai số hạng BCE. Lý do: khói bị SAM bỏ sót hay nằm ngay ngoài biên mask."),
   ("RC — số hạng Tversky: ", "L = L_WACV(BR?) + λ·L_T, α = 0,3, β = 0,7.")])
T("Lưới thí nghiệm đăng ký trước (mỗi lần 50 epoch)",
  ["Mã", "BR (ρ)", "RC (λ)", "Seed", "Mục đích"],
  [["Mốc (E0-IN-m3)", "—", "—", "42, 7, 2026", "Mốc + ước lượng nhiễu seed"],
   ["E1a / E1b", "0,10 / 0,25", "—", "42", "Kiểm tra BR"],
   ["E2a / E2b", "—", "1 / 5", "42", "Kiểm tra RC"],
   ["E3", "ρ* tốt nhất", "λ* tốt nhất", "42", "Kết hợp (chọn theo val)"],
   ["BRRC-best", "theo val", "theo val", "7, 2026", "Độ ổn định theo seed"]])
P("Tiêu chí 'cải thiện' (cố định trước): trung bình test mIoU của BRRC-best (3 seed) cao hơn mốc (3 seed), chênh lệch "
  "lớn hơn độ lệch chuẩn giữa seed, và recall tăng đồng thời.", align="justify")
H("5.6 Hiệu chỉnh ngưỡng trên validation (vòng 2)", 2)
P("Không huấn luyện lại. Với mỗi checkpoint, thử t ∈ {0,05; 0,10; …; 0,95} trên 701 ảnh validation, chọn t* làm "
  "mIoU theo ảnh lớn nhất (hòa < 1e-4 → chọn gần 0,5). Chấm test một lần ở cả 0,5 và t* (khóa R2_THRESHOLD). FoSp được "
  "cố định seed numpy cho mỗi ảnh vì suy luận của nó có lấy mẫu ngẫu nhiên.", align="justify")

# ================================================================ 6. RESULTS
H("6. Kết quả")
H("6.1 Tái thực nghiệm WACV 2025 (RQ1)", 2)
T("Kết quả test 80 ảnh mask vẽ tay (ngưỡng 0,5) — khóa S1a, S1b, S1c",
  ["Mô hình", "Nguồn", "mIoU", "Boreal", "AIFM", "Acc", "Prec", "Rec", "F1"],
  [["PIDNet-S (bài báo)", "công bố", "0,594", "0,689", "0,498", "0,960", "0,891", "0,645", "0,707"],
   ["Checkpoint tác giả S", "chấm lại", "0,594", "0,689", "0,498", "0,960", "0,891", "0,645", "0,707"],
   ["Checkpoint tác giả M / L", "chấm lại", "0,606 / 0,594", "0,690 / 0,707", "0,522 / 0,482", "", "", "", ""],
   ["Checkpoint 'bỏ loss biên'", "chấm lại", "0,633", "0,725", "0,540", "0,965", "0,911", "0,689", "0,744"],
   ["E0: code y nguyên", "tự train", "0,474", "0,738", "0,210", "0,966", "0,678", "0,524", "0,561"],
   ["E0-IN: + ImageNet (chính)", "tự train", "0,608", "0,697", "0,518", "0,960", "0,877", "0,656", "0,719"],
   ["E0-IN (checkpoint phụ)", "tự train", "0,593", "0,719", "0,466", "0,963", "0,859", "0,626", "0,699"],
   ["Nhãn SAM vs mask vẽ tay", "chấm lại", "0,636", "0,646", "0,626", "0,958", "0,912", "0,693", "0,754"]],
  widths=[3.7, 1.7, 1.9, 1.9, 1.9, 1.2, 1.2, 1.2, 1.2], size=8.5, bold_rows=(5,))
P("Validation (nhãn SAM): checkpoint tác giả 0,540 (bài báo 0,540), E0-IN 0,525, E0 0,376. Kết luận RQ1: tái lập "
  "thành công; chênh lệch +0,014 nhỏ hơn dao động giữa các lần chạy (~0,04).", align="justify")
T("Các sai khác bài báo ↔ code và kết quả pháp y (reproduction_gaps.md, PROTOCOL_LOCK.md v2)",
  ["Mã", "Phát hiện", "Bằng chứng / hệ quả"],
  [["D-1", "Code tắt khởi tạo ImageNet", "conv1 của tác giả có tương quan không gian 0,45; cosine 0,964 với trọng số ImageNet "
    "(E0: 0,0006) → tác giả có dùng ImageNet; E0 chỉ đạt 0,474"],
   ["D-2", "Loss biên luôn bằng 0", "Nhãn biên bị chia 255 → {0; 0,004}; hàm loss đếm pixel = 1 → 0 pixel dương. Cũng đúng "
    "với checkpoint tác giả (trọng số BN đầu biên = 1,0 không đổi). Hai dòng 'đầy đủ' và 'bỏ loss biên' ở Bảng 8 là cùng "
    "phép tính → 0,594 vs 0,633 chính là nhiễu giữa lần chạy"],
   ["D-3", "Chọn checkpoint: bài báo theo val mIoU, eval.py nạp val loss", "Báo cáo cả hai"],
   ["D-4, D-5", "Xác suất tăng cường truyền sai; crop không bao giờ chạy", "Giữ như code"],
   ["D-6", "pos_weight = 2,5 không có trong bài báo", "Giữ như code"],
   ["D-7", "Tốc độ học: bài báo 1e-3, code 1e-4", "Mô phỏng float32 weight decay trên tham số không nhận gradient khớp "
    "đúng bit với lr 1e-4: checkpoint S dừng ở epoch 37 (M: 50, L: 21); không có nghiệm với 1e-3"],
   ["D-8", "IoU = 1 khi ảnh không có khói", "Giữ như code"],
   ["Sci. Data", "Chất lượng SAM 'trên 40 ảnh' = 0,636", "Thực ra là số của 80 ảnh; đúng trên 40 ảnh Boreal là 0,646"]],
  widths=[1.6, 5.0, 10.0], size=8.5)
H("6.2 So sánh các phương pháp (RQ2)", 2)
T("Test 80 ảnh, ngưỡng mặc định, 1 seed mỗi phương pháp (khóa S2_*)",
  ["Phương pháp", "mIoU", "Boreal", "AIFM", "Acc", "Prec", "Rec", "F1"],
  [["FoSp (ngưỡng 0,4 – config gốc)", "0,613", "0,674", "0,551", "0,960", "0,864", "0,663", "0,724"],
   ["FoSp (ngưỡng 0,5)", "0,600", "0,659", "0,539", "0,958", "0,868", "0,635", "0,712"],
   ["PIDNet-S tái thực nghiệm (E0-IN)", "0,608", "0,697", "0,518", "0,960", "0,877", "0,656", "0,719"],
   ["Mốc PIDNet-S 5 GB (seed 42)", "0,584", "0,665", "0,502", "0,959", "0,851", "0,633", "0,698"],
   ["Mask2Former Swin-T", "0,571", "0,694", "0,448", "0,960", "0,850", "0,604", "0,674"],
   ["SegFormer-B2", "0,485", "0,672", "0,298", "0,959", "0,811", "0,522", "0,590"],
   ["DSA trên PIDNet-S (loại khỏi so sánh chính)", "0,594", "0,693", "0,496", "0,961", "0,829", "0,666", "0,706"]],
  widths=[5.4, 1.4, 1.5, 1.5, 1.3, 1.3, 1.3, 1.3], size=9)
P("Nhận xét: FoSp tốt nhất ở AIFM (khói nhỏ) nhưng là mô hình nặng (47,3 triệu tham số). Các mô hình 512 px (SegFormer, "
  "Mask2Former) kém ở AIFM vì khói nhỏ mất chi tiết khi thu ảnh. Chênh lệch giữa các dòng một seed nhỏ hơn 0,04 không "
  "được coi là khác biệt chắc chắn.", align="justify")
H("6.3 Ablation BRRC trên validation (RQ3)", 2)
T("Validation (701 ảnh, nhãn SAM), val mIoU gộp theo lô – chỉ số chọn checkpoint",
  ["Lần chạy", "Thành phần", "Val mIoU", "Epoch tốt nhất", "Recall", "Precision", "F1"],
  [["Mốc s42 / s7 / s2026", "—", "0,527 / 0,527 / 0,529", "33 / 23 / 36", "0,616–0,658", "0,736–0,763", "0,641–0,656"],
   ["E1a", "BR ρ = 0,10", "0,507", "47", "0,632", "0,803", "0,629"],
   ["E1b", "BR ρ = 0,25", "0,520", "41", "0,626", "0,745", "0,637"],
   ["E2a", "Tversky λ = 1", "0,553", "28", "0,696", "0,760", "0,682"],
   ["E2b", "Tversky λ = 5", "0,587", "26", "0,700", "0,788", "0,711"],
   ["E3", "BR 0,25 + Tversky 5", "0,561", "24", "0,663", "0,768", "0,687"],
   ["BRRC-best s7 / s2026", "Tversky λ = 5", "0,575 / 0,558", "13 / 42", "", "", ""]],
  widths=[3.4, 3.2, 3.0, 2.0, 1.8, 1.8, 1.6], size=8.5, bold_rows=(4,))
P("Hàng đợi tự chọn theo validation: ρ* = 0,25, λ* = 5, BRRC-best = E2b (E3 thấp hơn E2b). Trung bình 3 seed trên "
  "validation: mốc 0,528 ± 0,001; BRRC 0,573 ± 0,015.", align="justify")
F(FIG / "report_val_curves.png", "Val mIoU theo epoch: mốc (xanh) và BRRC (cam), mỗi bên 3 seed; E0 (xám) để đối chiếu.", 15.5)
H("6.4 Test của mọi lần chạy BRRC (khóa FINAL_BRRC, chấm một lần)", 2)
T("Test 80 ảnh, ngưỡng 0,5, checkpoint chính (cột cuối: checkpoint phụ)",
  ["Lần chạy", "mIoU", "Boreal", "AIFM", "Prec", "Rec", "F1", "mIoU (phụ)"],
  [["E1a", "0,617", "0,712", "0,521", "0,851", "0,683", "0,724", "0,557"],
   ["E1b", "0,608", "0,698", "0,519", "0,815", "0,713", "0,721", "0,582"],
   ["E2a", "0,571", "0,628", "0,514", "0,860", "0,638", "0,689", "0,607"],
   ["E2b (BRRC s42)", "0,624", "0,689", "0,559", "0,902", "0,672", "0,743", "0,608"],
   ["E3", "0,614", "0,673", "0,554", "0,886", "0,673", "0,727", "0,614"],
   ["BRRC s7", "0,595", "0,681", "0,509", "0,885", "0,661", "0,715", "0,628"],
   ["BRRC s2026", "0,616", "0,689", "0,544", "0,912", "0,643", "0,731", "0,605"],
   ["Mốc s7 / s2026", "0,588 / 0,592", "0,686 / 0,725", "0,490 / 0,460", "0,828 / 0,808", "0,652 / 0,689", "0,699 / 0,704", "0,595 / 0,583"]],
  widths=[3.0, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9, 2.0], size=8.5)
P("E1a có test cao dù val thấp nhất: minh họa sự khác nhau giữa validation (nhãn SAM) và test (mask vẽ tay). Kết quả "
  "test không được dùng để chọn lại.", italic=True)
H("6.5 So sánh chính BRRC – mốc, 3 seed (ngưỡng 0,5)", 2)
T("Trung bình ± độ lệch chuẩn, Welch t-test (checkpoint chính)",
  ["Chỉ số", "Mốc (42/7/2026)", "BRRC (42/7/2026)", "Chênh", "p"],
  [["mIoU", "0,588 ± 0,004", "0,612 ± 0,015", "+0,024", "0,10"],
   ["Precision", "0,829 ± 0,021", "0,900 ± 0,014", "+0,071", "0,013"],
   ["Recall", "0,658 ± 0,029", "0,659 ± 0,015", "+0,001", "0,97"],
   ["F1", "0,700 ± 0,003", "0,730 ± 0,014", "+0,030", "0,06"],
   ["mIoU Boreal", "0,692 ± 0,030", "0,686 ± 0,005", "−0,006", "0,77"],
   ["mIoU AIFM", "0,484 ± 0,022", "0,538 ± 0,026", "+0,054", "0,05"],
   ["mIoU (checkpoint phụ)", "0,573 ± 0,028", "0,613 ± 0,012", "+0,040", "0,11"]],
  widths=[3.6, 3.4, 3.4, 2.2, 1.6])
P("Theo tiêu chí đăng ký trước: vế mIoU đạt; vế recall không đạt (+0,001); p = 0,10 chưa đủ chắc chắn ở mức 0,05. "
  "Cơ chế quan sát được là tăng precision, ngược với giả thuyết tăng recall.", align="justify")
H("6.6 Hiệu chỉnh ngưỡng (RQ4)", 2)
T("Ngưỡng t* chọn trên validation và val mIoU theo ảnh",
  ["Mô hình", "t*", "Val mIoU @0,5", "Val mIoU @t*"],
  [["PIDNet-S tái thực nghiệm", "0,35", "0,5205", "0,5281"],
   ["Mốc s42 / s7 / s2026", "0,40 / 0,30 / 0,30", "0,532 / 0,526 / 0,519", "0,535 / 0,532 / 0,526"],
   ["BRRC s42 / s7 / s2026", "0,55 / 0,25 / 0,40", "0,601 / 0,572 / 0,580", "0,601 / 0,578 / 0,581"],
   ["FoSp", "0,35", "0,548", "0,566"],
   ["SegFormer-B2", "0,25", "0,497", "0,516"],
   ["Mask2Former", "0,25", "0,521", "0,539"]],
  widths=[4.6, 3.6, 4.2, 4.2])
P("Kiểm tra toàn vẹn: ở t = 0,5, val mIoU khớp tuyệt đối số ghi khi huấn luyện; test của 9 checkpoint khớp tuyệt đối các "
  "khóa trước.", italic=True)
F(FIG / "report_threshold_curves.png", "Val mIoU theo ngưỡng (trung bình seed). Đường chấm: ngưỡng mặc định 0,5.", 15.5)
T("Test 80 ảnh: ngưỡng mặc định → ngưỡng chọn trên validation (khóa R2_THRESHOLD, tập test dùng lại)",
  ["Mô hình", "mIoU mặc định", "mIoU @t*", "Δ", "Prec @t*", "Rec @t*", "F1 @t*"],
  [["Mốc 5 GB (3 seed)", "0,588 ± 0,004", "0,597 ± 0,003", "+0,009", "0,788", "0,709", "0,709"],
   ["BRRC (3 seed)", "0,612 ± 0,015", "0,624 ± 0,006", "+0,012", "0,896", "0,678", "0,739"],
   ["PIDNet-S tái thực nghiệm", "0,608", "0,630", "+0,023", "0,881", "0,707", "0,742"],
   ["FoSp", "0,612 (t = 0,4)", "0,617", "+0,005", "0,855", "0,675", "0,728"],
   ["Mask2Former", "0,571", "0,625", "+0,054", "0,810", "0,699", "0,721"],
   ["SegFormer-B2", "0,485", "0,561", "+0,076", "0,794", "0,643", "0,673"]],
  widths=[4.2, 2.8, 2.6, 1.6, 1.8, 1.8, 1.8], size=9, bold_rows=(1,))
T("BRRC so với mốc khi cả hai dùng t* (3 seed, Welch t-test)",
  ["Chỉ số", "Mốc @t*", "BRRC @t*", "Chênh", "p"],
  [["mIoU", "0,597 ± 0,003", "0,624 ± 0,006", "+0,027", "0,005"],
   ["F1", "0,709 ± 0,003", "0,739 ± 0,003", "+0,030", "< 0,001"],
   ["Precision", "0,788 ± 0,044", "0,896 ± 0,030", "+0,109", "0,030"],
   ["Recall", "0,709 ± 0,040", "0,678 ± 0,028", "−0,031", "0,33"],
   ["mIoU Boreal", "0,718 ± 0,034", "0,705 ± 0,024", "−0,013", "0,61"],
   ["mIoU AIFM", "0,475 ± 0,039", "0,543 ± 0,022", "+0,068", "0,07"]],
  widths=[3.6, 3.4, 3.4, 2.2, 1.6], bold_rows=(0,))
F(FIG / "report_test_bars.png", "Test mIoU ở ngưỡng mặc định và ngưỡng chọn trên validation; thanh lỗi = độ lệch chuẩn 3 seed.", 15.5)
H("6.7 Hiệu năng tính toán", 2)
T("Số tham số, thời gian suy luận (RTX 3050 Laptop, fp32, batch 1) và thời gian huấn luyện",
  ["Mô hình", "Tham số", "Suy luận", "FPS", "Huấn luyện"],
  [["PIDNet-S / BRRC (cùng mạng)", "7,72 M", "61 ms (chỉ mạng, 1 080×1 920)", "16,4", "≈ 9,3 giờ / 50 epoch"],
   ["FoSp (MiT-B3)", "47,3 M", "407 ms (cả pipeline, 512 px)", "2,5", "≈ 24 giờ / 40k bước"],
   ["Mask2Former Swin-T", "47,4 M", "270 ms (cả pipeline)", "3,7", "≈ 5,1 giờ / 20 epoch"],
   ["SegFormer-B2", "27,3 M", "169 ms (cả pipeline)", "5,9", "≈ 3,7 giờ / 20 epoch"]],
  widths=[4.4, 1.8, 5.0, 1.4, 4.0], size=9)
P("BRRC không làm thay đổi kiến trúc nên kích thước và tốc độ suy luận giống hệt PIDNet-S. Bài báo báo cáo PIDNet-S "
  "25,88 FPS trên Jetson Orin NX với TensorRT; số trên laptop dùng PyTorch thuần và không so trực tiếp được. Thời gian "
  "các mô hình khác bao gồm đọc ảnh và hậu xử lý nên chỉ mang tính tham khảo (reports/inference_benchmark.json).",
  align="justify")
H("6.8 Minh họa định tính", 2)
demo = ROOT / "demo" / "output" / "karkkila_DJI_0006_frame76_compare.jpg"
if demo.exists():
    F(demo, "Một ảnh validation (Boreal): ảnh gốc và dự đoán của 5 mô hình ở ngưỡng mặc định (đỏ = khói dự đoán).", 16)

# ================================================================ 7. DISCUSSION
H("7. Thảo luận")
H("7.1 Trả lời các câu hỏi nghiên cứu", 2)
B([("RQ1: ", "Có. Tái lập thành công khi dùng đúng quy trình tác giả thực sự dùng (ImageNet, lr 1e-4); code phát "
    "hành chạy y nguyên thì không tái lập được (0,474)."),
   ("RQ2: ", "Ở ngưỡng mặc định FoSp ≈ PIDNet-S tái thực nghiệm > mốc 5 GB > Mask2Former > SegFormer-B2; sau hiệu "
    "chỉnh ngưỡng, Mask2Former bắt kịp (0,625). PIDNet-S nhẹ hơn 3,5–6 lần và nhanh hơn nhiều."),
   ("RQ3: ", "BRRC (thành phần Tversky) cải thiện mIoU và F1 so với mốc cùng điều kiện; thành phần BR không có ích."),
   ("RQ4: ", "Có. Hiệu chỉnh ngưỡng tăng mIoU cho mọi phương pháp (trừ một checkpoint), không tốn huấn luyện.")])
H("7.2 Vì sao BRRC tăng precision mà không tăng recall?", 2)
P("Giả thuyết ban đầu: β > α khiến mô hình tô rộng hơn → recall tăng. Thực tế precision tăng mạnh (đặc biệt AIFM), "
  "recall gần như không đổi. Giải thích khả dĩ (chưa kiểm chứng): Tversky tính theo từng ảnh nên ảnh có khói nhỏ có "
  "trọng số ngang ảnh khói lớn; mô hình học tránh tô nhầm nền thành khói ở ảnh AIFM nền phức tạp. Ngoài ra validation "
  "dùng nhãn SAM bảo thủ nên quy tắc chọn checkpoint vốn thiên về mô hình 'dè dặt'.", align="justify")
H("7.3 Validation và test không đồng nhất", 2)
P("Validation là nhãn SAM (recall 0,69 so với mask vẽ tay), test là mask vẽ tay. Một mô hình tô nhiều khói hơn SAM "
  "sẽ bị validation phạt như tô thừa. Ví dụ E1a: val thấp nhất nhưng test 0,617. Đây là giới hạn cố hữu của giao thức "
  "(không có validation vẽ tay).", align="justify")
H("7.4 Ý nghĩa của hiệu chỉnh ngưỡng", 2)
P("Ngưỡng tối ưu thấp hơn 0,5 với hầu hết mô hình vì nhãn SAM khiến mô hình đánh giá thấp xác suất khói. Phần lớn dao "
  "động giữa các seed của BRRC ở ngưỡng 0,5 là do lệch hiệu chỉnh xác suất: sau hiệu chỉnh, độ lệch chuẩn giảm từ 0,015 "
  "xuống 0,006, nên khác biệt với mốc đạt ý nghĩa thống kê. So sánh ở ngưỡng cố định 0,5 bất lợi cho SegFormer và "
  "Mask2Former (tăng 0,05–0,08 sau hiệu chỉnh).", align="justify")
H("7.5 Boreal và AIFM", 2)
P("Ảnh Boreal (khói lớn, chiếm ~22% ảnh) đạt mIoU ~0,69–0,72; AIFM (khói ~0,5% ảnh, ở xa) chỉ ~0,45–0,55. Cải thiện của "
  "BRRC tập trung ở AIFM (+0,05 đến +0,07), Boreal gần như không đổi.", align="justify")
H("7.6 Kết quả âm và tính công bằng", 2)
B(["Thành phần BR (giảm trọng số dải biên) không giúp ở cả ρ = 0,10 và 0,25, và làm giảm khi kết hợp với Tversky (E3).",
   "Phương pháp so sánh chỉ có 1 seed; SegFormer/Mask2Former theo công thức 512 px của bài khác; DSA tự cài lại — kết "
   "luận so sánh ngoài chỉ mang tính tham khảo.",
   "FoSp suy luận có tính ngẫu nhiên (np.random.randn trong FOSP_main.py dòng 173): dao động ≈ 0,001 mIoU."])

# ================================================================ 8. LIMITATIONS
H("8. Hạn chế và các mối đe dọa tính hợp lệ")
N(["Validation dùng nhãn SAM bảo thủ → lựa chọn mô hình/ngưỡng có thể lệch so với tối ưu trên mask vẽ tay.",
   "Tập test nhỏ (80 ảnh, 40 mỗi nguồn); dao động giữa lần chạy ~0,04.",
   "Tập test đã được dùng ở vòng 1 → kết quả vòng hiệu chỉnh ngưỡng là đánh giá dùng lại (có thể lạc quan).",
   "Chỉ 3 seed cho mốc và BRRC; 1 seed cho các phương pháp khác; lực thống kê thấp.",
   "Tích lũy gradient làm BatchNorm khác bài báo; phiên bản thư viện khác.",
   "Không đo tốc độ trên thiết bị UAV thật; không tái lập BoxSnake, Bảng 6–7, PIDNet-M/L.",
   "BRRC không phải thuật toán mới; cơ chế cải thiện khác với giả thuyết ban đầu."])

# ================================================================ 9. CONCLUSION
H("9. Kết luận")
P("Dự án đã tái thực nghiệm thành công WACV 2025 và làm rõ các sai khác giữa bài báo và code bằng bằng chứng pháp y. "
  "Trên cùng giao thức, bổ sung số hạng Tversky (BRRC) cho PIDNet-S cải thiện mIoU so với mốc cùng điều kiện mà không "
  "đổi kiến trúc hay tốc độ suy luận; kết hợp hiệu chỉnh ngưỡng trên validation, BRRC đạt test mIoU 0,624 ± 0,006 so "
  "với 0,597 ± 0,003 (p = 0,005; tập test dùng lại), ngang các mô hình nặng hơn nhiều lần như FoSp (0,617) và "
  "Mask2Former (0,625). Cải thiện đến từ việc giảm báo nhầm ở ảnh khói nhỏ, không phải tăng recall. Các kết quả âm "
  "(thành phần BR) được báo cáo đầy đủ.", align="justify")

# ================================================================ 10. FUTURE WORK
H("10. Hướng phát triển")
B([("Cải tiến ngắn hạn: ", "trộn trọng số 3 seed (model soup), hậu xử lý loại vùng nhỏ, lật ảnh khi suy luận, huấn "
    "luyện tiếp 10 epoch với loss biên đã sửa, SWA."),
   ("Vòng cải tiến tiếp: ", "sửa lỗi loss biên, tăng λ lên 10, trung bình trọng số EMA/SWA, loss Lovász (tối ưu IoU)."),
   ("Hybrid teacher–student (CBD-KD): ", "PIDNet-S học đồng thời từ nhãn cứng SAM và xác suất mềm của FoSp; thầy FoSp "
    "huấn luyện chéo (out-of-fold) để tránh chép nhãn SAM, ràng buộc theo khung, cơ chế xử lý vùng hai thầy bất đồng. "
    "Thẩm định cho thấy từng thành phần đã có tiền lệ (WISE, Boxes2Pixels, dual-teacher KD…), tính mới nằm ở tổ hợp và "
    "quy tắc quyết định; cần sửa 4 vấn đề (thiên lệch thầy, xung đột loss, logit(0), trọng số tin cậy) trước khi chạy. "
    "Ước tính ~4,7 ngày GPU trên máy hiện tại (reports/HYBRID_KD_FRAMEWORK.md)."),
   ("Đánh giá: ", "thêm seed cho FoSp/SegFormer/Mask2Former (~66 giờ); tạo tập test vẽ tay mới độc lập; đo tốc độ trên "
    "Jetson."),
   ("Đã cân nhắc và hủy: ", "tái thực nghiệm FoSp trên SmokeSeg (đã tải 6 144 ảnh, chạy tới 3 000/120 000 bước, hủy theo "
    "quyết định giữ mọi so sánh trên Protocol P; tập test SmokeSeg chưa từng chấm).")])

# ================================================================ 11. REPRODUCIBILITY
H("11. Tái lập và sản phẩm")
T("Sản phẩm của dự án",
  ["Sản phẩm", "Vị trí", "Ghi chú"],
  [["Báo cáo kỹ thuật", "reports/final_report.md", "Bản đầy đủ cho chuyên môn"],
   ["Khóa giao thức", "reports/PROTOCOL_LOCK.md", "Mọi cấu hình và sai khác"],
   ["Kết quả test có khóa", "reports/test_results/, reports/locks/", "S1a, S1b, S1c, S2_*, FINAL_BRRC, R2_THRESHOLD"],
   ["Sổ thí nghiệm", "reports/EXPERIMENT_LEDGER.csv", "23 lần chạy"],
   ["Mã nguồn", "research_extension/, tools/scripts/", "train_repro.py, brrc.py, final_test_eval.py, queue_runner.py…"],
   ["Hàng đợi tự động", "train.cmd / stop.cmd / watch.cmd", "Tự resume, dừng an toàn, báo cáo hằng ngày"],
   ["Demo", "demo/demo.cmd", "Ảnh ghép 5 mô hình + summary.csv"],
   ["Bản đóng gói chuyển máy", "D:\\wildfire_research_portable(.zip)", "2,71 GB; setup_new_machine.ps1"],
   ["Kho GitHub", "github.com/ducsenpai000-creator/wildfire_research", "Bản 24/10 (chưa có kết quả sau ngày này)"],
   ["Tổng hợp dễ đọc", "TONG_HOP_DU_AN.md", "Cho người mới"]],
  widths=[3.8, 6.2, 6.6], size=9)
P("Lệnh chạy chính: train.cmd (chạy/tiếp tục hàng đợi), stop.cmd (dừng an toàn), demo\\demo.cmd [ảnh]. Môi trường: "
  "configs/requirements_lock_*.txt; trên máy mới chạy setup_new_machine.ps1 (tự kiểm tra SHA-256 dữ liệu).")

# ================================================================ REFERENCES
H("Tài liệu tham khảo")
refs = [
    "Pesonen J. et al. Detecting Wildfires on UAVs with Real-Time Segmentation Trained by Larger Teacher Models. WACV 2025, pp. 5166–5176. arXiv:2408.10843.",
    "Boreal Forest Fire dataset. Scientific Data 12 (2025). DOI 10.1038/s41597-025-05634-0.",
    "Xu J., Xiong Z., Bhattacharyya S. P. PIDNet: A Real-time Semantic Segmentation Network Inspired by PID Controllers. CVPR 2023.",
    "Kirillov A. et al. Segment Anything. ICCV 2023.",
    "Yao L. et al. FoSp: Focus and Separation Network for Early Smoke Segmentation. AAAI 2024.",
    "Yao L. et al. DSA: Discriminative Scatter Analysis for Early Smoke Segmentation. ECCV 2024.",
    "Xie E. et al. SegFormer: Simple and Efficient Design for Semantic Segmentation with Transformers. NeurIPS 2021.",
    "Cheng B. et al. Masked-attention Mask Transformer for Universal Image Segmentation. CVPR 2022.",
    "Li W. et al. AusSmoke meets MultiNatSmoke: a fully-labelled diverse smoke segmentation dataset. WACV 2026.",
    "Salehi S. S. M., Erdogmus D., Gholipour A. Tversky loss function for image segmentation using 3D fully convolutional deep networks. MLMI 2017.",
    "Islam M., Glocker B. Spatially Varying Label Smoothing. IPMI 2021.",
    "Yao L. et al. CoSW: Conditional Sample Weighting for Smoke Segmentation with Label Noise. NeurIPS 2024.",
    "Yan S., Zhang J., Barnes N. Transmission-Guided Bayesian Generative Model for Smoke Segmentation. AAAI 2022.",
    "Nguyen H. N. et al. Flame Context Routing–Fusion Networks for UAV-Based Wildfire Segmentation. FAIA 430, 2026.",
    "Liu S. et al. Adaptive Early-Learning Correction for Segmentation from Noisy Annotations (ADELE). CVPR 2022.",
    "Hinton G., Vinyals O., Dean J. Distilling the Knowledge in a Neural Network. arXiv:1503.02531, 2015.",
    "Lu S. et al. WISE: A Lightweight, Weakly-Supervised Model for Onboard Fire Smoke Detection and Localization. arXiv:2609.18227, 2026.",
    "Lendering C., Akdag E., Bondarev E. Boxes2Pixels: Learning Defect Segmentation from Noisy SAM Masks. CVPRW 2026. arXiv:2604.11162.",
    "Wortsman M. et al. Model soups. ICML 2022.",
]
for i, r in enumerate(refs, 1):
    P(f"[{i}] {r}", size=10)

# ================================================================ APPENDICES
page_break()
H("Phụ lục A. Câu hỏi giảng viên có thể hỏi và gợi ý trả lời")
qa = [
    ("Vì sao kết quả tái thực nghiệm (0,608) cao hơn bài báo (0,594)?",
     "Chênh lệch +0,014 nhỏ hơn dao động giữa các lần chạy (~0,04, ước lượng từ chính Bảng 8 của bài báo, nơi hai cấu "
     "hình giống hệt cho 0,594 và 0,633). Không có cơ sở nói là tốt hơn."),
    ("Làm sao biết tác giả dùng lr 1e-4 trong khi bài báo ghi 1e-3?",
     "Do loss biên = 0, trọng số BatchNorm của đầu biên không nhận gradient, chỉ bị co bởi weight decay AdamW theo công "
     "thức xác định. Mô phỏng float32 từng bước khớp đúng bit với checkpoint của tác giả chỉ khi lr = 1e-4 (dừng ở epoch "
     "37); kiểm chứng lại trên checkpoint tự train đã biết số epoch."),
    ("Không dùng batch 16 thật có làm sai kết quả?",
     "Tích lũy gradient cho cùng gradient, chỉ BatchNorm thấy ít ảnh hơn. E0-IN vẫn tái lập được; mọi so sánh nội bộ "
     "dùng cùng micro-batch để công bằng."),
    ("BRRC có phải thuật toán mới không?",
     "Không. Tversky và giảm trọng số biên đều có tiền lệ. Đóng góp là nghiên cứu thực nghiệm có kiểm soát trên giao "
     "thức công khai với test vẽ tay và ước lượng nhiễu seed."),
    ("Vì sao recall không tăng như kỳ vọng?",
     "Kết quả cho thấy cơ chế là tăng precision (đặc biệt AIFM). Giả thuyết: Tversky theo ảnh và validation nhãn SAM "
     "thiên về mô hình dè dặt. Chúng tôi báo cáo đúng như vậy, không điều chỉnh giả thuyết sau khi xem kết quả."),
    ("Chọn ngưỡng có phải 'tối ưu trên test' không?",
     "Không. Ngưỡng chọn hoàn toàn trên validation theo quy tắc đăng ký trước; test chấm một lần. Tuy nhiên tập test đã "
     "được xem ở vòng 1 nên chúng tôi ghi rõ đây là đánh giá dùng lại."),
    ("p = 0,005 với n = 3 có đáng tin?",
     "Lực kiểm định thấp và giả định phân phối khó kiểm tra với n = 3; p là bằng chứng bổ trợ. Điều đáng tin hơn: cả 3 "
     "seed BRRC (0,619–0,630) đều cao hơn cả 3 seed mốc (0,594–0,599) ở ngưỡng đã hiệu chỉnh."),
    ("Mô hình còn chạy real-time không?",
     "BRRC dùng đúng mạng PIDNet-S (7,72M tham số): 61 ms/ảnh 1 080×1 920 trên RTX 3050 laptop với PyTorch fp32; bài báo "
     "đạt 25,9 FPS trên Jetson Orin NX với TensorRT."),
    ("Vì sao so sánh với SegFormer/Mask2Former có công bằng?",
     "Cùng dữ liệu, cùng test, cùng bộ chấm; nhưng chúng theo công thức 512 px của MultiNatSmoke và 1 seed. Hiệu chỉnh "
     "ngưỡng cho thấy ngưỡng 0,5 bất lợi cho chúng — đã báo cáo cả hai."),
    ("Có rò rỉ dữ liệu test không?",
     "Không dùng test trong huấn luyện/chọn mô hình; test chỉ băm SHA-256 trước khi chấm; mỗi khóa chấm một lần; sự cố "
     "khóa VOID xảy ra trước khi đọc dữ liệu test."),
    ("Vì sao bỏ DSA?",
     "DSA không có code gốc; bản tự cài lại có hai tham số phải giả định. Kết quả vẫn được giữ trong báo cáo (0,594)."),
    ("Bước tiếp theo hợp lý nhất?",
     "Tạo tập test vẽ tay mới để đánh giá độc lập; thử model soup và hậu xử lý (rẻ); sau đó Hybrid KD với thầy FoSp "
     "huấn luyện chéo."),
]
for q, a in qa:
    P(q, bold_prefix="Hỏi: ")
    P(a, bold_prefix="Đáp: ", align="justify")

H("Phụ lục B. Nhật ký vận hành và sự cố")
T("Sự cố chính và cách xử lý",
  ["Sự cố", "Xử lý"],
  [["Lần train đầu sập do hết bộ nhớ ảo Windows (lỗi 1455) khi dùng nhiều luồng đọc ảnh", "Giảm luồng; thêm resume từ trạng thái đầy đủ"],
   ["GPU treo, máy khởi động lại (E0-IN epoch 27)", "Resume từ checkpoint"],
   ["Lỗi đường dẫn khi chấm test lần đầu", "Hủy khóa (VOID) trước khi đọc dữ liệu test; tạo khóa v2"],
   ["SegFormer hết bộ nhớ ở micro-batch 8 và 4", "Micro-batch 2"],
   ["FoSp: không tương thích mmcv/yapf, plugin biên dịch lại liên tục (GPU 4%), thiếu hàm chấm SmokeSeg", "mmcv 1.6.2, vá môi trường không đổi phép tính, dựng lại hàm chấm"],
   ["FoSp chạy lại từ đầu thay vì tiếp tục (cờ auto-resume bị ghi đè)", "Truyền cờ --auto-resume chính thức; dừng kịp trước khi ghi đè"],
   ["Hàng đợi coi tắt máy là lỗi", "Phân biệt mã thoát tắt máy (0x40010004) với lỗi"],
   ["Hàng đợi lưu nhầm 4 file FoSp (~760 MB) vào git", "Bỏ theo dõi trong git, giữ file trên đĩa"],
   ["Mất phần epoch khi tắt máy trước lúc lưu", "Script dừng an toàn đợi checkpoint; dừng ngay nếu vừa lưu < 3 phút"]],
  widths=[8.6, 8.0], size=9)

H("Phụ lục C. Dòng thời gian")
T("Các mốc chính (năm 2026)",
  ["Ngày", "Công việc"],
  [["11/10", "Tải code và dữ liệu, kiểm tra 4 392 file, khóa giao thức v1, bắt đầu train E0"],
   ["12/10", "Pháp y (lr, ImageNet, loss biên); chấm test Giai đoạn 1 (sự cố VOID → khóa v2)"],
   ["17/10", "E0-IN đạt 0,608; đọc phụ lục bài báo; chọn 5 phương pháp, giới hạn 5 GB"],
   ["18/10", "Đăng ký trước BRRC; SegFormer-B2 (0,485)"],
   ["20/10", "DSA (0,594)"],
   ["19–23/10", "BRRC E1a, E1b, E2a, E2b; tăng tốc validation (22/10)"],
   ["24/10", "Mask2Former (0,571); đẩy GitHub"],
   ["25/10", "FoSp (0,613); bắt đầu E3"],
   ["26–30/10", "E3 và các seed; chấm test cuối FINAL_BRRC (30/10)"],
   ["30/10", "Báo cáo cuối, demo, bản đóng gói; hủy FoSp-SmokeSeg; loại DSA khỏi so sánh chính"],
   ["31/10", "Thẩm định Hybrid KD; hiệu chỉnh ngưỡng (BRRC 0,624 vs 0,597, p = 0,005)"],
   ["01/11", "Tổng hợp và báo cáo Word"]],
  widths=[2.4, 14.2], size=9.5)

H("Phụ lục D. Thuật ngữ")
T("Giải thích thuật ngữ",
  ["Thuật ngữ", "Giải thích"],
  [["Phân đoạn (segmentation)", "Phân loại từng điểm ảnh là khói hay nền"],
   ["Mask", "Ảnh đen-trắng: trắng = khói, đen = nền"],
   ["Nhãn giả (pseudo-label)", "Đáp án do máy (SAM) tạo thay người, có sai số"],
   ["Train / validation / test", "Tập để học / để chọn mô hình / để đánh giá cuối (chỉ mở một lần)"],
   ["Epoch, batch", "Một lượt học toàn bộ dữ liệu; số ảnh mỗi lần cập nhật"],
   ["Checkpoint", "Bản lưu trọng số mô hình tại một thời điểm"],
   ["Seed", "Hạt giống ngẫu nhiên; đổi seed để đo dao động"],
   ["IoU, mIoU", "Độ trùng vùng dự đoán với vùng thật; trung bình trên các ảnh"],
   ["Precision, recall, F1", "Ít báo nhầm; ít bỏ sót; trung hòa hai chỉ số"],
   ["Ngưỡng (threshold)", "Mức xác suất tối thiểu để tô là khói"],
   ["Ablation", "Bật/tắt từng thành phần để biết thành phần nào có ích"],
   ["Đăng ký trước", "Viết quy tắc trước khi làm thí nghiệm"],
   ["SHA-256", "Dấu vân tay của file; đổi một byte là khác hoàn toàn"],
   ["Knowledge distillation", "Mô hình lớn dạy mô hình nhỏ bằng xác suất mềm"]],
  widths=[4.6, 12.0], size=9.5)

doc.save(OUT)
print("saved", OUT)
