# PIDNet-S speed on NVIDIA GeForce RTX 5060 Ti (2026-12-09T03:51:46)

> desktop GPU, batch 1; upper bound for edge boards (Jetson etc.), not an edge measurement

Parameters: 7.72 M

| input | GFLOPs | fp32 fwd ms | fp32 fwd+up ms (FPS) | fp16 fwd ms | fp16 fwd+up ms (FPS) | peak MiB |
|---|---|---|---|---|---|---|
| 1080x1920 | 99.4 | 13.95 | 14.09 (71) | 10.14 | 9.59 (104) | 4286 |
| 720x1280 | 44.3 | 7.83 | 7.96 (126) | 9.87 | 9.07 (110) | 4232 |
| 544x960 | 25.0 | 7.14 | 8.05 (124) | 9.60 | 9.41 (106) | 2160 |
| 360x640 | 11.2 | 7.66 | 8.54 (117) | 7.84 | 8.51 (117) | 2142 |
