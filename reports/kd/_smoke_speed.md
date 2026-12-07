# PIDNet-S speed on NVIDIA GeForce RTX 5060 Ti (2026-12-07T21:55:07)

> desktop GPU, batch 1; upper bound for edge boards (Jetson etc.), not an edge measurement

Parameters: 7.72 M

| input | GFLOPs | fp32 fwd ms | fp32 fwd+up ms (FPS) | fp16 fwd ms | fp16 fwd+up ms (FPS) | peak MiB |
|---|---|---|---|---|---|---|
| 1080x1920 | 99.4 | 16.32 | 19.52 (51) | 23.81 | 25.49 (39) | 4286 |
| 720x1280 | 44.3 | 9.38 | 21.59 (46) | 9.77 | 26.36 (38) | 4232 |
| 544x960 | 25.0 | 7.17 | 6.77 (148) | 21.69 | 25.64 (39) | 2160 |
| 360x640 | 11.2 | 16.17 | 6.46 (155) | 21.91 | 19.86 (50) | 2142 |
