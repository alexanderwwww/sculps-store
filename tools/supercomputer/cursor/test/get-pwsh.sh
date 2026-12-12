#!/bin/bash
# Prints a PowerShell to run the update helper's simulation with: pwsh on PATH, else PowerShell 7.4.6 for Linux from
# GitHub's release page (downloaded once into ~/.cache/pwsh-7.4.6; read 24 Nov 2026: the tarball runs here).
set -eu
if command -v pwsh >/dev/null 2>&1; then command -v pwsh; exit 0; fi
D="$HOME/.cache/pwsh-7.4.6"
if [ ! -x "$D/pwsh" ]; then
  mkdir -p "$D"
  curl -sSL -o "$D/p.tgz" https://github.com/PowerShell/PowerShell/releases/download/v7.4.6/powershell-7.4.6-linux-x64.tar.gz
  tar xzf "$D/p.tgz" -C "$D" && rm -f "$D/p.tgz" && chmod +x "$D/pwsh"
fi
echo "$D/pwsh"
