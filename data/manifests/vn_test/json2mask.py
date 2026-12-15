"""
Doi nhan Labelme (json) sang mask PNG nhi phan (0 / 255) va khoa SHA-256.

Chay:
  C:\\Users\\MIN\\vn_test\\env\\Scripts\\python D:\\wildfire_vn_test\\json2mask.py

Doc : D:\\wildfire_vn_test\\images (anh) va D:\\wildfire_vn_test\\json (nhan Labelme)
Ghi : D:\\wildfire_vn_test\\masks\\<ten_anh>.png va outputs\\mask_manifest.csv
Anh khong co file json hoac khong co polygon 'smoke' duoc coi la KHONG CO KHOI (mask den).
"""
import csv
import hashlib
import json
import os
import sys

from PIL import Image, ImageDraw

ROOT = r"D:\wildfire_vn_test"
IMG_DIR = os.path.join(ROOT, "images")
JSON_DIR = os.path.join(ROOT, "json")
MASK_DIR = os.path.join(ROOT, "masks")              # strict: chi nhan smoke
MASK_LEN_DIR = os.path.join(ROOT, "masks_lenient")  # lenient: smoke + smoke_faint
OUT_DIR = os.path.join(ROOT, "outputs")
LABEL = "smoke"            # khoi ro (mask chinh)
LABEL_FAINT = "smoke_faint" # khoi mo noi lien voi cot chinh (chi cho phan tich do nhay)
EXT = (".jpg", ".jpeg", ".png")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    os.makedirs(MASK_DIR, exist_ok=True)
    os.makedirs(MASK_LEN_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    names = sorted(n for n in os.listdir(IMG_DIR) if n.lower().endswith(EXT))
    if not names:
        sys.exit("Thu muc images dang trong.")
    rows, missing_json = [], []
    for n in names:
        stem = os.path.splitext(n)[0]
        with Image.open(os.path.join(IMG_DIR, n)) as im:
            w, h = im.size
        mask = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(mask)
        mask_len = Image.new("L", (w, h), 0)
        draw_len = ImageDraw.Draw(mask_len)
        n_faint = 0
        jp = os.path.join(JSON_DIR, stem + ".json")
        n_poly = 0
        if os.path.exists(jp):
            with open(jp, encoding="utf-8") as f:
                data = json.load(f)
            for s in data.get("shapes", []):
                if s.get("shape_type", "polygon") != "polygon":
                    continue
                pts = [tuple(p) for p in s["points"]]
                if len(pts) < 3:
                    continue
                if s.get("label") == LABEL:
                    draw.polygon(pts, fill=255)
                    draw_len.polygon(pts, fill=255)
                    n_poly += 1
                elif s.get("label") == LABEL_FAINT:
                    draw_len.polygon(pts, fill=255)
                    n_faint += 1
        else:
            missing_json.append(n)
        out = os.path.join(MASK_DIR, stem + ".png")
        mask.save(out)  # khong optimize
        mask_len.save(os.path.join(MASK_LEN_DIR, stem + ".png"))
        area = sum(1 for v in mask.getdata() if v) / float(w * h)
        rows.append({"image": n, "mask": os.path.relpath(out, ROOT), "width": w, "height": h,
                     "polygons": n_poly, "faint_polygons": n_faint, "smoke_area_frac": round(area, 6),
                     "has_json": os.path.exists(jp), "sha256_mask": sha256(out),
                     "sha256_mask_lenient": sha256(os.path.join(MASK_LEN_DIR, stem + ".png"))})
    man = os.path.join(OUT_DIR, "mask_manifest.csv")
    with open(man, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    print(f"Xong {len(rows)} mask. Bang: {man}")
    if missing_json:
        print(f"CHU Y: {len(missing_json)} anh chua co json (de den): " + ", ".join(missing_json[:10]))
    print("SHA-256 cua bang danh sach (ghi lai de khoa):", sha256(man))


if __name__ == "__main__":
    main()
