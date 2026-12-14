# Google Drive <-> this machine, for a rented PC whose disk is wiped at shutdown (Windows PowerShell 5.1).
# Uses rclone (single portable exe, downloaded into tools\rclone\; config + Drive token stay in tools\rclone\,
# which is git-ignored and never pushed).
#
#   -Mode setup    download rclone if missing; create the Drive remote "gdrive" (a browser window asks you to log in)
#   -Mode pull     data: gdrive:wildfire_kd/data/protocol_P.zip -> data\protocol_P   (only if data\protocol_P is missing)
#                  optional old FoSp checkpoint: gdrive:wildfire_kd/data/FoSp_P_seed2077/*.pth -> experiments\FoSp_P_seed2077\
#   -Mode restore  checkpoints + teacher maps saved by an earlier session -> back onto this machine (resume)
#   -Mode backup   upload checkpoints (*.pt, latest.pth, best_*.pth) and teacher maps; only changed files are sent
#
# Drive layout (folder wildfire_kd in your My Drive):
#   wildfire_kd/data/protocol_P.zip                 <- you upload this ONCE (zip of the folder protocol_P)
#   wildfire_kd/data/FoSp_P_seed2077/*.pth          <- optional
#   wildfire_kd/backup/experiments/<exp>/...        <- written by -Mode backup
#   wildfire_kd/backup/teacher_maps/...             <- written by -Mode backup
param([Parameter(Mandatory = $true)][ValidateSet('setup', 'pull', 'restore', 'backup')][string]$Mode,
      [string]$Remote = 'gdrive', [string]$Folder = 'wildfire_kd')
$ErrorActionPreference = 'Continue'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$dir = Join-Path $root 'tools\rclone'
New-Item -ItemType Directory -Force $dir | Out-Null
$env:RCLONE_CONFIG = Join-Path $dir 'rclone.conf'
$rc = Join-Path $dir 'rclone.exe'
$base = "${Remote}:$Folder"
$common = @('--transfers', '4', '--retries', '5', '--low-level-retries', '20', '--stats-one-line', '--stats', '60s')

function Ensure-Rclone {
    if (Test-Path $rc) { return $true }
    Write-Host 'downloading rclone (portable) ...'
    $zip = Join-Path $dir 'rclone.zip'
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -UseBasicParsing 'https://downloads.rclone.org/rclone-current-windows-amd64.zip' -OutFile $zip
        Expand-Archive -Force $zip (Join-Path $dir 'x')
        $exe = Get-ChildItem (Join-Path $dir 'x') -Recurse -Filter rclone.exe | Select-Object -First 1
        Copy-Item $exe.FullName $rc -Force
        Remove-Item -Recurse -Force (Join-Path $dir 'x'), $zip
    } catch { Write-Warning "rclone download failed: $_"; return $false }
    return (Test-Path $rc)
}

function Has-Remote { return ((& $rc listremotes 2>$null) -contains "${Remote}:") }

switch ($Mode) {
    'setup' {
        if (-not (Ensure-Rclone)) { exit 1 }
        if (-not (Has-Remote)) {
            Write-Host 'A browser window will open: sign in to the Google account that owns the Drive, then allow rclone.' -ForegroundColor Yellow
            & $rc config create $Remote drive scope drive
        }
        if (-not (Has-Remote)) { Write-Warning 'Drive remote not configured'; exit 1 }
        & $rc mkdir "$base/backup"
        & $rc lsf "$base/data"
        "drive ready: $base"
    }
    'pull' {
        if (-not (Has-Remote)) { Write-Warning 'run -Mode setup first'; exit 1 }
        $data = Join-Path $root 'data\protocol_P'
        if (-not (Test-Path "$data\images\train")) {
            $tmp = Join-Path $root 'data\_download'
            New-Item -ItemType Directory -Force $tmp | Out-Null
            & $rc copy "$base/data/protocol_P.zip" $tmp @common
            $zip = Join-Path $tmp 'protocol_P.zip'
            if (-not (Test-Path $zip)) { Write-Warning "not found on Drive: $base/data/protocol_P.zip"; exit 1 }
            & tar -xf $zip -C (Join-Path $root 'data')
            if ($LASTEXITCODE -ne 0) { Expand-Archive -Force $zip (Join-Path $root 'data') }
            # accept a zip whose top folder has another name (e.g. made from data\protocol_P or one level higher)
            if (-not (Test-Path "$data\images\train")) {
                $hit = Get-ChildItem (Join-Path $root 'data') -Recurse -Directory -Filter train |
                       Where-Object { $_.Parent.Name -eq 'images' } | Select-Object -First 1
                if ($hit) { Move-Item $hit.Parent.Parent.FullName $data }
            }
            Remove-Item $zip -Force
        }
        if (Test-Path "$data\images\train") { "data at $data" } else { Write-Warning 'data still missing after unzip'; exit 1 }
        & $rc copy "$base/data/FoSp_P_seed2077" (Join-Path $root 'experiments\FoSp_P_seed2077') --include '*.pth' @common
    }
    'restore' {
        if (-not (Has-Remote)) { Write-Warning 'run -Mode setup first'; exit 1 }
        & $rc copy "$base/backup/experiments" (Join-Path $root 'experiments') --update @common
        & $rc copy "$base/backup/teacher_maps" (Join-Path $root 'data\teacher_maps') --update @common
        'restore done'
    }
    'backup' {
        if (-not (Test-Path $rc) -or -not (Has-Remote)) { exit 0 }   # Drive not set up: nothing to do
        # only the experiments of this study (old runs are already in git); per folder: first matching rule wins
        $kd = Get-ChildItem (Join-Path $root 'experiments') -Directory |
              Where-Object { $_.Name -match '^(FoSp_P_oof_|A0rerun_|KD_|A0_mb4_|A2_mb4_|A3_mb4_|A4a_mb4_|A4b_mb4_|A5_mb4_|AT_mb4_)' }
        foreach ($d in $kd) {
            & $rc copy $d.FullName "$base/backup/experiments/$($d.Name)" --update `
                --filter '+ *.pt' --filter '+ latest.pth' --filter '+ best_*.pth' --filter '+ *.log.json' `
                --filter '+ epochs.csv' --filter '+ summary.json' --filter '+ run_meta.json' --filter '- *' @common
        }
        if (Test-Path (Join-Path $root 'data\teacher_maps')) {
            & $rc copy (Join-Path $root 'data\teacher_maps') "$base/backup/teacher_maps" --update @common
        }
        "backup done $(Get-Date -Format s)"
    }
}
