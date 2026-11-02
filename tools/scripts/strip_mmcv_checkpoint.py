"""Write a weights-only copy of an mmcv checkpoint (drops the optimizer state; keeps state_dict and meta).
Model outputs are identical; only resuming training from the copy is impossible.
    python strip_mmcv_checkpoint.py SRC DST"""
import hashlib
import sys

import torch

src, dst = sys.argv[1], sys.argv[2]
ck = torch.load(src, map_location="cpu")
out = {"state_dict": ck["state_dict"], "meta": dict(ck.get("meta", {}), stripped_from=src)}
torch.save(out, dst)
back = torch.load(dst, map_location="cpu")["state_dict"]
assert back.keys() == ck["state_dict"].keys() and all(torch.equal(back[k], ck["state_dict"][k]) for k in back)
print("ok", dst, hashlib.sha256(open(dst, "rb").read()).hexdigest())
