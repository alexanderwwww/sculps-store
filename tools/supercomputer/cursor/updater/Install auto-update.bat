@echo off
rem Supercomputer X: turns on automatic updates. Double-click once. Nothing else to do after this.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0updater\install.ps1"
echo.
pause
