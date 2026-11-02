"""Verify data/protocol_P against data/manifests/protocol_P_manifest.csv (size + SHA-256 of every file).
File contents are hashed only; nothing is displayed or modified.  python verify_manifest.py [ROOT]"""
import csv
import hashlib
import sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
rows = list(csv.DictReader(open(root / "data" / "manifests" / "protocol_P_manifest.csv", encoding="utf-8")))
bad = []
for r in rows:
    p = root / "data" / "protocol_P" / r["subdir"] / r["split"] / r["file"]
    if not p.exists() or p.stat().st_size != int(r["bytes"]) or \
            hashlib.sha256(p.read_bytes()).hexdigest() != r["sha256"]:
        bad.append(str(p))
print(f"protocol_P: {len(rows) - len(bad)}/{len(rows)} files match the manifest")
for b in bad[:20]:
    print("  MISMATCH", b)
sys.exit(1 if bad else 0)
