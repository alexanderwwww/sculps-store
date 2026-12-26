@echo off
rem Supercomputer X update helper: Chrome starts this (native messaging). Nothing may print to the screen here.
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0updater.ps1" %*
