"""Do dong thuan giua hai nguoi ve mask (bo test Viet Nam).

Chay tren may 3050 (moi truong Labelme):
  C:\\Users\\MIN\\vn_test\\env\\Scripts\\python D:\\wildfire_vn_test\\annotator_agreement.py ^
      --a D:\\wildfire_vn_test\\json --b D:\\wildfire_vn_test\\nguoi_ve_B\\json

Moi anh: mask = hop cac polygon nhan `smoke` (giong json2mask.py). Anh khong co json hoac khong co polygon = mask rong.
Bao cao:
  * so anh ca hai cung de trong / cung co khoi / bat dong (mot nguoi ve, nguoi kia de trong);
  * IoU va Dice giua hai nguoi tren cac anh ca hai cung co khoi (chi so chinh), trung binh theo anh;
  * IoU trung binh theo chuoi video (10 chuoi);
Ghi ket qua: <thu muc goc>/outputs/annotator_agreement.csv va .json (khong sua mask da khoa).
"""
import argparse
import csv
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def mask_from_json(jpath, w, h):
    m = Image.new("L", (w, h), 0)
    if jpath.exists():
        j = json.loads(jpath.read_text(encoding="utf-8"))
        d = ImageDraw.Draw(m)
        for s in j.get("shapes", []):
            if s.get("label") == "smoke" and s.get("shape_type", "polygon") == "polygon" and len(s["points"]) >= 3:
                d.polygon([tuple(p) for p in s["points"]], fill=255)
    return np.array(m) > 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True, help="thu muc json cua nguoi ve A")
    ap.add_argument("--b", required=True, help="thu muc json cua nguoi ve B")
    ap.add_argument("--images", default=r"D:\wildfire_vn_test\images")
    ap.add_argument("--out", default=r"D:\wildfire_vn_test\outputs\annotator_agreement")
    a = ap.parse_args()
    imgs = sorted(p for p in Path(a.images).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    rows = []
    for ip in imgs:
        w, h = Image.open(ip).size
        ma = mask_from_json(Path(a.a) / f"{ip.stem}.json", w, h)
        mb = mask_from_json(Path(a.b) / f"{ip.stem}.json", w, h)
        inter, union = np.logical_and(ma, mb).sum(), np.logical_or(ma, mb).sum()
        both = ma.any() and mb.any()
        rows.append({"image": ip.name, "sequence": re.match(r"^(smoke_\d+)", ip.stem).group(1),
                     "A_has_smoke": int(ma.any()), "B_has_smoke": int(mb.any()),
                     "iou": round(inter / union, 4) if both else "",
                     "dice": round(2 * inter / (ma.sum() + mb.sum()), 4) if both else "",
                     "A_area_frac": round(float(ma.mean()), 5), "B_area_frac": round(float(mb.mean()), 5)})
    both = [r for r in rows if r["iou"] != ""]
    summary = {"n_images": len(rows),
               "both_smoke": len(both),
               "both_empty": sum(1 for r in rows if not r["A_has_smoke"] and not r["B_has_smoke"]),
               "disagree_empty": [r["image"] for r in rows if r["A_has_smoke"] != r["B_has_smoke"]],
               "mean_iou_both_smoke": round(float(np.mean([r["iou"] for r in both])), 4) if both else None,
               "median_iou_both_smoke": round(float(np.median([r["iou"] for r in both])), 4) if both else None,
               "mean_dice_both_smoke": round(float(np.mean([r["dice"] for r in both])), 4) if both else None,
               "mean_iou_by_sequence": {}}
    for seq in sorted({r["sequence"] for r in rows}):
        v = [r["iou"] for r in both if r["sequence"] == seq]
        summary["mean_iou_by_sequence"][seq] = round(float(np.mean(v)), 4) if v else None
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out.with_suffix(".csv"), "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    out.with_suffix(".json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
