# Bootstrap this repo on a BARE rented machine (fresh `git clone` of the GitHub repo -- NOT the
# tools/uv + tools/mingit "portable copy" that setup_new_machine.ps1 expects). Run once, from the repo root:
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\scripts\bootstrap_fresh_machine.ps1 [-Stack auto|cu118|cu128]
#
# What this does:
#   1. Installs uv (if missing) and creates wfseg_py38 / cmp_py38 / docs venvs from the lock files.
#   2. Clones the two third-party repos (WACV PIDNet, FoSp) at the pinned commits -- see README.md.
#   3. Checks the bundled ImageNet-converted PIDNet checkpoint is present (it IS committed to git, under
#      checkpoints/pidnet_imagenet_converted/ -- nothing to do unless this check fails).
#   4. Prints what you still have to bring yourself: the actual Protocol P/B image data and the
#      pidnet_mit_hybrid.py dependency (`transformers`, installed into cmp_py38 by step 1).
#   5. GPU check + a 2-batch smoke test of the new H1 (PIDNet-S + MiT-B1 hybrid) training path, IF
#      -SmokeTestHybrid is given and the data is present -- this is the "measure real VRAM before you
#      queue 50-epoch jobs" step called out in add_mit_hybrid_jobs.py.
#
# Requires: Git for Windows and (recommended) an NVIDIA driver already installed on the rented machine --
# this script does not install either. nvidia-smi must be on PATH for the GPU/-Stack auto check to work.
param(
    [ValidateSet('auto', 'cu118', 'cu128')][string]$Stack = 'auto',
    [switch]$SkipThirdParty,
    [switch]$SmokeTestHybrid
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) '..\..')).Path
Set-Location $root
function Step($m) { Write-Host "`n=== $m" -ForegroundColor Cyan }

# 0. git available? --------------------------------------------------------------------------------------
$git = (Get-Command git -ErrorAction SilentlyContinue)
if (-not $git) { throw "git not found on PATH. Install Git for Windows first (https://git-scm.com/download/win), then re-run this script." }

# 1. uv + Python environments ------------------------------------------------------------------------------
Step "uv"
$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uvCmd) {
    Step "installing uv (astral.sh installer)"
    powershell -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    $env:Path = "$env:USERPROFILE\.cargo\bin;$env:USERPROFILE\.local\bin;$env:Path"
    $uvCmd = Get-Command uv -ErrorAction SilentlyContinue
    if (-not $uvCmd) { throw "uv install did not put uv.exe on PATH; open a new shell and re-run, or install uv manually." }
}
$uv = $uvCmd.Source

if ($Stack -eq 'auto') {
    $gpu = (& nvidia-smi --query-gpu=name --format=csv,noheader 2>$null | Select-Object -First 1)
    $Stack = if ($gpu -match 'RTX\s*50\d\d|Blackwell|RTX PRO') { 'cu128' } else { 'cu118' }
    "GPU: $gpu -> stack $Stack"
}
$cfg = @{
    cu118 = @{ py = '3.8'; torch = 'torch==2.4.1 torchvision==0.19.1'; index = 'https://download.pytorch.org/whl/cu118' }
    cu128 = @{ py = '3.10'; torch = 'torch==2.7.1 torchvision==0.22.1'; index = 'https://download.pytorch.org/whl/cu128' }
}[$Stack]
# RTX 5060 (Blackwell, non-Ti and Ti alike) needs the cu128 stack; cu118 does not support it.
$env:UV_PYTHON_INSTALL_DIR = "$root\tools\uv_python"
$env:UV_CACHE_DIR = "$root\tools\uv_cache"
Step "Python $($cfg.py) + docs Python 3.10"
& $uv python install $cfg.py 3.10

function LockWithoutTorch($src, $dst, $extraSkip) {
    Get-Content $src | Where-Object { $_ -and $_ -notmatch '^(torch|torchvision|nvidia-|triton)==' -and
                                      ($extraSkip -eq $null -or $_ -notmatch $extraSkip) } |
        Set-Content $dst -Encoding ascii
}
$tmp = "$root\tools\uv_cache"; New-Item -ItemType Directory -Force $tmp | Out-Null

foreach ($e in @(@{ name = 'wfseg_py38'; lock = 'configs\requirements_lock_py38.txt' },
                 @{ name = 'cmp_py38'; lock = 'configs\requirements_lock_cmp_py38.txt' })) {
    $envDir = "$root\envs\$($e.name)"
    Step "env $($e.name)"
    if (-not (Test-Path "$envDir\Scripts\python.exe")) { & $uv venv $envDir --python $cfg.py --python-preference only-managed }
    $py = "$envDir\Scripts\python.exe"
    & $uv pip install --python $py $cfg.torch.Split(' ') --index-url $cfg.index
    LockWithoutTorch $e.lock "$tmp\lock_$($e.name).txt" '^mmcv=='
    & $uv pip install --python $py -r "$tmp\lock_$($e.name).txt"
    if ($e.name -eq 'cmp_py38') {
        # pidnet_mit_hybrid.py needs `transformers` (in this lock file) -- FoSp's mmcv needs the no-ops build:
        $env:MMCV_WITH_OPS = '0'
        & $uv pip install --python $py setuptools wheel
        & $uv pip install --python $py --no-build-isolation mmcv==1.6.2
    }
}
Step "env docs"
if (-not (Test-Path "$root\envs\docs\Scripts\python.exe")) { & $uv venv "$root\envs\docs" --python 3.10 --python-preference only-managed }
& $uv pip install --python "$root\envs\docs\Scripts\python.exe" -r configs\requirements_lock_docs_py310.txt

# 2. third-party code (README.md Sec. "Third-party code") -------------------------------------------------
if (-not $SkipThirdParty) {
    Step "third_party/ (WACV PIDNet @2382c295, FoSp @02b9fd1)"
    if (-not (Test-Path "$root\third_party\wildfire-real-time-segmentation\.git")) {
        & git clone https://gitlab.com/fgi_nls/public/wildfire-real-time-segmentation "$root\third_party\wildfire-real-time-segmentation"
        & git -C "$root\third_party\wildfire-real-time-segmentation" checkout 2382c295
    }
    if (-not (Test-Path "$root\third_party\FoSp\.git")) {
        & git clone https://github.com/LujianYao/FoSp "$root\third_party\FoSp"
        & git -C "$root\third_party\FoSp" checkout 02b9fd1
    }
}

# 3. checkpoints (these ARE committed to git -- just verify) ------------------------------------------------
Step "checkpoints"
$ckpt = "$root\checkpoints\pidnet_imagenet_converted\PIDNet_S_ImageNet_official_keys.pt"
if (Test-Path $ckpt) { "found: $ckpt" } else { Write-Warning "MISSING: $ckpt -- `git status`/`git lfs` this file; it should have come with the clone." }

# 4. what you still have to bring yourself ------------------------------------------------------------------
Step "NOT handled by this script -- bring these yourself"
Write-Host @"
  - Protocol P/B image data (data/protocol_P, data/protocol_B). Only data/manifests/ (CSV + SHA-256 lock
    JSON) ships in git -- the images themselves are listed in .gitignore. Copy them onto this machine so
    the paths in configs/queue.json / tools/scripts/add_mit_hybrid_jobs.py (currently "D:/wildfire_research/
    data/protocol_P" etc.) resolve, or edit those paths to match wherever you put the data on this machine.
  - The MiT-B1 pretrained weights for research_extension/methods/pidnet_mit_hybrid.py are NOT a file you
    need to bring: SegformerModel.from_pretrained("nvidia/mit-b1") downloads them from huggingface.co on
    first run and caches them under HF_HOME (tools/hf_cache/ if you keep queue_runner.py's env, else
    ~/.cache/huggingface). This machine needs outbound internet access to huggingface.co once.
"@
if ((Get-Item "$root\checkpoints" -ErrorAction SilentlyContinue)) {}

# 5. GPU check -------------------------------------------------------------------------------------------
Step "GPU check"
foreach ($n in 'wfseg_py38', 'cmp_py38') {
    & "$root\envs\$n\Scripts\python.exe" -c "import torch,sys; print('$n', sys.version.split()[0], torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"
}
& "$root\envs\cmp_py38\Scripts\python.exe" -c "import transformers; print('transformers', transformers.__version__)"

# 6. optional: smoke test the NEW hybrid training path (2 batches, no full epoch) BEFORE queuing 50-epoch jobs
if ($SmokeTestHybrid) {
    Step "pidnet_mit_hybrid.py CPU/GPU smoke test (research_extension/methods/test_pidnet_mit_hybrid.py)"
    & "$root\envs\cmp_py38\Scripts\python.exe" "$root\research_extension\methods\test_pidnet_mit_hybrid.py"
    Step "2-batch train_repro.py smoke test (arch=pidnet_mit_hybrid) -- EDIT --data-dir/--manifest below to your data path first"
    Write-Host 'Example (edit paths, then run by hand -- this script does not know where your data landed):' -ForegroundColor Yellow
    Write-Host ('  & "{0}\envs\cmp_py38\Scripts\python.exe" research_extension\repro\train_repro.py --exp smoke_H1_MiT ' +
                '--protocol P --data-dir D:\wildfire_research\data\protocol_P ' +
                '--manifest D:\wildfire_research\data\manifests\protocol_P_manifest.csv --model-size s ' +
                '--init-imagenet checkpoints\pidnet_imagenet_converted\PIDNet_S_ImageNet_official_keys.pt ' +
                '--arch pidnet_mit_hybrid --mit-variant nvidia/mit-b1 --mit-lr 5e-5 --mit-warmup-epochs 3 ' +
                '--lr 1e-4 --epochs 1 --batch-size 4 --micro-batch 2 --max-train-batches 2 --max-val-batches 2 ' +
                '--num-workers 0 --val-num-workers 0 --cpu-threads 2') -f $root
    Write-Host 'Watch nvidia-smi (or the printed peak_vram_gib) while this runs; tune --micro-batch/--max-vram-gb ' `
               'for the real 50-epoch job before editing tools/scripts/add_mit_hybrid_jobs.py paths and running it.' -ForegroundColor Yellow
}

Write-Host "`nDone. Stack: $Stack." -ForegroundColor Green
