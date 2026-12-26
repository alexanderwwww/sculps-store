# Supercomputer X update helper (native messaging host, build 857). Chrome starts it for one message and reads one answer.
# Protocol (Chrome docs): each message is UTF-8 JSON preceded by its 32-bit length in native byte order, on stdin/stdout
# (raw streams here, never text mode). Nothing else may be written to stdout.
#   {type:"ping"}                               -> {ok, ext, version}
#   {type:"update", build, from, url, sha256}   -> download, check SHA-256, unpack, check the manifest, back up the folder,
#                                                  copy the new files over it, check every file; any failure puts the old
#                                                  folder back -> {ok, build, backup} | {ok:false, error, restored}
#   {type:"rollback"}                           -> the folder from the last backup goes back -> {ok, build}
# Written for Windows PowerShell 5.1; the simulation runs the same file under pwsh on Linux.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch {}
$stdin = [Console]::OpenStandardInput()
$stdout = [Console]::OpenStandardOutput()
$here = $PSScriptRoot
$work = Join-Path $here 'work'
$utf8 = New-Object System.Text.UTF8Encoding($false)

function Read-Message {
  $lb = New-Object byte[] 4; $n = 0
  while ($n -lt 4) { $r = $stdin.Read($lb, $n, 4 - $n); if ($r -le 0) { return $null }; $n += $r }
  $len = [BitConverter]::ToInt32($lb, 0)
  $buf = New-Object byte[] $len; $n = 0
  while ($n -lt $len) { $r = $stdin.Read($buf, $n, $len - $n); if ($r -le 0) { break }; $n += $r }
  return ($utf8.GetString($buf, 0, $n) | ConvertFrom-Json)
}
function Send-Message($o) {
  $b = $utf8.GetBytes(($o | ConvertTo-Json -Compress -Depth 6))
  $stdout.Write([BitConverter]::GetBytes([int]$b.Length), 0, 4); $stdout.Write($b, 0, $b.Length); $stdout.Flush()
}
function Log($t) { try { Add-Content -Path (Join-Path $here 'updater.log') -Value ((Get-Date).ToString('s') + ' ' + $t) } catch {} }
function Read-Json($p) { return (Get-Content -Raw -Path $p | ConvertFrom-Json) }

$cfg = Read-Json (Join-Path $here 'config.json')
$ext = $cfg.ext

# every file the manifest needs must be there (a half zip must never replace a working folder)
function Test-Folder($dir, $build) {
  $m = Read-Json (Join-Path $dir 'manifest.json')
  if ($build -and $m.version_name -ne ('build ' + $build)) { throw ('the zip is ' + $m.version_name + ', not build ' + $build) }
  $need = @($m.background.service_worker)
  foreach ($cs in $m.content_scripts) { $need += $cs.js }
  foreach ($p in $m.icons.PSObject.Properties) { $need += $p.Value }
  if ($m.action.default_popup) { $need += $m.action.default_popup }
  foreach ($f in $need) { if (-not (Test-Path -LiteralPath (Join-Path $dir $f))) { throw ('the new build is missing ' + $f) } }
  return $m
}
function Clear-Folder($dir) { Get-ChildItem -LiteralPath $dir -Force | Remove-Item -Recurse -Force }
function Copy-Folder($from, $to) { Get-ChildItem -LiteralPath $from -Force | Copy-Item -Destination $to -Recurse -Force }
function Hash-Of($p) { return (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLower() }
function Same-Files($a, $b) {
  $base = (Resolve-Path -LiteralPath $a).Path
  foreach ($f in Get-ChildItem -LiteralPath $a -Recurse -File -Force) {
    $rel = $f.FullName.Substring($base.Length).TrimStart('\', '/')
    $o = Join-Path $b $rel
    if (-not (Test-Path -LiteralPath $o)) { throw ('missing after copy: ' + $rel) }
    if ((Hash-Of $f.FullName) -ne (Hash-Of $o)) { throw ('different after copy: ' + $rel) }
  }
}
function Restore-From($backup) { Clear-Folder $ext; Copy-Folder $backup $ext; Same-Files $backup $ext }

function Do-Update($msg) {
  if (Test-Path $work) { Remove-Item -Recurse -Force $work }
  New-Item -ItemType Directory -Force -Path $work | Out-Null
  $zip = Join-Path $work 'new.zip'
  Invoke-WebRequest -UseBasicParsing -Uri $msg.url -OutFile $zip
  $sha = Hash-Of $zip
  if ($sha -ne ([string]$msg.sha256).ToLower()) { throw ('the zip failed its SHA-256 check (got ' + $sha + ')') }
  $unz = Join-Path $work 'unz'
  Expand-Archive -LiteralPath $zip -DestinationPath $unz -Force
  $unzFull = (Resolve-Path -LiteralPath $unz).Path
  foreach ($f in Get-ChildItem -LiteralPath $unz -Recurse -Force) { if (-not $f.FullName.StartsWith($unzFull)) { throw 'the zip has a path outside its folder' } }
  $man = Get-ChildItem -LiteralPath $unz -Recurse -Filter 'manifest.json' -File | Sort-Object { $_.FullName.Length } | Select-Object -First 1
  if (-not $man) { throw 'no manifest.json in the zip' }
  $stage = $man.DirectoryName
  $new = Test-Folder $stage ([string]$msg.build)
  # the folder this helper was installed for must be THIS extension (same key) before anything in it is touched
  $old = Read-Json (Join-Path $ext 'manifest.json')
  if (-not $old.key -or $old.key -ne $new.key) { throw 'the extension folder is not Supercomputer X (key differs): nothing touched' }
  $backup = Join-Path $here ('backup-' + ($old.version_name -replace '[^0-9A-Za-z]', ''))
  if (Test-Path $backup) { Remove-Item -Recurse -Force $backup }
  New-Item -ItemType Directory -Force -Path $backup | Out-Null
  Copy-Folder $ext $backup; Same-Files $ext $backup
  try { Clear-Folder $ext; Copy-Folder $stage $ext; Same-Files $stage $ext; Test-Folder $ext ([string]$msg.build) | Out-Null }
  catch { $why = $_.Exception.Message; try { Restore-From $backup; $r = $true } catch { $r = $false }; Log ('update failed: ' + $why + ' restored=' + $r); return @{ ok = $false; error = $why; restored = $r } }
  [System.IO.File]::WriteAllText((Join-Path $here 'last.json'), (@{ backup = $backup; from = $old.version_name; to = $new.version_name; at = (Get-Date).ToString('s') } | ConvertTo-Json), $utf8)
  # the helper updates itself from the new folder (PowerShell has read this whole script already)
  $nu = Join-Path $ext 'updater/updater.ps1'; if (Test-Path $nu) { Copy-Item -Force $nu (Join-Path $here 'updater.ps1') }
  Remove-Item -Recurse -Force $work
  Log ('updated ' + $old.version_name + ' -> ' + $new.version_name)
  return @{ ok = $true; build = [string]$msg.build; from = $old.version_name; backup = $backup }
}
function Do-Rollback {
  $last = Read-Json (Join-Path $here 'last.json')
  if (-not (Test-Path $last.backup)) { throw 'no backup to go back to' }
  Restore-From $last.backup
  $m = Read-Json (Join-Path $ext 'manifest.json')
  Log ('rolled back to ' + $m.version_name)
  return @{ ok = $true; build = ($m.version_name -replace '^build ', '') }
}

try {
  $msg = Read-Message
  if ($null -eq $msg) { exit 0 }
  switch ($msg.type) {
    'ping' { Send-Message @{ ok = $true; ext = $ext; version = 1; ps = $PSVersionTable.PSVersion.ToString() } }
    'update' { Send-Message (Do-Update $msg) }
    'rollback' { Send-Message (Do-Rollback) }
    default { Send-Message @{ ok = $false; error = ('unknown ' + $msg.type) } }
  }
} catch { Log ('error: ' + $_.Exception.Message); try { Send-Message @{ ok = $false; error = $_.Exception.Message } } catch {} }
