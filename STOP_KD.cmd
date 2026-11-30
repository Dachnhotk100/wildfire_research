@echo off
rem Safe stop before shutting the PC down: waits for the next checkpoint, stops training, stops the heartbeat, pushes.
echo. > "%~dp0reports\HEARTBEAT_STOP"
call "%~dp0stop.cmd" %1
echo Dang sao luu checkpoint len Google Drive (neu da cai)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\scripts\drive_sync.ps1" -Mode backup
git -C "%~dp0." add -A
git -C "%~dp0." commit -q -m "[kd] stopped on %COMPUTERNAME%"
git -C "%~dp0." push
echo Da dung va da day len GitHub. Co the tat may va rut SSD.
pause
