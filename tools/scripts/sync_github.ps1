# Copy the publishable part of the project into the local GitHub clone (D:\wildfire_research_github).
# Not published: datasets (licensed, ~1.4 GB), Python envs, third-party code (cloned from its own repos at fixed
# commits), files > 100 MB (GitHub limit), intermediate checkpoints, paper PDFs/full-text extracts (copyright),
# dataset images (d4_* figures, demo images) and personal files (CVs).
param([string]$Clone = 'D:\wildfire_research_github')
$ErrorActionPreference = 'Stop'
$src = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path "$Clone\.git")) { throw "$Clone is not a git clone" }

function RC([string]$rel, [string[]]$extra = @()) {
    $rcArgs = @("$src\$rel", "$Clone\$rel", '/E', '/NFL', '/NDL', '/NJH', '/NJS', '/NP', '/R:1', '/W:1') + $extra
    & robocopy @rcArgs | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed for $rel ($LASTEXITCODE)" }
}
foreach ($d in 'research_extension', 'configs', 'tools\scripts', 'data\manifests', 'checkpoints\pidnet_imagenet_converted') {
    RC $d @('/XD', '__pycache__')
}
RC 'reports' @('/XF', 'd4_train_batch.png', 'd4_valid_batch.png', 'QUEUE_PAUSE', '~$*')
RC 'demo' @('/XD', 'output', 'images', '__pycache__')
RC 'experiments' @('/XF', '*.pt', '*.pth', '/XD', '_smoke')
# trained weights small enough for GitHub (< 100 MB): every PIDNet-S run, primary checkpoint (best val mIoU)
Get-ChildItem "$src\experiments" -Recurse -Filter '*_miou.pt' | Where-Object { $_.FullName -notmatch '_smoke|E0_try1' } |
    ForEach-Object {
        $rel = $_.FullName.Substring($src.Length + 1)
        New-Item -ItemType Directory -Force (Split-Path "$Clone\$rel") | Out-Null
        Copy-Item $_.FullName "$Clone\$rel" -Force
    }
New-Item -ItemType Directory -Force "$Clone\paper" | Out-Null
Copy-Item "$src\paper\README.md" "$Clone\paper\" -Force
foreach ($f in 'train.cmd', 'stop.cmd', 'watch.cmd', 'TONG_HOP_DU_AN.md', 'thamdinh_novelty_hybrid_sam_fosp_pidnet.md',
               'HANDOFF.md') {
    Copy-Item "$src\$f" $Clone -Force
}
RC 'docs'   # sanitized chat transcript (tools/scripts/export_chat.py)
$big = Get-ChildItem $Clone -Recurse -File | Where-Object { $_.FullName -notmatch '\\.git\\' -and $_.Length -gt 95MB }
if ($big) { throw "files too large for GitHub: $($big.FullName -join ', ')" }
"synced; working tree {0:N1} MB" -f ((Get-ChildItem $Clone -Recurse -File | Where-Object { $_.FullName -notmatch '\\.git\\' } |
    Measure-Object Length -Sum).Sum / 1MB)
