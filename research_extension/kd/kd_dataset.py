"""Training dataset for the KD students: the upstream WFSeg loader (datasets/segmentation_data.py @2382c295,
read-only) plus teacher channels that undergo EXACTLY the same geometric augmentation as the image.

Extra channels per training image (built at the image's native size, augmented, then resized to 1080x1920):
  p_t       FoSp out-of-fold probability map (data/teacher_maps/fosp_oof_K3/<stem>.png, uint8 = round(255 p))
  box       union of the human bounding boxes (labels/train/<stem>.xml|txt)
  p_t_flip  (optional, arm A4a) teacher map of the horizontally flipped image, flipped back
Returned as sample['kd'] = float tensor [K,1080,1920] in [0,1] (box rounded to {0,1}).

Upstream behaviour that is reproduced 1:1 for img / mask / boundary (same RNG calls in the same order):
  horizontal flip with np.random.random() > 0.5 (mask flipped only when it is not empty), then ONE augmentation
  drawn by np.random.choice(12 names) (uniform: the 'p' argument lands on 'replace' upstream; 'crop' is a no-op
  upstream because the dict key is 'random_crop'); geometric augmentations act on cat([mask, img]) (or on img alone
  when the mask is empty), the boundary map gets a separate call of the same transform; colour augmentations act on
  the image only. The teacher channels are always stacked with the image for geometric transforms (also when the
  SAM mask is empty) and are never touched by colour transforms. Erasing zeroes them where it zeroes the image.
TEST-SET LOCK: mode is fixed to 'train'.
"""
import os
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kd_common import box_union, boxes_for, source_of, stem_of  # noqa: E402

from datasets.segmentation_data import WFSeg  # noqa: E402  (upstream, read-only)
from torchvision.transforms import v2  # noqa: E402

AUGMENT_LIST = ['none', 'crop', 'vertical_flip', 'rotate', 'perspective', 'erasing', 'grayscale', 'gaussian_blur',
                'invert', 'sharpness_lower', 'sharpness_higher', 'color_jitter']
AUGMENT_P = [0.1] + np.repeat([0.9 / 15], 11).tolist()   # passed positionally as upstream (lands on 'replace')


class KDWFSeg(WFSeg):
    def __init__(self, root_dir, args, kd_maps_dir, flip_maps_dir=None):
        super().__init__(root_dir=root_dir, mode="train", boundary=True, include_id=False, args=args)
        assert self.mode == "train"
        self.root_dir = Path(root_dir)
        self.kd_maps_dir = Path(kd_maps_dir)
        self.flip_maps_dir = Path(flip_maps_dir) if flip_maps_dir else None
        missing = [n for n in self.img_list if not (self.kd_maps_dir / f"{stem_of(n)}.png").exists()]
        if missing:
            raise FileNotFoundError(f"{len(missing)} teacher maps missing in {kd_maps_dir}, e.g. {missing[:3]}")
        if self.flip_maps_dir:
            missing = [n for n in self.img_list if not (self.flip_maps_dir / f"{stem_of(n)}.png").exists()]
            if missing:
                raise FileNotFoundError(f"{len(missing)} flipped teacher maps missing in {flip_maps_dir}")

    def _aux(self, stem, w, h):
        """[K,h,w] uint8 at the native image size."""
        p = Image.open(self.kd_maps_dir / f"{stem}.png").convert("L").resize((w, h), Image.BILINEAR)
        src = source_of(stem)
        lab = self.root_dir / "labels" / "train" / (f"{stem}.xml" if src == "AIFM" else f"{stem}.txt")
        box = box_union(boxes_for(lab, src, w, h), h, w).astype(np.uint8) * 255
        chans = [np.array(p, dtype=np.uint8), box]
        if self.flip_maps_dir:
            pf = Image.open(self.flip_maps_dir / f"{stem}.png").convert("L").resize((w, h), Image.BILINEAR)
            chans.append(np.array(pf, dtype=np.uint8))
        return torch.from_numpy(np.stack(chans))

    def __getitem__(self, idx):
        if torch.is_tensor(idx):
            idx = idx.tolist()
        name = self.img_list[idx]
        image = Image.open(os.path.join(self.img_dir, name)).convert("RGB")
        mask_name = name[:-4] if name[-4:] == ".jpg" else name[:-5]          # upstream rule
        if mask_name not in self.mask_list:
            mask = Image.fromarray(np.zeros((1080, 1920)))
            empty_mask = True
        else:
            mask = Image.open(os.path.join(self.mask_dir, mask_name + ".png")).convert("L")
            empty_mask = False
        import cv2
        edge = cv2.Canny(np.uint8(np.array(mask)), 0.1, 0.2)                  # upstream boundary recipe
        edge = edge[6:-6, 6:-6]
        edge = np.pad(edge, ((6, 6), (6, 6)), mode="constant")
        edge = (cv2.dilate(edge, np.ones((4, 4), np.uint8), iterations=1) > 50) * 1.0
        aux = self._aux(stem_of(name), image.width, image.height)
        return self._transform_train(image, mask, edge, aux, empty_mask)

    def _transform_train(self, img, mask, edge, aux, empty_mask):
        import einops
        horizontal_flip = (np.random.random() > 0.5)
        img = v2.functional.to_dtype(v2.functional.to_image(img), torch.uint8)
        mask = v2.functional.to_dtype(v2.functional.to_image(mask), torch.uint8)
        edge = einops.rearrange(edge, "h (w c) -> h w c ", c=1)
        edge = v2.functional.to_dtype(v2.functional.to_image(edge), torch.uint8)
        if horizontal_flip:
            img = v2.functional.horizontal_flip(img)
            if not empty_mask:
                mask = v2.functional.horizontal_flip(mask)
            edge = v2.functional.horizontal_flip(edge)
            aux = v2.functional.horizontal_flip(aux)
        k = aux.shape[0]
        name = np.random.choice(AUGMENT_LIST, 1, AUGMENT_P)[0]
        if name in self.geometric_augments:
            augment = self.geometric_augments[name]
            if not empty_mask:
                out = augment(torch.cat([mask, aux, img], dim=0))
                mask, aux, img = out[:1], out[1:1 + k], out[1 + k:1 + k + 3]
            else:
                out = augment(torch.cat([aux, img], dim=0))
                aux, img = out[:k], out[k:k + 3]
            edge = augment(edge)
        elif name in self.color_augments:
            img = self.color_augments[name](img)
        img = v2.functional.resize(img, [1080, 1920], antialias=True)
        img = v2.functional.to_dtype(img, torch.float32, scale=True)
        img = v2.functional.normalize(img, mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        mask = v2.functional.resize(mask, [1080, 1920], antialias=True)
        mask = torch.round(v2.functional.to_dtype(mask, torch.float32, scale=True))
        edge = v2.functional.resize(edge, [1080, 1920], antialias=True)
        edge = v2.functional.to_dtype(edge, torch.float32, scale=True)
        aux = v2.functional.resize(aux, [1080, 1920], antialias=True)
        aux = v2.functional.to_dtype(aux, torch.float32, scale=True)
        aux[1] = torch.round(aux[1])
        return {"img": img, "mask": mask, "boundary": edge, "kd": aux}
