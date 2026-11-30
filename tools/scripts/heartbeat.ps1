# Hardware heartbeat for unattended runs on a rented / volatile machine (Windows PowerShell 5.1 compatible).
# Every -IntervalSec seconds appends one line to reports\heartbeat\hb_<PC>_<start>.csv:
#   GPU temperature / load / VRAM / power / SM clock / throttle reasons, CPU load, RAM, free disk on the repo drive,
#   the experiment currently trained (reports\queue_status.json) and its newest log line age.
# Every -PushEveryMin minutes commits the heartbeat + small progress files (queue status, mmseg *.log.json,
# PIDNet epochs.csv) and pushes to GitHub, so progress is visible remotely even if the machine is wiped.
# Every -BackupEveryMin minutes starts tools\scripts\drive_sync.ps1 -Mode backup in the background (checkpoints ->
# Google Drive) if Drive was set up; never two backups at once.
# Stop: create reports\HEARTBEAT_STOP (STOP_KD.cmd does this).
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\scripts\heartbeat.ps1 [-IntervalSec 60] [-PushEveryMin 30]
param([int]$IntervalSec = 60, [int]$PushEveryMin = 30, [int]$BackupEveryMin = 60)
$ErrorActionPreference = 'Continue'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$dir = Join-Path $root 'reports\heartbeat'
New-Item -ItemType Directory -Force $dir | Out-Null
$stopFlag = Join-Path $root 'reports\HEARTBEAT_STOP'
Remove-Item $stopFlag -ErrorAction SilentlyContinue
$csv = Join-Path $dir ("hb_{0}_{1}.csv" -f $env:COMPUTERNAME, (Get-Date -Format 'yyyyMMdd_HHmm'))
$cols = 'time,gpu_name,gpu_temp_c,gpu_util_pct,vram_used_mib,vram_total_mib,power_w,power_limit_w,sm_clock_mhz,' +
        'throttle,cpu_pct,ram_used_gb,ram_total_gb,disk_free_gb,current_exp,log_age_min,warning'
Set-Content -Path $csv -Value $cols -Encoding ascii
$git = (Get-Command git -ErrorAction SilentlyContinue)
if (-not $git -and (Test-Path "$root\tools\mingit\cmd\git.exe")) { $git = Get-Item "$root\tools\mingit\cmd\git.exe" }
$gitExe = if ($git) { $git.Source } else { $null }
if (-not $gitExe -and $git) { $gitExe = $git.FullName }
$drive = (Split-Path -Qualifier $root).TrimEnd(':')
$lastPush = Get-Date
$idle = 0
$lastBackup = Get-Date
# keep Windows from sleeping while this heartbeat runs (ES_CONTINUOUS | ES_SYSTEM_REQUIRED); no admin rights needed
try {
    Add-Type -Namespace Wf -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
    [Wf.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null
} catch { Write-Warning "could not disable sleep: $_" }

function Query-Gpu {
    $f1 = 'name,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw,power.limit,clocks.sm'
    $g = (& nvidia-smi "--query-gpu=$f1" --format=csv,noheader,nounits 2>$null | Select-Object -First 1)
    if (-not $g) { return @('NO_GPU_RESPONSE', '', '', '', '', '', '', '', '') }
    $parts = @($g.Split(',') | ForEach-Object { $_.Trim() })
    # field name differs between driver generations: try the new one, then the old one
    $t = (& nvidia-smi --query-gpu=clocks_event_reasons.active --format=csv,noheader 2>$null | Select-Object -First 1)
    if (-not $t -or $t -match 'not a valid field|Field') {
        $t = (& nvidia-smi --query-gpu=clocks_throttle_reasons.active --format=csv,noheader 2>$null | Select-Object -First 1)
    }
    return $parts + @("$t".Trim())
}

function Push-Progress([string]$msg) {
    if (-not $gitExe -or -not (Test-Path "$root\.git")) { return }
    for ($i = 0; $i -lt 3; $i++) {
        if (Test-Path "$root\.git\index.lock") { Start-Sleep -Seconds 20; continue }   # queue runner is committing
        & $gitExe -C $root add -- 'reports/heartbeat' 'reports/queue_status.json' 'reports/kd' `
            ':(glob)experiments/**/*.log.json' ':(glob)experiments/**/epochs.csv' 2>$null
        & $gitExe -C $root commit -q -m "[heartbeat] $msg" 2>$null
        & $gitExe -C $root push -q 2>$null
        return
    }
}

while (-not (Test-Path $stopFlag)) {
    $g = Query-Gpu
    $cpu = (Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average
    $os = Get-CimInstance Win32_OperatingSystem
    $ramTot = [math]::Round($os.TotalVisibleMemorySize / 1MB, 1)
    $ramUsed = [math]::Round(($os.TotalVisibleMemorySize - $os.FreePhysicalMemory) / 1MB, 1)
    $free = [math]::Round((Get-PSDrive -Name $drive).Free / 1GB, 1)
    $exp = ''
    try { $exp = (Get-Content "$root\reports\queue_status.json" -Raw | ConvertFrom-Json).current_exp } catch {}
    $age = ''
    if ($exp) {
        $newest = Get-ChildItem "$root\experiments\$exp" -File -ErrorAction SilentlyContinue |
                  Where-Object { $_.Name -match '\.log$|\.log\.json$|epochs\.csv$' } |
                  Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if ($newest) { $age = [math]::Round(((Get-Date) - $newest.LastWriteTime).TotalMinutes, 1) }
    }
    $warn = @()
    if ($g[1] -match '^\d+$' -and [int]$g[1] -ge 85) { $warn += 'GPU_HOT' }
    if ($free -lt 10) { $warn += 'DISK_LOW' }
    if ($exp -and $g[2] -match '^\d+$' -and [int]$g[2] -lt 5) { $idle++ } else { $idle = 0 }
    if ($idle -ge 5) { $warn += 'GPU_IDLE_WHILE_TRAINING' }
    if ($age -ne '' -and [double]$age -gt 60) { $warn += 'LOG_STALE_60MIN' }
    $row = @((Get-Date -Format 's')) + ($g | ForEach-Object { "$_".Replace(',', ';') }) +
           @($cpu, $ramUsed, $ramTot, $free, $exp, $age, ($warn -join ';'))
    Add-Content -Path $csv -Value ($row -join ',') -Encoding ascii
    if (((Get-Date) - $lastPush).TotalMinutes -ge $PushEveryMin) {
        Push-Progress ("{0} {1} GPU {2}C {3}% {4}" -f $env:COMPUTERNAME, $exp, $g[1], $g[2], ($warn -join ';'))
        $lastPush = Get-Date
    }
    if (((Get-Date) - $lastBackup).TotalMinutes -ge $BackupEveryMin) {
        $busy = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'drive_sync\.ps1' }
        if (-not $busy) {
            Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                "`"$root\tools\scripts\drive_sync.ps1`"", '-Mode', 'backup' `
                -RedirectStandardOutput "$dir\drive_backup_last.log" -RedirectStandardError "$dir\drive_backup_last.err"
        }
        $lastBackup = Get-Date
    }
    Start-Sleep -Seconds $IntervalSec
}
Push-Progress 'heartbeat stopped'
