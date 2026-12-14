# Set up MAY62 for the extra analyses of the 14/12/2026 amendment (prereg 05_PREREG_KD). Safe to re-run.
# Does not touch the running training. Needs: rclone remote "gdrive" (tools\rclone\rclone.conf), uv at C:\uv.
#   powershell -ExecutionPolicy Bypass -File tools\scripts\setup_extra_analyses.ps1
$ErrorActionPreference = 'Continue'
$root = 'C:\wildfire_research'
Set-Location $root
$env:Path = "C:\mingit\cmd;C:\uv;$env:Path"
$env:RCLONE_CONFIG = "$root\tools\rclone\rclone.conf"
$env:UV_PYTHON_INSTALL_DIR = 'C:\uvpy'
$rclone = (Get-ChildItem "$root\tools\rclone" -Recurse -Filter rclone.exe | Select-Object -First 1).FullName
$log = "$root\reports\analysis\setup_extra_analyses.log"
New-Item -ItemType Directory -Force "$root\reports\analysis", "$root\tools\sam" | Out-Null
function Step($m) { $t = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Write-Host $t -ForegroundColor Cyan; Add-Content $log $t }

Step "free space on C: (GB)"; Add-Content $log ([math]::Round((Get-PSDrive C).Free / 1GB, 1))

# 1. VN box labels (WSDataset YOLO txt, 40 files) -> C:\wildfire_vn_test\labels
Step "VN box labels"
& $rclone copy gdrive: "$root\tools\uv_cache" --drive-root-folder-id 1jZIcZ32y8iP6R_kr1rz9bN679aoPSOJH --include vn_labels.zip
Expand-Archive -Force "$root\tools\uv_cache\vn_labels.zip" 'C:\wildfire_vn_test\labels'
Add-Content $log ("labels: " + (Get-ChildItem 'C:\wildfire_vn_test\labels' -Filter *.txt).Count)

# 2. SAM ViT-H (segment_anything 1.0 + official checkpoint, ~2.4 GB, Meta)
Step "segment_anything into wfseg_py38"
& uv pip install --python "$root\envs\wfseg_py38\Scripts\python.exe" segment-anything==1.0
$sam = "$root\tools\sam\sam_vit_h_4b8939.pth"
if (-not (Test-Path $sam) -or (Get-Item $sam).Length -lt 2500000000) {
    Step "download SAM ViT-H checkpoint"
    & curl.exe -L --retry 5 -o $sam https://dl.fbaipublicfiles.com/segment_anything/sam_vit_h_4b8939.pth
}
Add-Content $log ("sam sha256: " + (Get-FileHash $sam -Algorithm SHA256).Hash)

# 3. FoSp teachers (cross-fitted folds that produced the KD targets) from Drive
Step "FoSp fold checkpoints"
foreach ($f in @(@{k = 1; id = '1S4yTmiV3XNYxKxpH6y_tMTd04vW5WoiX'; it = 57000 },
                 @{k = 2; id = '1fNNEu_S4T5WqYQeinweelaauR7a-F79a'; it = 69000 },
                 @{k = 3; id = '1JHzSDk88Yi3U41NI7JJuTg_tnLj6Diq2'; it = 66000 })) {
    $dst = "$root\experiments\FoSp_P_oof_f$($f.k)_seed2077"
    New-Item -ItemType Directory -Force $dst | Out-Null
    & $rclone copy gdrive: $dst --drive-root-folder-id $f.id --include "best_mf_beta_iter_$($f.it).pth"
}

# 4. FoSp code + cmp env (no-ops mmcv), same recipe as bootstrap_fresh_machine.ps1 (cu128 stack)
Step "third_party/FoSp @02b9fd1"
if (-not (Test-Path "$root\third_party\FoSp\.git")) {
    & git clone https://github.com/LujianYao/FoSp "$root\third_party\FoSp"
    & git -C "$root\third_party\FoSp" checkout 02b9fd1
}
Step "env cmp_py38"
$envDir = 'C:\envs\cmp_py38'
if (-not (Test-Path "$envDir\Scripts\python.exe")) { & uv venv $envDir --python 3.10 --python-preference only-managed }
if (-not (Test-Path "$root\envs\cmp_py38")) { cmd /c mklink /J "$root\envs\cmp_py38" $envDir | Out-Null }
$py = "$envDir\Scripts\python.exe"
& uv pip install --python $py torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128
Get-Content configs\requirements_lock_cmp_py38.txt | Where-Object { $_ -and $_ -notmatch '^(torch|torchvision|nvidia-|triton|mmcv)==' } |
    Set-Content "$root\tools\uv_cache\lock_cmp.txt" -Encoding ascii
& uv pip install --python $py -r "$root\tools\uv_cache\lock_cmp.txt"
$env:MMCV_WITH_OPS = '0'
& uv pip install --python $py setuptools wheel
& uv pip install --python $py --no-build-isolation mmcv==1.6.2
Step "import check"
& $py -c "import sys; sys.path.insert(0, r'$root\third_party\FoSp'); import torch, mmcv, mmseg; print('cmp ok', torch.__version__, mmcv.__version__, mmseg.__version__, torch.cuda.is_available())" 2>&1 | Tee-Object -Append $log
& "$root\envs\wfseg_py38\Scripts\python.exe" -c "import segment_anything; print('sam ok')" 2>&1 | Tee-Object -Append $log

# 5. queue
Step "queue jobs"
& "$root\envs\wfseg_py38\Scripts\python.exe" tools\scripts\add_analysis_jobs.py 2>&1 | Tee-Object -Append $log
Step "done"
