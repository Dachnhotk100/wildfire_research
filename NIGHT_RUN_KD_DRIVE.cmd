@echo off
rem Machine WITHOUT persistent disk (internet cafe): data from Google Drive, hourly checkpoint backup to Drive.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\scripts\night_run_kd.ps1" -Drive %*
