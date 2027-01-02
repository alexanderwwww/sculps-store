#!/bin/bash
# Builds lens and proves it first. Nothing is zipped or published unless every check passes.
#   tools/lens/pack.sh              tests + zip to dist/lens.zip
#   tools/lens/pack.sh --publish    ... then the zip goes to R2 (kerberos /media link) and version.json + engine.js go to lens.gardenbuddystore.workers.dev
#   tools/lens/pack.sh --engine     engine-only update (installs update themselves, no zip for Alex): tests, then engine.js + version.json
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"; MODE="${1:-}"
BASE="https://lens.gardenbuddystore.workers.dev"; MEDIA="https://kerberos.gardenbuddystore.workers.dev/media"
SHOTS="${LENS_SHOTS:-$HERE/dist/shots}"
fail() { printf 'FAIL  %s\n' "$1" >&2; exit 1; }
ok() { printf '  ok  %s\n' "$1"; }
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
SHELL_BUILD=$(grep -oE 'SHELL_BUILD = [0-9]+' "$HERE/ext/background.js" | grep -oE '[0-9]+')
ENGINE_BUILD=$(grep -oE 'LENS_BUILD = [0-9]+' "$HERE/ext/lens.js" | grep -oE '[0-9]+')
grep -q "\"version_name\": \"build $SHELL_BUILD\"" "$HERE/ext/manifest.json" || fail "manifest version_name is not build $SHELL_BUILD"
# the pattern memory is chartread's (25 MB, kept once in git under tools/chartread/ext/memory): copied in, never a second copy in git
[ -s "$HERE/ext/memory/mem.bin" ] || cp -r "$HERE/../chartread/ext/memory" "$HERE/ext/"
[ -s "$HERE/ext/memory/mem.bin" ] && [ -s "$HERE/ext/memory/mem.json" ] || fail "pattern memory missing (tools/chartread/ext/memory)"
cmp -s "$HERE/ext/memory/mem.bin" "$HERE/../chartread/ext/memory/mem.bin" || fail "ext/memory differs from chartread's memory the path record was measured on"
grep -q '"Ns":\[' "$HERE/ext/lens.js" || fail "the measured path record is not in lens.js (memory/inject.py)"
for f in core.js path.js setups.js lens.js panel.js content.js; do node --check "$HERE/ext/$f" || fail "parse $f"; done
cp "$HERE/ext/background.js" "$T/bg.mjs"; node --check "$T/bg.mjs" || fail "background parse"
( cd "$HERE" && node --test test/unit.test.mjs >"$T/unit.log" 2>&1 ) || { cat "$T/unit.log"; fail "unit tests"; }
grep -q '^# skipped 0' "$T/unit.log" || fail "a unit test was skipped"
ok "unit tests: $(grep -E '^# pass' "$T/unit.log") (path math, chart grid, names, BTC trade plan, engine bundle, measured record)"
python3 "$HERE/test/setups_dump.py" "$T/py.json" >/dev/null || fail "bearshorts.py dump"
( cd "$HERE" && node test/setups.parity.mjs "$T/py.json" >"$T/par.log" 2>&1 ) || { cat "$T/par.log"; fail "R1/R2 differ from bearshorts.py"; }
ok "R1/R2 = bearshorts.py on 25 months of BTC 1m: $(grep -c '^  ok' "$T/par.log") of 2 signal sets equal, regime and window flags included"
bundle() { for f in core.js path.js setups.js lens.js; do cat "$HERE/ext/$f"; printf '\n;\n'; done > "$1"; }
deploy_worker() {   # static files only; the dry run must name lens (never the Kerberos store)
  ( cd "$HERE/worker"
    env -u CLOUDFLARE_WORKER_NAME npx wrangler deploy --config ./wrangler.toml --dry-run >"$T/dry.log" 2>&1 || { cat "$T/dry.log"; exit 1; }
    grep -q 'lens' "$T/dry.log" && ! grep -qi 'kerberos' "$T/dry.log" || { cat "$T/dry.log"; exit 1; }
    env -u CLOUDFLARE_WORKER_NAME npx wrangler deploy --config ./wrangler.toml >"$T/dep.log" 2>&1 || { cat "$T/dep.log"; exit 1; }
    grep -q 'lens.gardenbuddystore.workers.dev' "$T/dep.log" || { cat "$T/dep.log"; exit 1; } ) || fail "worker deploy"
  sleep 4
}
if [ "$MODE" = "--engine" ]; then
  LIVE=$(curl -s "$BASE/version.json" | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{try{console.log(JSON.parse(s).engine||0)}catch(e){console.log(0)}})')
  [ "$ENGINE_BUILD" != "$LIVE" ] || fail "LENS_BUILD $ENGINE_BUILD is already the published engine"
  ( cd "$HERE" && xvfb-run -a node test/e2e.mjs "$HERE/ext" "$SHOTS" tradingview-nq >"$T/e2e.log" 2>&1 ) || { cat "$T/e2e.log"; fail "end-to-end with the new engine"; }
  bundle "$HERE/worker/public/engine.js"
  curl -s "$BASE/version.json" | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{const v=JSON.parse(s);v.engine=+process.argv[1];v.engineUrl="/engine.js";v.at=new Date().toISOString();require("fs").writeFileSync(process.argv[2],JSON.stringify(v))})' "$ENGINE_BUILD" "$HERE/worker/public/version.json"
  deploy_worker; curl -s "$BASE/engine.js" -o "$T/live.js"; cmp -s "$T/live.js" "$HERE/worker/public/engine.js" || fail "live engine.js differs"
  ok "engine $ENGINE_BUILD published; installs pick it up on their own"; exit 0
fi
( cd "$HERE" && xvfb-run -a node test/e2e.mjs "$HERE/ext" "$SHOTS" >"$T/e2e.log" 2>&1 ) || { cat "$T/e2e.log"; fail "end-to-end"; }
ok "end-to-end on live pages: $(grep -c '^  ok' "$T/e2e.log") checks, 0 failed, screenshots in $SHOTS"
mkdir -p "$T/z/lens"; cp -r "$HERE/ext/." "$T/z/lens/"
if grep -rl -E "127\.0\.0\.1|localhost" "$T/z/lens" --include=*.js --include=*.json --include=*.html; then fail "test address in the release"; fi
( cd "$T/z" && zip -qr -X "$T/lens.zip" lens )
C="$T/unzipped here"; mkdir -p "$C"; ( cd "$C" && unzip -q "$T/lens.zip" )
node -e 'const m=JSON.parse(require("fs").readFileSync(process.argv[1]));if(m.manifest_version!==3||m.version_name!=="build "+process.argv[2]||m.host_permissions.some(h=>/all_urls|tradingview|kraken\.com|app\.hyperliquid/.test(h)))process.exit(1)' "$C/lens/manifest.json" "$SHELL_BUILD" || fail "manifest"
for f in background.js content.js panel.html panel.js core.js path.js setups.js lens.js memory/mem.bin memory/mem.json icons/16.png icons/128.png; do [ -s "$C/lens/$f" ] || fail "$f missing from the zip"; done
( cd "$HERE" && CR_PERMS=real xvfb-run -a node test/e2e.mjs "$C/lens" "$SHOTS/real" tradingview-nq >"$T/real.log" 2>&1 ) || { cat "$T/real.log"; fail "the unzipped release with only its real permissions (toolbar press)"; }
ok "the unzipped release (path with spaces), real permissions only, opened by the toolbar press: $(grep -c '^  ok' "$T/real.log") checks"
mkdir -p "$HERE/dist"; cp "$T/lens.zip" "$HERE/dist/lens.zip"
SHA=$(sha256sum "$HERE/dist/lens.zip" | cut -d' ' -f1)
echo "built $HERE/dist/lens.zip ($(du -h "$HERE/dist/lens.zip" | cut -f1), shell build $SHELL_BUILD, engine $ENGINE_BUILD)"
[ "$MODE" = "--publish" ] || exit 0
KEY="lens-$SHELL_BUILD-${SHA:0:16}.zip"
( cd "$HERE/worker" && env -u CLOUDFLARE_WORKER_NAME npx wrangler r2 object put "gardenbuddy-media/$KEY" --file "$HERE/dist/lens.zip" --content-type application/zip --remote >"$T/r2.log" 2>&1 ) || { cat "$T/r2.log"; fail "R2 upload"; }
curl -s "$MEDIA/$KEY" -o "$T/d.zip"; cmp -s "$T/d.zip" "$HERE/dist/lens.zip" || fail "downloaded zip differs"
ok "zip downloaded back from $MEDIA/$KEY, byte-identical"
bundle "$HERE/worker/public/engine.js"
printf '{"shell":%s,"engine":%s,"engineUrl":"/engine.js","zip":"%s/%s","sha256":"%s","at":"%s"}' "$SHELL_BUILD" "$ENGINE_BUILD" "$MEDIA" "$KEY" "$SHA" "$(date -u +%FT%TZ)" > "$HERE/worker/public/version.json"
deploy_worker
curl -s "$BASE/version.json" | grep -q "\"shell\":$SHELL_BUILD" || fail "version.json not live"
curl -s "$BASE/engine.js" -o "$T/live.js"; cmp -s "$T/live.js" "$HERE/worker/public/engine.js" || fail "live engine.js differs"
ok "published: $BASE/version.json (shell $SHELL_BUILD, engine $ENGINE_BUILD), download $MEDIA/$KEY"
