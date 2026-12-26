# Supercomputer X: turns on automatic updates (Alex double-clicks "Install auto-update.bat" once, build 857).
# Copies the update helper next to his other app data, tells it where the extension folder is, and registers it with
# Chrome as a native messaging host (Chrome's docs: HKCU\Software\Google\Chrome\NativeMessagingHosts\<name>, default
# value = the full path of the host manifest; manifest fields name, description, path, type "stdio", allowed_origins).
# Written for Windows PowerShell 5.1 (what every Windows 10/11 has). The simulation runs this same file under pwsh on
# Linux with -InstallDir and -HostsDir (Chromium reads <profile>/NativeMessagingHosts there instead of the registry).
param([string]$InstallDir = "", [string]$HostsDir = "")
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$ext = (Resolve-Path (Join-Path $here '..')).Path
$info = Get-Content -Raw -Path (Join-Path $here 'host.json') | ConvertFrom-Json
$win = ($env:OS -eq 'Windows_NT')
if (-not $InstallDir) { $InstallDir = Join-Path $env:LOCALAPPDATA 'SupercomputerX' }
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
$utf8 = New-Object System.Text.UTF8Encoding($false)
function Write-Text($path, $text) { [System.IO.File]::WriteAllText($path, $text, $utf8) }

if (-not (Test-Path (Join-Path $ext 'manifest.json'))) { throw "no manifest.json in $ext : run this from inside the Supercomputer X folder" }
Copy-Item -Force -Path (Join-Path $here 'updater.ps1') -Destination (Join-Path $InstallDir 'updater.ps1')
if ($win) {
  Copy-Item -Force -Path (Join-Path $here 'host.bat') -Destination (Join-Path $InstallDir 'host.bat')
  $hostPath = Join-Path $InstallDir 'host.bat'
} else {
  $pwsh = (Get-Process -Id $PID).Path
  $hostPath = Join-Path $InstallDir 'host.sh'
  Write-Text $hostPath ("#!/bin/sh`nexec '" + $pwsh + "' -NoProfile -NonInteractive -File '" + (Join-Path $InstallDir 'updater.ps1') + "' `"`$@`"`n")
  & chmod 755 $hostPath
}
Write-Text (Join-Path $InstallDir 'config.json') ((@{ ext = $ext; id = $info.id; name = $info.name; installed = (Get-Date).ToString('s') } | ConvertTo-Json))
$manifest = [ordered]@{ name = $info.name; description = 'Supercomputer X update helper'; path = $hostPath; type = 'stdio'; allowed_origins = @("chrome-extension://$($info.id)/") }
$mpath = Join-Path $InstallDir ($info.name + '.json')
Write-Text $mpath ($manifest | ConvertTo-Json)
if ($win) {
  & reg.exe add ("HKCU\Software\Google\Chrome\NativeMessagingHosts\" + $info.name) /ve /t REG_SZ /d $mpath /f | Out-Null
  if ($LASTEXITCODE -ne 0) { throw "could not register the helper with Chrome (reg.exe exit $LASTEXITCODE)" }
}
if ($HostsDir) { New-Item -ItemType Directory -Force -Path $HostsDir | Out-Null; Copy-Item -Force -Path $mpath -Destination (Join-Path $HostsDir ($info.name + '.json')) }
Write-Host ""
Write-Host "  Supercomputer X: auto-update is ON." -ForegroundColor Green
Write-Host "  Every new build installs itself. You can close this window."
