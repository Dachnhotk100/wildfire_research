"""Checks for the PIDNet-S + MiT-B1 hybrid context branch (CPU, synthetic data, random-init MiT so this
runs with no network access):
1. Forward pass produces 3 outputs (aux-P, main, aux-D) at 1/8 resolution, like upstream PIDNet.
2. Every parameter receives a gradient (no silently-disconnected submodule after the I-branch swap).
3. `differential_param_groups` partitions every parameter into exactly one of {pidnet, mit}.
4. `set_mit_warmup_lr` linearly ramps the 'mit' group's LR and never touches the 'pidnet' group's LR.
5. Building with a MiT variant whose deepest-stage channel count does not match `spp`'s input channels
   fails loudly (AssertionError) instead of silently mis-wiring the context branch.
"""
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "third_party" / "wildfire-real-time-segmentation"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from models.pidnet import PIDNet  # noqa: E402
from pidnet_mit_hybrid import PIDNetMiTHybrid, differential_param_groups, set_mit_warmup_lr  # noqa: E402

torch.manual_seed(0)
base = PIDNet(m=2, n=3, num_classes=1, planes=32, ppm_planes=96, head_planes=128, augment=True)
hybrid = PIDNetMiTHybrid(base, mit_variant="nvidia/mit-b1", mit_pretrained=False)

x = torch.randn(2, 3, 128, 224)
hybrid.eval()
with torch.no_grad():
    outs = hybrid(x)
shapes_ok = all(tuple(o.shape) == (2, 1, 16, 28) for o in outs)
print(f"1. n outputs: {len(outs)} (expect 3) | shapes {[tuple(o.shape) for o in outs]} "
      f"(expect all (2,1,16,28) = input/8) | ok: {len(outs) == 3 and shapes_ok}")

hybrid.train()
outs = hybrid(x)
sum(o.float().mean() for o in outs).backward()
n_total = sum(1 for _ in hybrid.parameters())
n_grad = sum(1 for p in hybrid.parameters() if p.grad is not None)
print(f"2. params with grad: {n_grad}/{n_total} | ok: {n_grad == n_total}")

groups = differential_param_groups(hybrid, lr_pidnet=1e-4, lr_mit=5e-5)
names = {id(p) for g in groups for p in g["params"]}
n_params = sum(1 for _ in hybrid.parameters())
print(f"3. param groups: {[(g.get('name', 'pidnet'), len(g['params'])) for g in groups]} | "
      f"covers every param exactly once: {len(names) == n_params}")

optim = torch.optim.AdamW(groups, weight_decay=1e-2)
pidnet_lr0 = [g["lr"] for g in optim.param_groups if g.get("name") != "mit"][0]
set_mit_warmup_lr(optim, epoch=0, lr_mit=5e-5, warmup_epochs=4)
lr_e0 = [g["lr"] for g in optim.param_groups if g.get("name") == "mit"][0]
set_mit_warmup_lr(optim, epoch=3, lr_mit=5e-5, warmup_epochs=4)
lr_e3 = [g["lr"] for g in optim.param_groups if g.get("name") == "mit"][0]
pidnet_lr1 = [g["lr"] for g in optim.param_groups if g.get("name") != "mit"][0]
print(f"4. mit lr @ epoch0={lr_e0:.2e} (expect {5e-5/4:.2e}), @ epoch3={lr_e3:.2e} (expect {5e-5:.2e}) | "
      f"pidnet lr unchanged: {pidnet_lr0 == pidnet_lr1 == 1e-4}")

bad_variant_raised = False
try:
    PIDNetMiTHybrid(
        PIDNet(m=2, n=3, num_classes=1, planes=32, ppm_planes=96, head_planes=128, augment=True),
        mit_variant="nvidia/mit-b0", mit_pretrained=False)  # mit-b0 stage1=64ch != layer3 tap (128ch)
except AssertionError:
    bad_variant_raised = True
print(f"5. mismatched MiT variant raises AssertionError: {bad_variant_raised}")
