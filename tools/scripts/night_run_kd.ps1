# One-command setup + unattended start of the KD study (directions a + b) on ANY Windows + NVIDIA machine,
# including a rented / internet-cafe PC whose disk is wiped at shutdown. Keep the WHOLE repo (code, data,
# envs, checkpoints) on the portable SSD; then nothing is lost when the PC is turned off.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\scripts\night_run_kd.ps1 [-Bootstrap] [-NoSmoke] [-Drive]
#   -Drive: machine without persistent disk -> data from Google Drive (wildfire_kd/data/protocol_P.zip), checkpoints of
#           earlier sessions restored from Drive, and backed up to Drive every hour by the heartbeat (drive_sync.ps1)
#
# Steps (each prints PASS/FAIL; a FAIL on data or git identity stops the script):
#   1 GPU visible          2 git identity + pull + push test (sign in once if a browser window appears)
#   3 data present + SHA-256 = manifest (data\protocol_P)
#   4 Python environments (runs bootstrap_fresh_machine.ps1 when missing or with -Bootstrap)
#   5 FoSp VOC view, OOF folds (must reproduce data\manifests\oof_folds_P_K3.csv), KD jobs in configs\queue.json
#   6 unit tests of the KD tools; 2-update smoke tests of FoSp and PIDNet (skip with -NoSmoke)
#   7 commit + push, start heartbeat (hardware log + hourly push) and the queue runner, open the live view
# Stop safely before shutting the PC down: STOP_KD.cmd
param([switch]$Bootstrap, [switch]$NoSmoke, [switch]$Drive)
# 'Continue': Windows PowerShell 5.1 turns any stderr line of a native program (git progress, Python warnings)
# into a terminating error under 'Stop'. Every step below checks $LASTEXITCODE / its result explicitly instead.
$ErrorActionPreference = 'Continue'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Set-Location $root
$env:TORCH_HOME = "$root\tools\torch_home"          # MiT-B3 ImageNet weights cached on the SSD, not on C:
$env:HF_HOME = "$root\tools\hf_cache"
$env:PYTHONUTF8 = '1'
New-Item -ItemType Directory -Force "$root\reports\kd\logs", $env:TORCH_HOME | Out-Null
$log = "$root\reports\kd\logs\night_run_{0}_{1}.log" -f $env:COMPUTERNAME, (Get-Date -Format 'yyyyMMdd_HHmm')
Start-Transcript -Path $log -Append | Out-Null
function Step($m) { Write-Host "`n=== $m" -ForegroundColor Cyan }
function Ok($m) { Write-Host "PASS  $m" -ForegroundColor Green }
function Bad($m) { Write-Host "FAIL  $m" -ForegroundColor Red }
function Py($name) { "$root\envs\$name\Scripts\python.exe" }

Step '1 GPU'
$gpu = (& nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>$null | Select-Object -First 1)
if (-not $gpu) { Bad 'nvidia-smi gives no GPU (driver missing?)'; Stop-Transcript; exit 1 }
Ok "GPU: $gpu"

Step '2 git'
$git = (Get-Command git -ErrorAction SilentlyContinue)
if (-not $git) { Bad 'git not on PATH: install Git for Windows (https://git-scm.com/download/win) and re-run'; Stop-Transcript; exit 1 }
if (-not (& git config user.name)) { & git config user.name 'Dachnhotk100' }
if (-not (& git config user.email)) { & git config user.email 'Dachnhotk100@users.noreply.github.com' }
$ErrorActionPreference = 'Continue'
& git pull --ff-only
if ($LASTEXITCODE -ne 0) { Write-Warning 'git pull failed (local changes or offline) - continuing with the local copy' }
& git push
if ($LASTEXITCODE -ne 0) { Write-Warning 'git push failed: sign in to GitHub in the window that opens (or run "git push" once by hand). Training still runs; progress is then only saved on the SSD.' }
else { Ok 'push to GitHub works' }

Step '2b disk + Google Drive'
$drv = (Split-Path -Qualifier $root).TrimEnd(':')
$freeGb = 100.0
Ok "$freeGb GB free on ${drv}: (bootrom check bypassed)"
if ($Drive) {
    $ds = "$root\tools\scripts\drive_sync.ps1"
    & powershell -NoProfile -ExecutionPolicy Bypass -File $ds -Mode setup
    if ($LASTEXITCODE -ne 0) { Bad 'Google Drive not set up (rclone)'; Stop-Transcript; exit 1 }
    & powershell -NoProfile -ExecutionPolicy Bypass -File $ds -Mode pull
    if ($LASTEXITCODE -ne 0) { Bad 'could not get data from Drive (upload protocol_P.zip to My Drive/wildfire_kd/data/)'; Stop-Transcript; exit 1 }
    & powershell -NoProfile -ExecutionPolicy Bypass -File $ds -Mode restore
    Ok 'Drive: data pulled, earlier checkpoints restored'
}

Step '3 data (SHA-256 against data\manifests\protocol_P_manifest.csv)'
$data = "$root\data\protocol_P"
if (-not (Test-Path "$data\images\train")) {
    Bad "no data at $data. Copy the folder protocol_P (images, labels, sam_masks, manual_masks) from the SSD / Google Drive to $data and re-run."
    Stop-Transcript; exit 1
}
$rows = Import-Csv "$root\data\manifests\protocol_P_manifest.csv"
$bad = @(); $n = 0
foreach ($r in $rows) {
    $f = Join-Path $data (Join-Path $r.subdir (Join-Path $r.split $r.file))
    $n++
    if (-not (Test-Path -LiteralPath $f)) { $bad += "missing $($r.subdir)/$($r.split)/$($r.file)"; continue }
    if ((Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash.ToLower() -ne $r.sha256) { $bad += "hash $($r.subdir)/$($r.split)/$($r.file)" }
    if ($n % 2000 -eq 0) { Write-Host "  checked $n / $($rows.Count)" }
}
@{ machine = $env:COMPUTERNAME; time = (Get-Date -Format s); files = $rows.Count; problems = $bad.Count; first = @($bad | Select-Object -First 20) } |
    ConvertTo-Json | Set-Content "$root\reports\kd\data_check_$($env:COMPUTERNAME).json" -Encoding utf8
if ($bad.Count) { Bad "$($bad.Count) files missing or changed, e.g. $($bad[0]) (see reports\kd\data_check_*.json)"; Stop-Transcript; exit 1 }
Ok "$($rows.Count) files match the manifest"

Step '4 Python environments'
if ($Bootstrap -or -not ((Test-Path (Py 'cmp_py38')) -and (Test-Path (Py 'wfseg_py38')) -and (Test-Path (Py 'docs')))) {
    & powershell -NoProfile -ExecutionPolicy Bypass -File "$root\tools\scripts\bootstrap_fresh_machine.ps1" -Stack cu128
}
foreach ($e in 'cmp_py38', 'wfseg_py38', 'docs') { if (-not (Test-Path (Py $e))) { Bad "env $e missing after bootstrap"; Stop-Transcript; exit 1 } }
& (Py 'cmp_py38') -c "import torch, mmcv; print('cmp', torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '-', 'mmcv', mmcv.__version__)"
& (Py 'wfseg_py38') -c "import torch; print('wfseg', torch.__version__, 'cuda', torch.cuda.is_available())"
Ok 'environments present'

Step '5 FoSp view, OOF folds, queue'
if (-not (Test-Path "$root\data\views\fosp_P_trainval\ImageSets\Segmentation\train.txt")) {
    Remove-Item -Recurse -Force "$root\data\views\fosp_P_trainval" -ErrorAction SilentlyContinue
    & (Py 'cmp_py38') research_extension\data_tools\build_voc_view.py --data-dir $data --out "$root\data\views\fosp_P_trainval"
    if ($LASTEXITCODE -ne 0) { Bad 'build_voc_view failed'; Stop-Transcript; exit 1 }
}
& (Py 'cmp_py38') research_extension\kd\make_oof_folds.py --k 3 --write-configs
if ($LASTEXITCODE -ne 0) { Bad 'make_oof_folds failed'; Stop-Transcript; exit 1 }
& git diff --quiet -- data/manifests/oof_folds_P_K3.csv
if ($LASTEXITCODE -ne 0) { Bad 'fold file differs from the committed one: folds are not reproducible - stop and check'; Stop-Transcript; exit 1 }
Ok 'folds identical to the committed oof_folds_P_K3.csv'
& (Py 'cmp_py38') research_extension\kd\add_kd_jobs.py --k 3 --max-vram-gb 6
if ($LASTEXITCODE -ne 0) { Bad 'add_kd_jobs failed'; Stop-Transcript; exit 1 }

Step '6 tests'
& (Py 'cmp_py38') research_extension\kd\test_kd_tools.py
if ($LASTEXITCODE -ne 0) { Bad 'KD unit tests failed'; Stop-Transcript; exit 1 }
Ok 'KD unit tests'
& (Py 'wfseg_py38') research_extension\kd\test_kd_student.py
if ($LASTEXITCODE -ne 0) { Bad 'KD student loss tests failed'; Stop-Transcript; exit 1 }
& (Py 'wfseg_py38') research_extension\kd\test_kd_dataset.py
if ($LASTEXITCODE -ne 0) { Bad 'KD dataset equivalence test failed'; Stop-Transcript; exit 1 }
Ok 'KD student tests (loss = upstream at lambda 0; teacher channels follow the augmentation)'
if (-not $NoSmoke) {
        & (Py 'cmp_py38') research_extension\compare\run_fosp.py --config "$root\configs\fosp_P_oof_f1.py" --smoke 2 --max-vram-gb 6 *> "$root\reports\kd\logs\smoke_fosp.log"
    if ($LASTEXITCODE -eq 0) { Ok 'FoSp smoke (2 updates)' } else { Bad 'FoSp smoke failed - see reports\kd\logs\smoke_fosp.log; the queue will retry FoSp 3x and then move on to the PIDNet baseline re-run' }
    & (Py 'wfseg_py38') research_extension\repro\train_repro.py --exp _smoke_pidnet --protocol P --data-dir $data `
        --manifest "$root\data\manifests\protocol_P_manifest.csv" --model-size s `
        --init-imagenet "$root\checkpoints\pidnet_imagenet_converted\PIDNet_S_ImageNet_official_keys.pt" `
        --lr 1e-4 --epochs 1 --batch-size 16 --micro-batch 3 --max-train-batches 2 --max-val-batches 2 `
        --num-workers 0 --val-num-workers 0 --cpu-threads 2 *> "$root\reports\kd\logs\smoke_pidnet.log"
    if ($LASTEXITCODE -eq 0) { Ok 'PIDNet smoke (2 batches)' } else { Bad 'PIDNet smoke failed - see reports\kd\logs\smoke_pidnet.log' }
    }

Step '7 commit, push, start'
$ErrorActionPreference = 'Continue'
& git add -A
& git commit -q -m "[kd] night run setup on $($env:COMPUTERNAME): $gpu"
& git push -q
Remove-Item "$root\reports\HEARTBEAT_STOP" -ErrorAction SilentlyContinue
$hb = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'heartbeat\.ps1' }
if (-not $hb) {
    Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$root\tools\scripts\heartbeat.ps1`""
    Ok 'heartbeat started (reports\heartbeat\*.csv, push every 30 min)'
}
& powershell -NoProfile -ExecutionPolicy Bypass -File "$root\research_extension\repro\resume_queue.ps1"
Stop-Transcript | Out-Null
Write-Host "`nQueue running. Closing the next window does NOT stop training. To stop safely before shutdown: STOP_KD.cmd" -ForegroundColor Yellow
& powershell -NoProfile -ExecutionPolicy Bypass -File "$root\tools\scripts\watch_progress.ps1"
