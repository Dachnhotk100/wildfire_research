"""Unit tests for kd_student.py (CPU, synthetic tensors, no data, no upstream repo needed).

  python research_extension/kd/test_kd_student.py
"""
import sys
from pathlib import Path

import torch
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kd_student import KDFullModel, geodesic_reach, kd_target, region_weights, soft_tversky  # noqa: E402


class TinyNet(torch.nn.Module):
    """Three heads like PIDNet (aux P, main, boundary) at half resolution."""
    def __init__(self):
        super().__init__()
        self.c = torch.nn.Conv2d(3, 3, 3, padding=1)

    def forward(self, x):
        y = self.c(F.avg_pool2d(x, 2))
        return [y[:, 0:1], y[:, 1:2], y[:, 2:3]]


def upstream_loss(fm, x, y, bd):
    """Upstream FullModel loss written out (0.4*l0 + 20*l1 + 1*l2 + 1*l3)."""
    out = fm.model(x)
    out = [F.interpolate(o, size=x.shape[-2:], mode="bilinear", align_corners=True) for o in out]
    l0, l1 = fm.sem_loss(out[0], y), fm.sem_loss(out[1], y)
    lb = fm.bd_loss(out[-1], bd)
    filler = torch.zeros_like(y)
    bl = torch.where(torch.sigmoid(out[-1]) > 0.8, y, filler)
    bo = torch.where(torch.sigmoid(out[-1]) > 0.8, out[1], filler)
    return 0.4 * l0 + 20 * l1 + lb + fm.sem_loss(bo, bl)


def make(region="none", lam=0.0):
    torch.manual_seed(0)
    sem = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor([2.5]).view(1, 1, 1))
    bd = torch.nn.BCEWithLogitsLoss()
    return KDFullModel(TinyNet(), sem, bd, kd_lambda=lam, kd_region=region).train()


def batch():
    torch.manual_seed(1)
    x = torch.randn(2, 3, 32, 32)
    y = torch.zeros(2, 1, 32, 32)
    y[:, :, 10:16, 10:16] = 1
    bd = (torch.rand(2, 1, 32, 32) > 0.9).float()
    p_t = torch.zeros(2, 1, 32, 32)
    p_t[:, :, 8:18, 8:18] = 0.9                        # teacher: SAM blob + a ring around it
    p_t[:, :, 25:28, 25:28] = 0.9                      # isolated island
    box = torch.zeros(2, 1, 32, 32)
    box[:, :, 6:30, 6:30] = 1
    return x, y, bd, p_t, box


def test_target_finite():
    p = torch.tensor([0.0, 1.0, 0.5, 0.3]).view(1, 1, 2, 2)
    q = kd_target(p, torch.ones_like(p), tau=2.0)
    assert torch.isfinite(q).all() and (q > 0).all() and (q < 1).all()
    assert abs(float(q.flatten()[2]) - 0.5) < 1e-6
    q0 = kd_target(p, torch.zeros_like(p), tau=2.0)       # outside every box -> target near 0
    assert (q0 < 0.01).all()


def test_lambda0_equals_upstream():
    x, y, bd, p_t, box = batch()
    fm = make()
    loss, _, _, _ = fm(x, y, bd, kd=dict(p_t=p_t, box=box))
    ref = upstream_loss(fm, x, y, bd)
    assert torch.allclose(loss.squeeze(), ref, atol=1e-6), (float(loss), float(ref))
    g1 = torch.autograd.grad(loss.sum(), fm.model.c.weight)[0]
    g2 = torch.autograd.grad(upstream_loss(fm, x, y, bd), fm.model.c.weight)[0]
    assert torch.allclose(g1, g2, atol=1e-6)
    loss_nokd, _, _, _ = fm(x, y, bd, kd=None)
    assert torch.allclose(loss_nokd.squeeze(), ref, atol=1e-6)


def test_adjacency_rule():
    x, y, bd, p_t, box = batch()
    bce_w, kd_w, cand = region_weights(y, p_t, box, "adjacency")
    assert cand[0, 0, 9, 9] and cand[0, 0, 17, 12]            # ring touching the SAM blob: accepted
    assert not cand[0, 0, 26, 26]                              # island not connected to SAM smoke: rejected
    assert not cand[0, 0, 12, 12]                              # SAM smoke itself is not a candidate
    assert bce_w[0, 0, 9, 9] == 0 and bce_w[0, 0, 26, 26] == 1 and bce_w[0, 0, 12, 12] == 1
    y_empty = torch.zeros_like(y)                              # early smoke: SAM marks nothing in the box
    _, _, cand_e = region_weights(y_empty, p_t, box, "adjacency")
    assert cand_e[0, 0, 26, 26] and cand_e[0, 0, 12, 12]
    outside = torch.zeros_like(box)                            # never outside a box
    _, _, cand_o = region_weights(y_empty, p_t, outside, "adjacency")
    assert not cand_o.any()


def test_stability_rule():
    x, y, bd, p_t, box = batch()
    flip = p_t.clone()
    flip[:, :, 8:10, :] = 0.2                                  # unstable rows
    _, _, cand = region_weights(y, p_t, box, "stability", p_t_flip=flip)
    assert not cand[0, 0, 9, 12] and cand[0, 0, 17, 12] and cand[0, 0, 26, 26]


def test_sam_smoke_never_removed():
    x, y, bd, p_t, box = batch()
    p_low = p_t.clone()
    p_low[:, :, 10:16, 10:16] = 0.1                            # teacher says background on SAM smoke
    bce_w, kd_w, cand = region_weights(y, p_low, box, "adjacency")
    assert (kd_w[:, :, 10:16, 10:16] == 0).all() and (bce_w[:, :, 10:16, 10:16] == 1).all()


def test_kd_term_runs_and_is_finite():
    x, y, bd, p_t, box = batch()
    for region in ("none", "adjacency"):
        fm = make(region=region, lam=20.0)
        loss, _, _, _ = fm(x, y, bd, kd=dict(p_t=p_t, box=box))
        loss.sum().backward()
        assert torch.isfinite(loss).all() and "L_kd" in fm.last_terms
        assert all(torch.isfinite(p.grad).all() for p in fm.parameters())


def test_a5_tversky_zero_lambda_unchanged():
    """rc_lambda = 0 (every arm before A5) gives exactly the old loss."""
    x, y, bd, p_t, box = batch()
    fm = make(region="adjacency", lam=20.0)
    l_old, _, _, _ = fm(x, y, bd, kd=dict(p_t=p_t, box=box))
    fm.rc["lam"] = 0.0
    l_new, _, _, _ = fm(x, y, bd, kd=dict(p_t=p_t, box=box))
    assert torch.equal(l_old, l_new) and "tversky" not in fm.last_terms


def test_a5_tversky_matches_brrc_and_skips_candidates():
    torch.manual_seed(3)
    prob, lab = torch.rand(2, 1, 8, 8), (torch.rand(2, 1, 8, 8) > 0.6).float()
    a, b = 0.3, 0.7
    pp, yy = prob.flatten(1), lab.flatten(1)                  # brrc.soft_tversky written out
    tp, fp, fn = (pp * yy).sum(1), (pp * (1 - yy)).sum(1), ((1 - pp) * yy).sum(1)
    ref = (1 - (tp + 1) / (tp + a * fp + b * fn + 1)).mean()
    assert torch.allclose(soft_tversky(prob, lab, a, b), ref)
    w = torch.ones_like(prob)
    w[:, :, :4] = 0                                            # zero-weight pixels change nothing when altered
    p2 = prob.clone()
    p2[:, :, :4] = 1 - p2[:, :, :4]
    assert torch.allclose(soft_tversky(prob, lab, a, b, w), soft_tversky(p2, lab, a, b, w))


def test_a5_loss_runs_and_is_finite():
    x, y, bd, p_t, box = batch()
    torch.manual_seed(0)
    sem = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor([2.5]).view(1, 1, 1))
    fm = KDFullModel(TinyNet(), sem, torch.nn.BCEWithLogitsLoss(), kd_lambda=20.0, kd_region="adjacency",
                     rc_lambda=5.0).train()
    loss, _, _, _ = fm(x, y, bd, kd=dict(p_t=p_t, box=box))
    loss.sum().backward()
    assert torch.isfinite(loss).all() and "tversky" in fm.last_terms and "L_kd" in fm.last_terms
    assert all(torch.isfinite(q.grad).all() for q in fm.parameters())


def test_geodesic_limit():
    seed = torch.zeros(1, 1, 1, 20, dtype=torch.bool)
    seed[..., 0] = True
    allowed = torch.ones_like(seed)
    r = geodesic_reach(seed, allowed, iters=5)
    assert r[..., 5] and not r[..., 6]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} tests passed")
