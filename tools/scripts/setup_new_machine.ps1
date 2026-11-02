# Set up the portable copy of wildfire_research on a new Windows machine (run once, from the copy's root):
#   powershell -NoProfile -ExecutionPolicy Bypass -File setup_new_machine.ps1 [-Stack auto|cu118|cu128] [-SkipVerify]
# Steps: rewrite absolute paths if the folder is not D:\wildfire_research -> create the three Python environments
# with the bundled uv -> put the FoSp ImageNet backbone into the torch hub cache -> verify data SHA-256 -> rebuild the
# FoSp VOC view -> fresh git repo -> GPU check + speed probe.
# Stacks: cu118 = the exact original stack (Python 3.8, torch 2.4.1+cu118; GPUs up to RTX 40xx).
#         cu128 = Python 3.10, torch 2.7.1+cu128 (required for RTX 50xx / Blackwell, which cu118 does not support).
param([ValidateSet('auto', 'cu118', 'cu128')][string]$Stack = 'auto', [switch]$SkipVerify)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$orig = 'D:\wildfire_research'
Set-Location $root
function Step($m) { Write-Host "`n=== $m" -ForegroundColor Cyan }

# 1. relocate absolute paths (configs, queue, scripts) -------------------------------------------------------------
if ($root -ne $orig) {
    Step "relocating paths $orig -> $root"
    $files = @(Get-ChildItem configs -File -Include *.json, *.py -Recurse) +
             @(Get-ChildItem research_extension, tools\scripts, demo -File -Include *.ps1, *.py, *.cmd -Recurse) +
             @(Get-ChildItem . -File -Filter *.cmd)
    $n = 0
    foreach ($f in $files) {
        $t = [IO.File]::ReadAllText($f.FullName)
        $u = $t.Replace('D:/wildfire_research', ($root -replace '\\', '/')).Replace($orig, $root)
        if ($u -ne $t) { [IO.File]::WriteAllText($f.FullName, $u, (New-Object Text.UTF8Encoding $false)); $n++ }
    }
    "updated $n files"
}

# 2. Python environments ----------------------------------------------------------------------------------------------
if ($Stack -eq 'auto') {
    $gpu = (& nvidia-smi --query-gpu=name --format=csv,noheader 2>$null | Select-Object -First 1)
    $Stack = if ($gpu -match 'RTX\s*50\d\d|Blackwell|RTX PRO') { 'cu128' } else { 'cu118' }
    "GPU: $gpu -> stack $Stack"
}
$cfg = @{
    cu118 = @{ py = '3.8'; torch = 'torch==2.4.1 torchvision==0.19.1'; index = 'https://download.pytorch.org/whl/cu118' }
    cu128 = @{ py = '3.10'; torch = 'torch==2.7.1 torchvision==0.22.1'; index = 'https://download.pytorch.org/whl/cu128' }
}[$Stack]
$uv = "$root\tools\uv\uv.exe"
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
    $envDir = "$root\envs\$($e.name)"   # folder names kept so queue/configs need no change (python may be 3.10)
    Step "env $($e.name)"
    if (-not (Test-Path "$envDir\Scripts\python.exe")) { & $uv venv $envDir --python $cfg.py --python-preference only-managed }
    $py = "$envDir\Scripts\python.exe"
    & $uv pip install --python $py $cfg.torch.Split(' ') --index-url $cfg.index
    LockWithoutTorch $e.lock "$tmp\lock_$($e.name).txt" '^mmcv=='
    & $uv pip install --python $py -r "$tmp\lock_$($e.name).txt"
    if ($e.name -eq 'cmp_py38') {
        # FoSp needs mmcv 1.x; built WITHOUT compiled ops (pure-Python "lite"), exactly as on the original machine
        $env:MMCV_WITH_OPS = '0'
        & $uv pip install --python $py setuptools wheel
        & $uv pip install --python $py --no-build-isolation mmcv==1.6.2
    }
}
Step "env docs"
if (-not (Test-Path "$root\envs\docs\Scripts\python.exe")) { & $uv venv "$root\envs\docs" --python 3.10 --python-preference only-managed }
& $uv pip install --python "$root\envs\docs\Scripts\python.exe" -r configs\requirements_lock_docs_py310.txt

# 3. FoSp backbone pretrained weights (otherwise downloaded from download.openmmlab.com at first FoSp training) -----
$hub = "$env:USERPROFILE\.cache\torch\hub\checkpoints"
if (Test-Path "$root\tools\torch_hub\mit_b3_20220624-13b1141c.pth") {
    New-Item -ItemType Directory -Force $hub | Out-Null
    Copy-Item "$root\tools\torch_hub\mit_b3_20220624-13b1141c.pth" $hub -Force
}

# 4. data integrity + FoSp VOC view -------------------------------------------------------------------------------
$wf = "$root\envs\wfseg_py38\Scripts\python.exe"
if (-not $SkipVerify) { Step "verify data (SHA-256)"; & $wf tools\scripts\verify_manifest.py $root; if ($LASTEXITCODE) { throw "data verification failed" } }
if (-not (Test-Path "$root\data\views\fosp_P_trainval\ImageSets")) {
    Step "rebuild FoSp VOC view (train/val only)"
    & $wf research_extension\data_tools\build_voc_view.py --data-dir "$root\data\protocol_P" --out "$root\data\views\fosp_P_trainval"
}

# 5. fresh git repository (the queue commits its reports) -----------------------------------------------------------
$git = "$root\tools\mingit\cmd\git.exe"
if ((Test-Path $git) -and -not (Test-Path "$root\.git")) {
    Step "git init"
    & $git init -q; & $git config user.name 'wildfire-research'; & $git config user.email 'wildfire-research@localhost'
    & $git add -A; & $git commit -q -m "Portable copy imported"
}

# 6. checks ------------------------------------------------------------------------------------------------------------
Step "GPU check"
foreach ($n in 'wfseg_py38', 'cmp_py38') {
    & "$root\envs\$n\Scripts\python.exe" -c "import torch,sys; print('$n', sys.version.split()[0], torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"
}
& "$root\envs\cmp_py38\Scripts\python.exe" -c "import mmcv, transformers; print('mmcv', mmcv.__version__, 'transformers', transformers.__version__)"
Step "speed probe (PIDNet-S train step, ~2 min)"
& $wf research_extension\repro\probe_speed.py --steps 5
Write-Host "`nDone. Stack: $Stack. If the stack is cu128, record it in reports/PROTOCOL_LOCK.md before training (library versions differ from the original runs)." -ForegroundColor Green
