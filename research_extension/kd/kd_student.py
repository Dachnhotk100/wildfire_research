"""Student side of the SAM + FoSp -> PIDNet-S distillation study (ablation arms A2, A3, A4a, A4b).
Design: docs/kd_ab/05_PREREG_KD.md, Part B (fixed 2026-12-07, before any student run).

KDFullModel reproduces the upstream FullModel loss EXACTLY (0.4*l0 + 20*l1 + 1*l2 + 1*l3, BCE with pos_weight,
BAS threshold 0.8) and adds

    p~   = clamp(p_T * B, eps, 1 - eps)            (B = union of human boxes; arm A2 uses B = 1 everywhere)
    q    = sigmoid(logit(p~) / tau)
    L_KD = sum_px w * BCE(sigmoid(z / tau), q) / sum_px w        (z = main-head logits)
    L    = L_WACV(relaxed) + lambda_KD * L_KD

Region rule (arms A4*), per pixel, T = [p_T > 0.5], S = SAM label, inB = inside a human box:
    S=1, T=1                  hard label kept,              KD weight 1
    S=0, T=0                  hard label kept,              KD weight 1
    S=0, T=1, inB, condition  CANDIDATE missed by SAM:     main BCE weight 0 (l0, l1), KD weight 1
    S=0, T=1, otherwise       hard label kept,              KD weight 1 (teacher target is ~0 outside boxes)
    S=1, T=0                  SAM label kept,               KD weight 0 (FoSp never removes SAM smoke)
  condition = "adjacency"  (A4b): the candidate pixel is geodesically connected to SAM smoke through candidate
                pixels within `adj_iters` 3x3 steps; if SAM marks (almost) nothing inside the boxes of the
                image (< `adj_empty_frac` of box area), every candidate in the boxes qualifies (early smoke
                without a dense core)
  condition = "stability"  (A4a): |p_T - p_T_flip| < `stab_delta` and both on the same side of 0.5, where
                p_T_flip is the teacher map of the horizontally flipped image, flipped back (extra channel)
With lambda_KD = 0 and region = "none" the loss and its gradients equal the upstream FullModel (unit-tested).

Arm A5 (amendment 12/12/2026, exploratory): A4b + the BRRC soft-Tversky term of Stage 2
    L += rc_lambda * mean_i [1 - (TP+1)/(TP + alpha*FP + beta*FN + 1)]     (main head, SAM labels)
where the sums skip the A4b candidate pixels (main-BCE weight 0), so the Tversky term never penalises the
SAM-missed smoke the teacher adds. rc_lambda = 0 (default) leaves every earlier arm unchanged (unit-tested).
"""
import torch
import torch.nn.functional as F

try:
    from pidnet_utils.utils import FullModel  # upstream (read-only)
except ImportError:  # unit tests without the upstream repo
    class FullModel(torch.nn.Module):
        def __init__(self, model, sem_loss, bd_loss):
            super().__init__()
            self.model, self.sem_loss, self.bd_loss = model, sem_loss, bd_loss

        def iou(self, preds, target):
            p, t = preds > 0.5, target > 0.5
            return (p & t).sum().float() / (p | t).sum().clamp(min=1).float()

REGIONS = ("none", "adjacency", "stability")


def soft_tversky(prob, labels, alpha=0.3, beta=0.7, weight=None):
    """Soft Tversky loss per image, averaged; pixels with weight 0 are left out of TP/FP/FN.
    With weight=None it equals research_extension/methods/brrc.py::soft_tversky."""
    p, y = prob.flatten(1), labels.flatten(1)
    w = torch.ones_like(p) if weight is None else weight.flatten(1)
    tp = (w * p * y).sum(1)
    fp = (w * p * (1 - y)).sum(1)
    fn = (w * (1 - p) * y).sum(1)
    return (1 - (tp + 1) / (tp + alpha * fp + beta * fn + 1)).mean()


def logit(p):
    return torch.log(p) - torch.log1p(-p)


@torch.no_grad()
def kd_target(p_t, box, tau, eps=1e-4, use_box=True):
    """p_t, box: [B,1,H,W] in [0,1]. Returns q in (0,1), finite for p_t in {0,1}."""
    p = p_t * box if use_box else p_t
    p = p.clamp(eps, 1 - eps)
    return torch.sigmoid(logit(p) / tau)


@torch.no_grad()
def geodesic_reach(seed, allowed, iters):
    """Pixels of `allowed` reachable from `seed` by <= iters 3x3 dilation steps staying inside seed|allowed."""
    cur = seed.float()
    mask = (seed | allowed).float()
    for _ in range(iters):
        nxt = F.max_pool2d(cur, 3, stride=1, padding=1) * mask
        if torch.equal(nxt, cur):
            break
        cur = nxt
    return (cur > 0) & allowed


@torch.no_grad()
def region_weights(sam, p_t, box, region, p_t_flip=None, thr=0.5, adj_iters=64, adj_empty_frac=0.01,
                   stab_delta=0.1):
    """Returns (bce_w, kd_w, cand): [B,1,H,W] float weights for the main BCE terms and the KD term, and the
    boolean candidate mask (SAM-missed smoke accepted from the teacher)."""
    s = sam > 0.5
    t = p_t > thr
    inb = box > 0.5
    ones = torch.ones_like(p_t)
    if region == "none":
        return ones, ones, torch.zeros_like(s)
    raw = (~s) & t & inb
    if region == "adjacency":
        cand = geodesic_reach(s, raw, adj_iters)
        box_area = inb.flatten(1).sum(1).float()
        sam_in_box = (s & inb).flatten(1).sum(1).float()
        empty = (box_area > 0) & (sam_in_box < adj_empty_frac * box_area)
        cand = torch.where(empty.view(-1, 1, 1, 1), raw, cand)
    elif region == "stability":
        if p_t_flip is None:
            raise ValueError("region 'stability' needs the flipped-image teacher map")
        stable = ((p_t - p_t_flip).abs() < stab_delta) & ((p_t_flip > thr) == t)
        cand = raw & stable
    else:
        raise ValueError(region)
    bce_w = torch.where(cand, torch.zeros_like(p_t), ones)
    kd_w = torch.where(s & ~t, torch.zeros_like(p_t), ones)
    return bce_w, kd_w, cand


class KDFullModel(FullModel):
    def __init__(self, model, sem_loss, bd_loss, kd_lambda=0.0, kd_tau=2.0, kd_eps=1e-4, kd_box=True,
                 kd_region="none", adj_iters=64, adj_empty_frac=0.01, stab_delta=0.1,
                 rc_lambda=0.0, rc_alpha=0.3, rc_beta=0.7):
        super().__init__(model, sem_loss, bd_loss)
        assert kd_region in REGIONS, kd_region
        self.rc = dict(lam=rc_lambda, alpha=rc_alpha, beta=rc_beta)
        self.kd = dict(lam=kd_lambda, tau=kd_tau, eps=kd_eps, box=kd_box, region=kd_region,
                       adj_iters=adj_iters, adj_empty_frac=adj_empty_frac, stab_delta=stab_delta)
        self.last_terms = {}

    def _bce(self, logits, labels, weight):
        if weight is None:
            return self.sem_loss(logits, labels)                     # upstream: mean over all pixels
        return F.binary_cross_entropy_with_logits(logits, labels, weight=weight, pos_weight=self.sem_loss.pos_weight,
                                                  reduction="sum") / weight.sum().clamp(min=1.0)

    def forward(self, inputs, labels=None, bd_gt=None, kd=None, plot_outputs=False, *args, **kwargs):
        """kd: None (plain upstream loss) or dict(p_t=[B,1,H,W], box=[B,1,H,W], p_t_flip=optional)."""
        outputs = self.model(inputs, *args, **kwargs)
        h, w = inputs.size(-2), inputs.size(-1)
        if outputs[0].size(2) != h or outputs[0].size(3) != w:
            outputs = [F.interpolate(o, size=(h, w), mode="bilinear", align_corners=True) for o in outputs]
        if plot_outputs:
            return outputs
        if len(torch.nonzero(labels)) < 1:
            acc = torch.Tensor([1])
        else:
            acc = self.iou(preds=torch.sigmoid(outputs[1]), target=labels)
        use_kd = self.training and kd is not None and (self.kd["lam"] > 0 or self.kd["region"] != "none")
        bce_w = kd_w = None
        if use_kd:
            bce_w, kd_w, cand = region_weights(labels, kd["p_t"], kd["box"], self.kd["region"], kd.get("p_t_flip"),
                                               adj_iters=self.kd["adj_iters"],
                                               adj_empty_frac=self.kd["adj_empty_frac"],
                                               stab_delta=self.kd["stab_delta"])
            if self.kd["region"] == "none":
                bce_w = None
            self.last_terms["cand_frac"] = float(cand.float().mean())
        loss_s0 = self._bce(outputs[0], labels, bce_w)
        loss_s = self._bce(outputs[1], labels, bce_w)
        loss_b = self.bd_loss(outputs[-1], bd_gt)
        filler = torch.zeros_like(labels)
        bd_label = torch.where(torch.sigmoid(outputs[-1]) > 0.8, labels, filler)
        bd_output = torch.where(torch.sigmoid(outputs[-1]) > 0.8, outputs[1], filler)
        loss_sb = self.sem_loss(bd_output, bd_label)
        loss = 0.4 * loss_s0 + 20 * loss_s + 1 * loss_b + 1 * loss_sb
        if use_kd and self.kd["lam"] > 0:
            tau = self.kd["tau"]
            q = kd_target(kd["p_t"], kd["box"], tau, self.kd["eps"], self.kd["box"])
            per_px = F.binary_cross_entropy_with_logits(outputs[1] / tau, q, reduction="none")
            l_kd = (kd_w * per_px).sum() / kd_w.sum().clamp(min=1.0)
            loss = loss + self.kd["lam"] * l_kd
            self.last_terms["L_kd"] = float(l_kd.detach())
            self.last_terms["L_s"] = float(loss_s.detach())
        if self.training and self.rc["lam"] > 0:                    # arm A5: + BRRC Tversky (candidates skipped)
            l_t = soft_tversky(torch.sigmoid(outputs[1]), labels, self.rc["alpha"], self.rc["beta"], bce_w)
            loss = loss + self.rc["lam"] * l_t
            self.last_terms["tversky"] = float(l_t.detach())
        return torch.unsqueeze(loss, 0), outputs[:-1], acc, [loss_s, loss_b]
