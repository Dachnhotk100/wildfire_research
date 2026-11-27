"""Hybrid PIDNet-S context branch: replace the CNN "I" (context) branch with a pretrained MiT-B1
(SegFormer encoder, Xie et al., NeurIPS 2021) Mix-Transformer run on a half-resolution copy of the input.

Why this is architecturally consistent (verified against the official PIDNet source,
github.com/XuJiacong/PIDNet @ models/pidnet.py, and against the real HF `SegformerModel` at the
hidden_sizes used by `nvidia/mit-b1`):

  PIDNet-S (planes=32) forward() has a SHARED STEM (conv1 -> layer1 -> layer2, stride 8) whose output
  feeds all three branches. From there:
    - P (detail) branch:  layer3_ -> pag3 -> layer4_ -> pag4 -> layer5_                  (kept, unchanged)
    - D (boundary) branch: layer3_d -> diff3 -> layer4_d -> diff4 -> layer5_d             (kept, unchanged)
    - I (context) branch: layer3 (1/16, 128ch) -> layer4 (1/32, 256ch) -> layer5 (1/64) -> spp (PAPPM, 128ch)
  pag3/diff3 consume the I-branch's layer3 output (128 = planes*4 channels, 1/16 resolution).
  pag4/diff4 consume the I-branch's layer4 output (256 = planes*8 channels, 1/32 resolution).
  The final fusion (dfm / Light_Bag) consumes spp(layer5(x)) (128 = planes*4 channels, interpolated to 1/8).

  A MiT-B1 encoder fed a 0.5x-downsampled copy of the same input produces 4 hierarchical stages at
  1/4, 1/8, 1/16, 1/32 *of the half-res input* = 1/8, 1/16, 1/32, 1/64 *of the original resolution*, with
  channel widths [64, 128, 320, 512] (verified against `transformers.SegformerModel`, which already returns
  `hidden_states` as spatial [B, C, H, W] maps, not flattened token sequences). That means:
    - MiT stage index 1 (128ch, 1/16 of original) is a DIRECT channel match for I-branch's layer3 tap.
    - MiT stage index 3 (512ch, 1/64 of original) is a DIRECT channel match for `spp`'s expected input
      (PAPPM is built as `PAPPM(planes * 16, ...)` = PAPPM(512, ...) for PIDNet-S) -> `spp` itself is
      REUSED unchanged.
    - MiT stage index 2 (320ch, 1/32 of original) needs a 1x1 conv projection to 256ch (= planes*8) to
      match I-branch's layer4 tap; this projection is the only new learned module besides the encoder.

  Net effect: `layer3`, `layer4`, `layer5` of the original I-branch are discarded (their job is taken over
  by MiT-B1); `spp` (PAPPM) is kept and reused on MiT's deepest stage.

Differential learning rate: `differential_param_groups` splits the hybrid model's parameters into a
"pidnet" group (stem + P + D branches + spp + fusion + heads) and a "mit" group (the MiT-B1 encoder +
the 320->256 projection), so the training script can use a smaller LR (with warmup) for the pretrained
transformer, which is sensitive to large early-training gradients when combined with Tversky loss.
"""
import torch
import torch.nn as nn
import torch.nn.functional as F

MIT_HIDDEN_SIZES = {
    "nvidia/mit-b0": (32, 64, 160, 256),
    "nvidia/mit-b1": (64, 128, 320, 512),
    "nvidia/mit-b2": (64, 128, 320, 512),
    "nvidia/mit-b3": (64, 128, 320, 512),
    "nvidia/mit-b4": (64, 128, 320, 512),
    "nvidia/mit-b5": (64, 128, 320, 512),
}
# depths per variant (SegFormer, Xie et al. 2021, Table 1); everything else (patch_sizes, strides,
# num_attention_heads, sr_ratios, mlp_ratios) is identical across variants and hard-coded below.
MIT_DEPTHS = {
    "nvidia/mit-b0": (2, 2, 2, 2), "nvidia/mit-b1": (2, 2, 2, 2), "nvidia/mit-b2": (3, 4, 6, 3),
    "nvidia/mit-b3": (3, 4, 18, 3), "nvidia/mit-b4": (3, 8, 27, 3), "nvidia/mit-b5": (3, 6, 40, 3),
}


def _offline_config(variant):
    """Build a `SegformerConfig` for `variant` without any network access (no `.from_pretrained`), for
    `pretrained=False` runs (fast shape/unit tests, or deliberately-untrained ablations)."""
    from transformers import SegformerConfig
    return SegformerConfig(
        num_channels=3, num_encoder_blocks=4, depths=list(MIT_DEPTHS[variant]), sr_ratios=[8, 4, 2, 1],
        hidden_sizes=list(MIT_HIDDEN_SIZES[variant]), patch_sizes=[7, 3, 3, 3], strides=[4, 2, 2, 2],
        num_attention_heads=[1, 2, 5, 8], mlp_ratios=[4, 4, 4, 4])


class MiTEncoder(nn.Module):
    """Wraps a HuggingFace `SegformerModel` (encoder-only) and returns the 3 hierarchical feature maps
    needed by the hybrid I-branch: (stage1 @ 1/16 of full-res, stage2 @ 1/32, stage3 @ 1/64),
    given a full-resolution image (the 0.5x downsampling happens inside `forward`)."""

    def __init__(self, variant="nvidia/mit-b1", pretrained=True, downsample=0.5):
        super().__init__()
        if variant not in MIT_HIDDEN_SIZES:
            raise ValueError(f"unknown MiT variant {variant!r}; add its hidden_sizes to MIT_HIDDEN_SIZES")
        from transformers import SegformerModel
        if pretrained:
            self.backbone = SegformerModel.from_pretrained(variant)  # downloads ImageNet-1k weights (HF hub)
        else:
            self.backbone = SegformerModel(_offline_config(variant))  # random init, no network needed
        self.downsample = downsample
        self.hidden_sizes = MIT_HIDDEN_SIZES[variant]

    def forward(self, x):
        if self.downsample != 1.0:
            x = F.interpolate(x, scale_factor=self.downsample, mode="bilinear", align_corners=False)
        out = self.backbone(pixel_values=x, output_hidden_states=True)
        h = out.hidden_states  # 4 spatial maps [B,C,H,W], already reshaped by HF (not flattened tokens)
        return h[1], h[2], h[3]  # 1/16, 1/32, 1/64 of the ORIGINAL (pre-downsample) resolution


class PIDNetMiTHybrid(nn.Module):
    """PIDNet-S with the CNN context (I) branch replaced by `MiTEncoder`. Built by composition around an
    already-constructed `PIDNet` instance (`base`): P/D branches, the shared stem, `spp` and the final
    fusion/heads are reused verbatim; `base.layer3/4/5` (the discarded CNN I-branch) are deleted."""

    def __init__(self, base, mit_variant="nvidia/mit-b1", mit_pretrained=True):
        super().__init__()
        self.augment = base.augment
        self.conv1, self.layer1, self.layer2, self.relu = base.conv1, base.layer1, base.layer2, base.relu
        self.layer3_, self.pag3, self.compression3 = base.layer3_, base.pag3, base.compression3
        self.layer4_, self.pag4, self.compression4 = base.layer4_, base.pag4, base.compression4
        self.layer5_ = base.layer5_
        self.layer3_d, self.diff3 = base.layer3_d, base.diff3
        self.layer4_d, self.diff4 = base.layer4_d, base.diff4
        self.layer5_d = base.layer5_d
        self.spp, self.dfm, self.final_layer = base.spp, base.dfm, base.final_layer
        if self.augment:
            self.seghead_p, self.seghead_d = base.seghead_p, base.seghead_d
        # discarded CNN I-branch (replaced by mit_encoder); drop the reference so it is not kept as a
        # dead (non-trained, never-called) submodule under this object -- `base` itself may still hold it.
        del base.layer3, base.layer4, base.layer5

        self.mit_encoder = MiTEncoder(mit_variant, pretrained=mit_pretrained)
        hs = self.mit_encoder.hidden_sizes
        planes4, planes8 = self.compression3[0].in_channels, self.compression4[0].in_channels
        assert hs[1] == planes4, (
            f"MiT stage1 channels ({hs[1]}) must equal the I-branch layer3 tap ({planes4}); "
            f"this hybrid is only wired up for planes=32 (PIDNet-S) with a MiT variant whose "
            f"hidden_sizes[1] == 128. Pick a different MiT variant or extend the projections below.")
        self.proj32 = nn.Sequential(
            nn.Conv2d(hs[2], planes8, kernel_size=1, bias=False),
            nn.BatchNorm2d(planes8, momentum=0.1),
            nn.ReLU(inplace=True),
        ) if hs[2] != planes8 else nn.Identity()
        # PAPPM/DAPPM's expected input channels are fixed at construction time (planes*16 = `inplanes`,
        # readable off `scale0[0]` = BatchNorm(inplanes) in both implementations, see
        # github.com/XuJiacong/PIDNet models/model_utils.py). MiT's deepest stage (hs[3]) must match it
        # exactly, or `spp` must be rebuilt for the new channel count -- fail loudly instead of silently
        # feeding it the wrong number of channels.
        spp_in = self.spp.scale0[0].num_features
        assert hs[3] == spp_in, (
            f"MiT stage3 channels ({hs[3]}) != `spp` input channels ({spp_in}, = planes*16). Use a MiT "
            f"variant with hidden_sizes[3] == {spp_in}, or rebuild `spp` for this channel count.")

    def forward(self, x):
        h, w = x.shape[-2:]
        height_output, width_output = h // 8, w // 8

        stem = self.conv1(x)
        stem = self.layer1(stem)
        stem = self.relu(self.layer2(self.relu(stem)))
        x_ = self.layer3_(stem)
        x_d = self.layer3_d(stem)

        f16, f32, f64 = self.mit_encoder(x)
        f32 = self.proj32(f32)

        x_ = self.pag3(x_, self.compression3(f16))
        x_d = x_d + F.interpolate(self.diff3(f16), size=[height_output, width_output],
                                  mode="bilinear", align_corners=False)
        if self.augment:
            temp_p = x_

        x_ = self.layer4_(self.relu(x_))
        x_d = self.layer4_d(self.relu(x_d))
        x_ = self.pag4(x_, self.compression4(f32))
        x_d = x_d + F.interpolate(self.diff4(f32), size=[height_output, width_output],
                                  mode="bilinear", align_corners=False)
        if self.augment:
            temp_d = x_d

        x_ = self.layer5_(self.relu(x_))
        x_d = self.layer5_d(self.relu(x_d))
        ctx = F.interpolate(self.spp(f64), size=[height_output, width_output],
                            mode="bilinear", align_corners=False)
        x_ = self.final_layer(self.dfm(x_, ctx, x_d))

        if self.augment:
            return [self.seghead_p(temp_p), x_, self.seghead_d(temp_d)]
        return x_


def build_hybrid_model(cfg, mit_variant="nvidia/mit-b1", mit_pretrained=True, imagenet_init=""):
    """Build a `PIDNetMiTHybrid`. `cfg` is the same `pidnet_utils.configs.config` object `train_repro.py`
    passes to `get_seg_model` (so `cfg.MODEL.NAME` must already be set, e.g. "pidnet_s"). `imagenet_init`,
    if given, is applied to the base PIDNet BEFORE the I-branch is discarded (it only affects the P/D
    branches and the shared stem; the I-branch's ImageNet weights, if any, are simply dropped)."""
    from models.pidnet import get_seg_model  # third_party, on sys.path like train_repro.py
    base = get_seg_model(cfg=cfg, imgnet_pretrained=True)
    if imagenet_init:
        sd = torch.load(imagenet_init, map_location="cpu")
        own = base.state_dict()
        bad = [k for k in sd if k not in own or own[k].shape != sd[k].shape]
        assert not bad, bad[:5]
        base.load_state_dict(sd, strict=False)
        print(f"ImageNet init (hybrid, P/D branches + stem only): loaded {len(sd)} / {len(own)} tensors "
              f"from {imagenet_init}", flush=True)
    return PIDNetMiTHybrid(base, mit_variant=mit_variant, mit_pretrained=mit_pretrained)


def differential_param_groups(module, lr_pidnet, lr_mit, weight_decay=None):
    """Split `module`'s parameters into a 'mit' group (the MiT-B1 encoder + its projection conv) and a
    'pidnet' group (everything else), for `torch.optim.AdamW(differential_param_groups(...))`. Works on
    `module` being the hybrid model itself, or a wrapper (e.g. `FullModel`/`BRRCFullModel`) around it --
    the filter matches on the substring 'mit_encoder.' or 'proj32.' anywhere in the parameter's dotted name."""
    mit_params, pidnet_params = [], []
    for name, p in module.named_parameters():
        if not p.requires_grad:
            continue
        (mit_params if (".mit_encoder." in f".{name}." or ".proj32." in f".{name}.") else pidnet_params).append(p)
    assert mit_params, "no MiT-encoder parameters found -- is `module` really a PIDNetMiTHybrid (wrapper)?"
    groups = [{"params": pidnet_params, "lr": lr_pidnet}, {"params": mit_params, "lr": lr_mit, "name": "mit"}]
    if weight_decay is not None:
        for g in groups:
            g["weight_decay"] = weight_decay
    return groups


def set_mit_warmup_lr(optim, epoch, lr_mit, warmup_epochs):
    """Linear warmup (epoch 0 -> lr_mit/warmup_epochs, ..., epoch >= warmup_epochs-1 -> lr_mit) for the
    'mit' param group created by `differential_param_groups`. No-op if `warmup_epochs <= 0`. Call once per
    epoch, before the training batches of that epoch."""
    if warmup_epochs <= 0:
        return
    scale = min(1.0, (epoch + 1) / warmup_epochs)
    for g in optim.param_groups:
        if g.get("name") == "mit":
            g["lr"] = lr_mit * scale
