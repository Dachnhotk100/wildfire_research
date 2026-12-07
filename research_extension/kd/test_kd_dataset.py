"""Equivalence test of kd_dataset.KDWFSeg against the upstream WFSeg (needs third_party/wildfire-real-time-segmentation).

For 60 seeds x 3 synthetic images (AIFM xml box, Boreal txt box, image without SAM mask): img / mask / boundary must
be bit-identical to upstream, and the teacher channel must stay aligned with the SAM mask and inside the box after
every augmentation.   python research_extension/kd/test_kd_dataset.py
"""
import sys, numpy as np, torch
from pathlib import Path
from PIL import Image
from argparse import Namespace
sys.path.insert(0,str(Path(__file__).resolve().parent))
import kd_common  # noqa: F401  (puts the upstream repo on sys.path)
import tempfile
# kd_common imports common (repro) -> REPO path; fine. data_tools for boxes.
from datasets.segmentation_data import WFSeg
from kd_dataset import KDWFSeg
root=Path(tempfile.mkdtemp());
for d in ['images/train','sam_masks/train','labels/train','maps']: (root/d).mkdir(parents=True,exist_ok=True)
rng=np.random.RandomState(0)
def mk(stem, ext, w, h, box, has_mask=True):
    Image.fromarray((rng.rand(h,w,3)*255).astype(np.uint8)).save(root/'images/train'/f'{stem}{ext}')
    x0,y0,x1,y1=box
    m=np.zeros((h,w),np.uint8); m[int(y0*h)+5:int(y1*h)-5, int(x0*w)+5:int(x1*w)-5]=255
    if has_mask: Image.fromarray(m).save(root/'sam_masks/train'/f'{stem}.png')
    big=np.array(Image.fromarray(m).resize((1920,1080),Image.NEAREST))
    Image.fromarray(big).save(root/'maps'/f'{stem}.png')
    return box
mk('10_117','.jpeg',640,480,(0.2,0.3,0.6,0.7))
open(root/'labels/train/10_117.xml','w').write('<annotation><object><bndbox><xmin>128</xmin><ymin>144</ymin><xmax>384</xmax><ymax>336</ymax></bndbox></object></annotation>')
mk('evoDJI_0001_frame0','.jpg',1920,1080,(0.1,0.2,0.5,0.8))
open(root/'labels/train/evoDJI_0001_frame0.txt','w').write('0 0.3 0.5 0.4 0.6\n')
mk('evoDJI_0002_frame3','.jpg',1920,1080,(0.5,0.1,0.9,0.4),has_mask=False)
open(root/'labels/train/evoDJI_0002_frame3.txt','w').write('0 0.7 0.25 0.4 0.3\n')
from common import repo_args
args=repo_args(data_dir=str(root), include_id=False)
assert args.sup_dir == 'sam_masks', args.sup_dir
up=WFSeg(str(root),'train',boundary=True,args=args); kd=KDWFSeg(str(root),args,root/'maps')
names=[]; bad=0
for seed in range(60):
  for i in range(3):
    np.random.seed(seed); torch.manual_seed(seed); a=up[i]
    np.random.seed(seed); torch.manual_seed(seed); b=kd[i]
    for k in ('img','mask','boundary'):
        if not torch.equal(a[k],b[k]): print('MISMATCH',seed,i,k); bad+=1
    m=b['mask'][0]>0.5; p=b['kd'][0]>0.5; bx=b['kd'][1]>0.5
    if m.sum()>0:
        iou=(m&p).sum().item()/max(1,(m|p).sum().item())
        inbox=(m&bx).sum().item()/m.sum().item()
        if iou<0.9 or inbox<0.95: print('GEOM',seed,i,round(iou,3),round(inbox,3)); bad+=1
print('bad',bad, 'kd shape', b['kd'].shape, b['kd'][1].unique())
from collections import Counter
c=Counter(); bad2=0
for seed in range(200):
    np.random.seed(seed); torch.manual_seed(seed)
    _=np.random.random(); c[np.random.choice(['none','crop','vertical_flip','rotate','perspective','erasing','grayscale','gaussian_blur','invert','sharpness_lower','sharpness_higher','color_jitter'],1,[0.1])[0]]+=1
    np.random.seed(seed); torch.manual_seed(seed); b=kd[2]
    p=b['kd'][0]>0.5; bx=b['kd'][1]>0.5
    if p.sum()>0 and (p&bx).sum().item()/p.sum().item()<0.95: bad2+=1; print('EMPTYCASE',seed)
print(c, 'bad2',bad2)

assert bad == 0 and bad2 == 0
print('PASS test_kd_dataset')
