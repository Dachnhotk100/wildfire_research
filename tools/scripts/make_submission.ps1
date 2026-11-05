# Build the submission archive <Id>.zip = { report PDF, project code (incl. unmodified third-party code), full dataset }.
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\scripts\make_submission.ps1 [-Id 2386400013] [-OutDir D:\]
param([string]$Id = '2386400013', [string]$OutDir = 'D:\', [string]$Report = 'BaoCao_PhanDoanKhoiChayRung_TheoMau.pdf')
$ErrorActionPreference = 'Stop'
$src = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$stage = Join-Path $OutDir $Id
if (Test-Path $stage) { throw "$stage already exists" }
New-Item -ItemType Directory $stage | Out-Null

function RC([string]$from, [string]$to, [string[]]$extra = @()) {
    $rcArgs = @($from, $to, '/E', '/NFL', '/NDL', '/NJH', '/NJS', '/NP', '/R:1', '/W:1') + $extra
    & robocopy @rcArgs | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed: $from ($LASTEXITCODE)" }
}
Copy-Item "$src\$Report" $stage
# code
$code = "$stage\code"
foreach ($d in 'research_extension', 'configs', 'tools\scripts') { RC "$src\$d" "$code\$d" @('/XD', '__pycache__') }
RC "$src\demo" "$code\demo" @('/XD', 'output', '__pycache__')
RC "$src\third_party" "$code\third_party" @('/XD', '.git', '__pycache__', 'work_dirs')
foreach ($f in 'train.cmd', 'stop.cmd', 'watch.cmd') { Copy-Item "$src\$f" $code }
Copy-Item "$src\tools\scripts\setup_new_machine.ps1" $code
# data: Protocol P split (as used for training/validation/test) + original sources (per-source test sets) + manifests
foreach ($d in 'data\protocol_P', 'data\raw\bff', 'data\raw\aifm', 'data\manifests') { RC "$src\$d" "$stage\$d" }

$files = Get-ChildItem $stage -Recurse -File
"staged {0} files, {1:N2} GB" -f $files.Count, (($files | Measure-Object Length -Sum).Sum / 1GB)
$zip = Join-Path $OutDir "$Id.zip"
& tar.exe -a -c -f $zip --options zip:compression=store -C $OutDir $Id
if ($LASTEXITCODE) { throw "zip failed" }
"zip: $zip ({0:N2} GB)" -f ((Get-Item $zip).Length / 1GB)
