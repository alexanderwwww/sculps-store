#!/bin/bash
# Builds the autopilot cursor zip and proves it first. Nothing is zipped unless every check passes.
#   tools/supercomputer/cursor/pack.sh [shotsDir]     (CU_BUILD=<n> CU_UPDATE_URL=<url of version.json> optional;
#   REAL=1 also re-runs the signed-out proof on the real pro.kraken.com)
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
SHOTS="${1:-$HERE/dist/shots}"
fail() { printf 'FAIL  %s\n' "$1" >&2; exit 1; }
ok() { printf '  ok  %s\n' "$1"; }
export CU_BUILD="${CU_BUILD:-1}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
( cd "$HERE" && node --test test/unit.test.mjs test/glide.test.mjs test/line.test.mjs test/bridge.test.mjs >"$T/unit.log" 2>&1 ) || { cat "$T/unit.log"; fail "unit tests"; }
ok "unit tests (guard refusals, parsers, contract, background bridge): $(grep -E '^# pass' "$T/unit.log")"
( cd "$HERE/../../daytrader" && node --test test/line.test.mjs >"$T/line.log" 2>&1 ) || { cat "$T/line.log"; fail "agent line v7 tests"; }
ok "agent line v7 (per-id answers, long-poll, host-less -> background): $(grep -E '^# pass' "$T/line.log")"
( cd "$HERE" && node test/sim-bridge.mjs >"$T/sim.log" 2>&1 ) || { cat "$T/sim.log"; fail "bridge simulation"; }
ok "simulation (local worker + Chromium + a really frozen tab): $(grep -c '^  ok' "$T/sim.log") checks"
if [ "${REAL:-0}" = 1 ]; then ( cd "$HERE" && node test/real-probe.mjs "$HERE/proof" >"$T/real.log" 2>&1 ) || { cat "$T/real.log"; fail "real pro.kraken.com proof"; }; ok "real pro.kraken.com (signed out): $(grep -c '^  ok' "$T/real.log") checks"; fi
CU_LINE_BASE=http://127.0.0.1:9/agent node "$HERE/build.mjs" "$T/test-ext" --test >/dev/null || fail "test build"
( cd "$HERE" && node test/e2e.mjs "$T/test-ext" "$SHOTS" >"$T/e2e.log" 2>&1 ) || { cat "$T/e2e.log"; fail "end-to-end test"; }
ok "end to end on the stand-in Prop page: $(grep -c '^  ok' "$T/e2e.log") checks, screenshots in $SHOTS"
X="$T/supercomputer-autopilot"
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
( cd "$HERE" && node test/release-launch.mjs "$M" "$SHOTS" ) || fail "release did not start from the zip"
ok "unzipped into a path with spaces: manifest, scripts, icons check out; it starts in Chromium on the real pro.kraken.com"
mkdir -p "$HERE/dist"; Z="$HERE/dist/supercomputer-autopilot-build-$CU_BUILD.zip"; cp "$T/cu.zip" "$Z"
printf '{"build":"%s","zip":"%s","notes":""}\n' "$CU_BUILD" "${CU_ZIP_URL:-supercomputer-autopilot-build-$CU_BUILD.zip}" > "$HERE/dist/version.json"
rm -rf "$SHOTS/.profile" "$SHOTS/.release-profile"
echo "built $Z (build $CU_BUILD)"
