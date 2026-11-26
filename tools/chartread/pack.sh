#!/bin/bash
# Builds chartread and proves it first. Nothing is zipped or published unless every check passes.
#   tools/chartread/pack.sh              tests + zip to dist/chartread.zip
#   tools/chartread/pack.sh --publish    ... then the zip goes to R2 (kerberos /media link) and version.json + engine.js + history
#                                        go to chartread.gardenbuddystore.workers.dev
#   tools/chartread/pack.sh --engine     engine-only update (no re-install for Alex): tests, then publishes engine.js + version.json
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"; MODE="${1:-}"
BASE="https://chartread.gardenbuddystore.workers.dev"; MEDIA="https://kerberos.gardenbuddystore.workers.dev/media"
SHOTS="${CR_SHOTS:-$HERE/dist/shots}"
fail() { printf 'FAIL  %s\n' "$1" >&2; exit 1; }
ok() { printf '  ok  %s\n' "$1"; }
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
SHELL_BUILD=$(grep -oE 'SHELL_BUILD = [0-9]+' "$HERE/ext/background.js" | grep -oE '[0-9]+')
ENGINE_BUILD=$(grep -oE 'ENGINE_BUILD = [0-9]+' "$HERE/ext/engine.js" | grep -oE '[0-9]+')
grep -q "\"version_name\": \"build $SHELL_BUILD\"" "$HERE/ext/manifest.json" || fail "manifest version_name is not build $SHELL_BUILD"
[ -s "$HERE/ext/memory/mem.bin" ] && [ -s "$HERE/ext/memory/mem.json" ] || fail "pattern memory missing (run memory/build.py)"

deploy_worker() {   # static files only; the dry run must name chartread (never the Kerberos store)
  ( cd "$HERE/worker"
    env -u CLOUDFLARE_WORKER_NAME npx wrangler deploy --config ./wrangler.toml --dry-run >"$T/dry.log" 2>&1 || { cat "$T/dry.log"; exit 1; }
    grep -q 'chartread' "$T/dry.log" && ! grep -qi 'kerberos' "$T/dry.log" || { cat "$T/dry.log"; exit 1; }
    env -u CLOUDFLARE_WORKER_NAME npx wrangler deploy --config ./wrangler.toml >"$T/dep.log" 2>&1 || { cat "$T/dep.log"; exit 1; }
    grep -q 'chartread.gardenbuddystore.workers.dev' "$T/dep.log" || { cat "$T/dep.log"; exit 1; } ) || fail "worker deploy"
  sleep 4
}

( cd "$HERE" && node --test test/unit.test.mjs >"$T/unit.log" 2>&1 ) || { cat "$T/unit.log"; fail "unit tests"; }
grep -q '^# skipped 0' "$T/unit.log" || fail "a unit test was skipped (parity needs ext/memory/parity.json)"
ok "unit tests: $(grep -E '^# pass' "$T/unit.log") (indicator math, call rules, grading, detection, Python parity)"
node --check "$HERE/ext/engine.js" && node --check "$HERE/ext/panel.js" && node --check "$HERE/ext/content.js" || fail "parse"
cp "$HERE/ext/background.js" "$T/bg.mjs"; node --check "$T/bg.mjs" || fail "background parse"

if [ "$MODE" = "--engine" ]; then
  PUB="$(curl -s "$BASE/version.json")"; LIVE=$(echo "$PUB" | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>console.log(JSON.parse(s).engine||0))')
  [ "$ENGINE_BUILD" -gt "$LIVE" ] || fail "ENGINE_BUILD $ENGINE_BUILD must be above the published $LIVE"
  ( cd "$HERE" && xvfb-run -a node test/e2e.mjs "$HERE/ext" "$SHOTS" tradingview-btc >"$T/e2e.log" 2>&1 ) || { cat "$T/e2e.log"; fail "end-to-end with the new engine"; }
  cp "$HERE/ext/engine.js" "$HERE/worker/public/engine.js"
  echo "$PUB" | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{const v=JSON.parse(s);v.engine=+process.argv[1];v.engineUrl="/engine.js";v.at=new Date().toISOString();require("fs").writeFileSync(process.argv[2],JSON.stringify(v))})' "$ENGINE_BUILD" "$HERE/worker/public/version.json"
  deploy_worker
else
  if [ "$MODE" = "--publish" ]; then   # the matched-chart history must be online before the end-to-end test draws matches
    if [ -d "$HERE/memory/out/hist" ]; then rm -rf "$HERE/worker/public/hist"; cp -r "$HERE/memory/out/hist" "$HERE/worker/public/hist"; fi
    [ -d "$HERE/worker/public/hist" ] || fail "matched-chart history missing (run memory/build.py)"
    [ -f "$HERE/worker/public/version.json" ] || printf '{"shell":%s,"engine":%s,"engineUrl":"/engine.js","zip":""}' "$SHELL_BUILD" "$ENGINE_BUILD" > "$HERE/worker/public/version.json"
    cp "$HERE/ext/engine.js" "$HERE/worker/public/engine.js"; deploy_worker; ok "history for matched charts online ($(ls "$HERE/worker/public/hist" | wc -l) series)"
  fi
  ( cd "$HERE" && xvfb-run -a node test/e2e.mjs "$HERE/ext" "$SHOTS" >"$T/e2e.log" 2>&1 ) || { cat "$T/e2e.log"; fail "end-to-end"; }
  ok "end-to-end on live pages and candles: $(grep -c '^  ok' "$T/e2e.log") checks, screenshots in $SHOTS"
  mkdir -p "$T/z/chartread"; cp -r "$HERE/ext/." "$T/z/chartread/"; rm -f "$T/z/chartread/memory/parity.json"
  if grep -rl -E "127\.0\.0\.1|localhost" "$T/z/chartread" --include=*.js --include=*.json --include=*.html; then fail "test address in the release"; fi
  ( cd "$T/z" && zip -qr -X "$T/chartread.zip" chartread )
  C="$T/unzipped here"; mkdir -p "$C"; ( cd "$C" && unzip -q "$T/chartread.zip" )
  node -e 'const m=JSON.parse(require("fs").readFileSync(process.argv[1]));if(m.manifest_version!==3||m.version_name!=="build "+process.argv[2]||m.host_permissions.includes("<all_urls>"))process.exit(1)' "$C/chartread/manifest.json" "$SHELL_BUILD" || fail "manifest"
  for f in background.js content.js panel.html panel.js engine.js memory/mem.bin memory/mem.json icons/16.png icons/128.png; do [ -s "$C/chartread/$f" ] || fail "$f missing from the zip"; done
  ( cd "$HERE" && xvfb-run -a node test/e2e.mjs "$C/chartread" "$SHOTS/from-zip" tradingview-btc >"$T/zip.log" 2>&1 ) || { cat "$T/zip.log"; fail "the unzipped release did not read a chart"; }
  ok "unzipped into a path with spaces: files check out, it opens, selects and reads a live chart in Chromium"
  mkdir -p "$HERE/dist"; cp "$T/chartread.zip" "$HERE/dist/chartread.zip"
  SHA=$(sha256sum "$HERE/dist/chartread.zip" | cut -d' ' -f1)
  echo "built $HERE/dist/chartread.zip ($(du -h "$HERE/dist/chartread.zip" | cut -f1), shell build $SHELL_BUILD, engine $ENGINE_BUILD)"
  [ "$MODE" = "--publish" ] || exit 0
  KEY="chartread-$SHELL_BUILD-${SHA:0:16}.zip"   # content hash in the key: the media route caches for a year
  ( cd "$HERE/worker" && env -u CLOUDFLARE_WORKER_NAME npx wrangler r2 object put "gardenbuddy-media/$KEY" --file "$HERE/dist/chartread.zip" --content-type application/zip --remote >"$T/r2.log" 2>&1 ) || { cat "$T/r2.log"; fail "R2 upload"; }
  curl -s "$MEDIA/$KEY" -o "$T/d.zip"; cmp -s "$T/d.zip" "$HERE/dist/chartread.zip" || fail "downloaded zip differs"
  ok "zip downloaded back from $MEDIA/$KEY, byte-identical"
  cp "$HERE/ext/engine.js" "$HERE/worker/public/engine.js"
  printf '{"shell":%s,"engine":%s,"engineUrl":"/engine.js","zip":"%s/%s","sha256":"%s","at":"%s"}' "$SHELL_BUILD" "$ENGINE_BUILD" "$MEDIA" "$KEY" "$SHA" "$(date -u +%FT%TZ)" > "$HERE/worker/public/version.json"
  deploy_worker
fi
curl -s "$BASE/version.json" -o "$T/v.json"; cmp -s "$T/v.json" "$HERE/worker/public/version.json" || fail "published version.json differs"
curl -s "$BASE/engine.js" -o "$T/e.js"; cmp -s "$T/e.js" "$HERE/ext/engine.js" || fail "published engine differs"
ok "published: $(cat "$T/v.json")"
