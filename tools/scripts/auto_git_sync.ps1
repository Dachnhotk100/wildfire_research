# Push training progress to GitHub every -IntervalMinutes (default 10), independent of queue_runner.py's
# own per-job-event commit/push (tools/scripts/queue_runner.py's report_and_commit). Needed because a long
# single training job (e.g. 50 epochs) does NOT hit a queue "event" until it finishes or crashes -- this
# script is the safety net that still syncs epochs.csv / run_meta.json mid-job, in case the rented machine
# gets stopped before the job itself ends.
#
# Run in its own PowerShell window alongside queue_runner.py:
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\scripts\auto_git_sync.ps1
# Or as a Windows Scheduled Task firing every 10 min (Task Scheduler -> Create Task -> Trigger: Repeat every
# 10 minutes -> Action: powershell.exe -NoProfile -ExecutionPolicy Bypass -File <this path> -Once), which
# survives a user logoff better than a window left open.
#
# ONLY syncs small text/metric files (reports/, logs, CSV, JSON). It does NOT touch model checkpoints
# (*.pt) -- those stay local only; see README "Pushing progress to GitHub" for why (GitHub has no room for
# repeatedly-changing multi-hundred-MB binaries, and .gitignore already excludes *_state.pt/*_last.pt).
param([int]$IntervalMinutes = 10, [switch]$Once)
$ErrorActionPreference = 'Continue'   # a failed push must not kill the loop
$root = (Resolve-Path (Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) '..\..')).Path
Set-Location $root

# Explicit allow-list, mirroring queue_runner.py's own git-tracked outputs -- NOT `git add -A`, so a
# stray large file (a manually-copied checkpoint, a dataset you forgot to .gitignore) is never swept in.
$paths = @('reports', 'configs/queue.json') + (Get-ChildItem experiments -Directory -ErrorAction SilentlyContinue |
    ForEach-Object { Get-ChildItem $_.FullName -Include *.csv, *.json, *.log -File -ErrorAction SilentlyContinue } |
    ForEach-Object { $_.FullName.Substring($root.Length + 1) })

function SyncOnce {
    git add -- $paths 2>$null
    $status = git status --porcelain
    if (-not $status) { Write-Host "$(Get-Date -Format HH:mm:ss)  nothing to sync"; return }
    git commit -q -m "[auto-sync] progress snapshot $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
    $push = git push 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "$(Get-Date -Format HH:mm:ss)  push failed (commit is still safe locally): $push"
    } else {
        Write-Host "$(Get-Date -Format HH:mm:ss)  pushed" -ForegroundColor Green
    }
}

if ($Once) { SyncOnce; exit 0 }
Write-Host "auto_git_sync: syncing every $IntervalMinutes min. Ctrl+C to stop." -ForegroundColor Cyan
while ($true) {
    SyncOnce
    Start-Sleep -Seconds ($IntervalMinutes * 60)
}
