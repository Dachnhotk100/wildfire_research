# Build a portable copy of the project for another machine (no envs, no git history, no intermediate checkpoints):
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\scripts\make_portable.ps1 [-Dest D:\wildfire_research_portable] [-NoZip]
# The copy keeps code, configs, reports, experiment logs/metadata, Protocol P data (+ the raw BFF/AIFM folders used by
# the per-source test sets), manifests, the ImageNet init, HF model cache, FoSp backbone weights and the checkpoints
# needed for the demo and for the next round (FoSp teacher as weights-only). See PORTABLE_README.md in the copy.
param([string]$Dest = 'D:\wildfire_research_portable', [switch]$NoZip)
$ErrorActionPreference = 'Stop'
$src = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if (Test-Path $Dest) { throw "$Dest already exists - remove it or choose another -Dest" }
New-Item -ItemType Directory $Dest | Out-Null

function RC([string]$rel, [string[]]$extra = @()) {
    $rcArgs = @("$src\$rel", "$Dest\$rel", '/E', '/NFL', '/NDL', '/NJH', '/NJS', '/NP', '/R:1', '/W:1') + $extra
    & robocopy @rcArgs | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed for $rel ($LASTEXITCODE)" }
}
# code, configs, docs
foreach ($d in 'research_extension', 'configs', 'reports', 'references', 'third_party', 'tools\scripts', 'tools\uv',
               'tools\mingit', 'tools\hf_cache') { RC $d @('/XD', '__pycache__', '.locks') }
RC 'demo' @('/XD', 'output', '__pycache__')
New-Item -ItemType Directory -Force "$Dest\paper" | Out-Null
Copy-Item "$src\paper\README.md" "$Dest\paper\"
foreach ($f in 'train.cmd', 'stop.cmd', 'watch.cmd', '.gitignore') { Copy-Item "$src\$f" $Dest }
Copy-Item "$src\tools\scripts\setup_new_machine.ps1" $Dest
# data (hardlinks are copied as regular files)
foreach ($d in 'data\protocol_P', 'data\raw\bff', 'data\raw\aifm', 'data\manifests') { RC $d }
RC 'checkpoints\pidnet_imagenet_converted'
# experiments: logs + metadata of every finished run, no weights (FoSp-on-SmokeSeg was cancelled -> excluded)
RC 'experiments' @('/XF', '*.pt', '*.pth', '/XD', '_smoke', 'FoSp_SmokeSeg_seed2077')
$keep = @(
    'E0IN_P_pidnet_s_seed42\checkpoints\E0IN_P_pidnet_s_seed42_miou.pt',                    # PIDNet-S reproduction (demo)
    'E0IN_m3_P_pidnet_s_seed42\checkpoints\E0IN_m3_P_pidnet_s_seed42_miou.pt',              # 5 GB baseline
    'BRRC_E2b_lam5_P_pidnet_s_seed42\checkpoints\BRRC_E2b_lam5_P_pidnet_s_seed42_miou.pt',  # BRRC (demo)
    'SegFormerB2_P_seed42\checkpoints\SegFormerB2_P_seed42_best.pt',                        # demo
    'Mask2FormerSwinT_P_seed42\checkpoints\Mask2FormerSwinT_P_seed42_best.pt')              # demo
foreach ($k in $keep) { Copy-Item "$src\experiments\$k" "$Dest\experiments\$k" }
# FoSp teacher: weights only (optimizer state dropped; predictions identical)
& "$src\envs\cmp_py38\Scripts\python.exe" "$src\tools\scripts\strip_mmcv_checkpoint.py" `
    "$src\experiments\FoSp_P_seed2077\best_mf_beta_iter_75000.pth" `
    "$Dest\experiments\FoSp_P_seed2077\best_mf_beta_iter_75000_weights_only.pth"
if ($LASTEXITCODE) { throw "strip failed" }
# FoSp ImageNet backbone (normally fetched from download.openmmlab.com on first FoSp training)
$mit = "$env:USERPROFILE\.cache\torch\hub\checkpoints\mit_b3_20220624-13b1141c.pth"
if (Test-Path $mit) { New-Item -ItemType Directory -Force "$Dest\tools\torch_hub" | Out-Null; Copy-Item $mit "$Dest\tools\torch_hub\" }
# queue state: drop pause flag / runner pid so the copy starts clean
Remove-Item "$Dest\reports\QUEUE_PAUSE" -ErrorAction SilentlyContinue
Copy-Item "$src\tools\scripts\PORTABLE_README.md" "$Dest\PORTABLE_README.md"

$size = (Get-ChildItem $Dest -Recurse -File | Measure-Object Length -Sum).Sum / 1GB
"portable copy: $Dest ({0:N2} GB, {1} files)" -f $size, (Get-ChildItem $Dest -Recurse -File).Count
if (-not $NoZip) {
    $zip = "$Dest.zip"
    # store-only zip (JPEG/PNG/weights barely compress): fast to create and to extract
    & tar.exe -a -c -f $zip --options zip:compression=store -C (Split-Path $Dest) (Split-Path $Dest -Leaf)
    if ($LASTEXITCODE) { throw "zip failed" }
    "zip: $zip ({0:N2} GB)" -f ((Get-Item $zip).Length / 1GB)
}
