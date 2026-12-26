#!/bin/bash
# Builds the Supercomputer X zip and proves it first. Nothing is zipped unless every check passes.
# Build 857+: also the served page agent (sim-x), the self-update through the real helper (sim-update, needs PowerShell:
# test/get-pwsh.sh fetches one), the phone page (sim-pad); writes the release the daytrader worker serves (../../daytrader/x).
#   tools/supercomputer/cursor/pack.sh [shotsDir]     (CU_BUILD=<n> CU_UPDATE_URL=<url of version.json> optional;
#   REAL=1 also re-runs the signed-out proof on the real pro.kraken.com)
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
SHOTS="${1:-$HERE/dist/shots}"
fail() { printf 'FAIL  %s\n' "$1" >&2; exit 1; }
ok() { printf '  ok  %s\n' "$1"; }
export CU_BUILD="${CU_BUILD:-1}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
( cd "$HERE" && node --test test/unit.test.mjs test/glide.test.mjs test/line.test.mjs test/bridge.test.mjs test/x.test.mjs >"$T/unit.log" 2>&1 ) || { cat "$T/unit.log"; fail "unit tests"; }
ok "unit tests (guard, parsers, contract, bridge, trading windows vs schedule.py, X Scalper, timeframes, page agent, self-update): $(grep -E '^# pass' "$T/unit.log")"
rc=0; ( cd "$HERE/../pine" && node compare.mjs >"$T/cmp.log" 2>&1 ) || rc=$?
if [ $rc = 1 ]; then cat "$T/cmp.log"; fail "X Scalper JS and Python ports disagree"; fi
ok "X Scalper JS vs Python port: $(tail -1 "$T/cmp.log")"
( cd "$HERE/../../daytrader" && node --test test/line.test.mjs >"$T/line.log" 2>&1 ) || { cat "$T/line.log"; fail "agent line v7 tests"; }
ok "agent line v7 (per-id answers, long-poll, host-less -> background): $(grep -E '^# pass' "$T/line.log")"
( cd "$HERE" && node test/sim-bridge.mjs >"$T/sim.log" 2>&1 ) || { cat "$T/sim.log"; fail "bridge simulation"; }
ok "simulation (local worker + Chromium + a really frozen tab): $(grep -c '^  ok' "$T/sim.log") checks"
( cd "$HERE" && node test/sim-pad.mjs >"$T/pad.log" 2>&1 ) || { cat "$T/pad.log"; fail "phone controller simulation"; }
ok "phone controller (iPhone + laptop Chromium): $(grep -c '^  ok' "$T/pad.log") checks"
( cd "$HERE" && node test/sim-x.mjs "$SHOTS" >"$T/x.log" 2>&1 ) || { cat "$T/x.log"; fail "page agent + X Scalper simulation"; }
ok "served page agent v1->v2->v3, X Scalper on every timeframe, popup: $(grep -c '^  ok' "$T/x.log") checks"
PWSH="${PWSH:-$("$HERE/test/get-pwsh.sh")}"; export PWSH
( cd "$HERE" && node test/sim-update.mjs >"$T/upd.log" 2>&1 ) || { cat "$T/upd.log"; fail "self-update simulation"; }
ok "self-update 857->858 through the real helper, corrupted zips refused, rollback: $(grep -c '^  ok' "$T/upd.log") checks"
if [ "${REAL:-0}" = 1 ]; then ( cd "$HERE" && node test/real-probe.mjs "$HERE/proof" >"$T/real.log" 2>&1 ) || { cat "$T/real.log"; fail "real pro.kraken.com proof"; }; ok "real pro.kraken.com (signed out): $(grep -c '^  ok' "$T/real.log") checks"; fi
CU_LINE_BASE=http://127.0.0.1:9/agent node "$HERE/build.mjs" "$T/test-ext" --test >/dev/null || fail "test build"
( cd "$HERE" && node test/e2e.mjs "$T/test-ext" "$SHOTS" >"$T/e2e.log" 2>&1 ) || { cat "$T/e2e.log"; fail "end-to-end test"; }
ok "end to end on the stand-in Prop page: $(grep -c '^  ok' "$T/e2e.log") checks, screenshots in $SHOTS"
X="$T/supercomputer-autopilot"   # the folder name inside the zip stays: Alex unzips over the same folder
node "$HERE/build.mjs" "$X" >/dev/null || fail "release build"
# the release touches Kraken only through the page: no API keys, no private API, no order endpoint
if grep -l -E "/0/private|AddOrder|CancelOrder|sendorder|API-Sign|API-Key" -r "$X"; then fail "exchange API code in the bundle"; fi
ok "no exchange API: it only drives Kraken's own page"
if grep -l -i -E "gmgn|ultracursor|aquarius|wand|depop|127\.0\.0\.1|__fake|STAND-IN" -r "$X"; then fail "another app's name, the test address or test code is in the release"; fi
ok "no other app's name, no test address or test hook in the release"
( cd "$T" && zip -qr "$T/cu.zip" supercomputer-autopilot )
C="$T/unzipped here"; mkdir -p "$C"; ( cd "$C" && unzip -q "$T/cu.zip" ); M="$C/supercomputer-autopilot"
node -e 'const m=JSON.parse(require("fs").readFileSync(process.argv[1]));const cs=m.content_scripts;if(m.manifest_version!==3||m.version_name!=="build "+process.argv[2]||cs[0].matches.join()!=="https://pro.kraken.com/*"||cs[1].matches.join()!=="https://supercomputer-office.gardenbuddystore.workers.dev/*")process.exit(1)' "$M/manifest.json" "$CU_BUILD" || fail "manifest"
node --check "$M/kraken.js" || fail "kraken.js parse"; node --check "$M/office.js" || fail "office.js parse"
cp "$M/background.js" "$T/bg.mjs"; node --check "$T/bg.mjs" || fail "background.js parse"
for n in 16 32 48 128; do [ -f "$M/icon-$n.png" ] || fail "icon $n missing"; done
for f in popup.html popup.js "Install auto-update.bat" updater/install.ps1 updater/updater.ps1 updater/host.bat updater/host.json; do [ -f "$M/$f" ] || fail "$f missing"; done
node --check "$M/popup.js" || fail "popup.js parse"
node -e 'const m=JSON.parse(require("fs").readFileSync(process.argv[1]));const k=JSON.parse(require("fs").readFileSync(process.argv[2]));if(m.name!=="Supercomputer X"||m.key!==k.key||!m.permissions.includes("nativeMessaging")||m.action.default_popup!=="popup.html")process.exit(1)' "$M/manifest.json" "$HERE/ext-key.json" || fail "manifest name/key/popup"
( cd "$HERE" && node test/release-launch.mjs "$M" "$SHOTS" ) || fail "release did not start from the zip"
ok "unzipped into a path with spaces: manifest, scripts, icons check out; it starts in Chromium on the real pro.kraken.com"
mkdir -p "$HERE/dist"; ZN="supercomputer-x-build-$CU_BUILD.zip"; Z="$HERE/dist/$ZN"; cp "$T/cu.zip" "$Z"
SHA="$(sha256sum "$Z" | cut -d' ' -f1)"; SIZE="$(stat -c %s "$Z")"
printf '{"build":"%s","zip":"%s","sha256":"%s","size":%s}\n' "$CU_BUILD" "$ZN" "$SHA" "$SIZE" > "$HERE/dist/version.json"
# the release the daytrader worker serves at /x/ext/ (published when the worker is deployed)
cp "$Z" "$HERE/../../daytrader/x/ext.zip"; cp "$HERE/dist/version.json" "$HERE/../../daytrader/x/ext.json"
rm -rf "$SHOTS/.profile" "$SHOTS/.release-profile"
echo "built $Z (build $CU_BUILD)"
