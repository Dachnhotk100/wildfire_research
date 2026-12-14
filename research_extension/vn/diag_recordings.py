"""Count WSDataset train smoke frames / segments per source recording (rec_of in build_vnb.py)."""
import sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_vnb import rec_of, strip_seg, nonempty  # noqa: E402
ws = next(p for p in Path(sys.argv[1]).rglob("classification") if p.is_dir()).parent
segs = defaultdict(set); frames = Counter()
for d in sorted((ws / "classification" / "train" / "smoke").iterdir()):
    for f in d.iterdir():
        r = rec_of(f.stem); segs[r].add(d.name); frames[r] += nonempty(ws / "train" / "labels" / f"{f.stem}.txt")
for r, n in frames.most_common():
    print(f"{n:6d} frames {len(segs[r]):3d} segs  {r}")
test = Counter(rec_of(strip_seg(p.stem)) for p in (ws / "test" / "images").iterdir())
print("TEST recordings:", dict(test.most_common(30)))
