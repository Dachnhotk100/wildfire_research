# SAM pseudo-labels vs manual masks, 80 test images (descriptive)

| Group | n | IoU | Precision | Recall | Smoke area | Box covers smoke | Missed at edge | FP outside box |
|---|---|---|---|---|---|---|---|---|
| All | 80 | 0.636 | 0.912 | 0.693 | 0.139 | 0.896 | 0.539 | 0.043 |
| AIFM | 40 | 0.625 | 0.843 | 0.726 | 0.014 | 0.907 | 0.851 | 0.059 |
| BFF | 40 | 0.646 | 0.981 | 0.659 | 0.264 | 0.885 | 0.227 | 0.027 |
| size small | 33 | 0.627 | 0.839 | 0.750 | 0.003 | 0.913 | 0.923 | 0.051 |
| size medium | 8 | 0.606 | 0.876 | 0.607 | 0.049 | 0.888 | 0.433 | 0.031 |
| size large | 39 | 0.649 | 0.980 | 0.662 | 0.272 | 0.884 | 0.236 | 0.038 |
