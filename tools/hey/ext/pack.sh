#!/bin/bash
# hey Chrome extension — test, zip, publish.
#   tools/hey/ext/pack.sh            tests + dist/hey-ext.zip
#   tools/hey/ext/pack.sh --publish  ... then R2 (kerberos /media link, byte-checked) and version.json "ext" on the hey worker
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/.." && pwd)"
BASE="https://hey.gardenbuddystore.workers.dev"; MEDIA="https://kerberos.gardenbuddystore.workers.dev/media"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
fail() { echo "FAIL  $*"; exit 1; }
ok() { echo "  ok  $*"; }
B="$(tr -d '[:space:]' < "$HERE/BUILD")"
echo "hey ext build $B"
( cd "$ROOT" && node test/agent.test.mjs > "$T/agent.log" 2>&1 ) || { cat "$T/agent.log"; fail "agent loop"; }; ok "agent loop: $(tail -1 "$T/agent.log")"
( cd "$ROOT" && node test/ext.test.mjs "$ROOT/dist/ext-shots" > "$T/ext.log" 2>&1 ) || { cat "$T/ext.log"; fail "extension e2e"; }; ok "extension in Chromium: $(tail -1 "$T/ext.log" | cut -c1-20)"
X="$T/pack/hey"; mkdir -p "$T/pack"
node "$HERE/build.mjs" "$X" > /dev/null
! grep -l -i -E "gmgn|depop|hyperliquid|kraken|wallet|genie|hey-fake-speech" -r "$X" || fail "a word from another app (or the test stand-in) is in the extension"
ok "no other app's words, no test stand-in in the release"
mkdir -p "$ROOT/dist"; rm -f "$ROOT/dist/hey-ext.zip"
( cd "$T/pack" && zip -qr "$ROOT/dist/hey-ext.zip" hey )
C="$T/unzipped here"; mkdir -p "$C"; ( cd "$C" && unzip -q "$ROOT/dist/hey-ext.zip" )
M="$C/hey"
node -e 'const m=JSON.parse(require("fs").readFileSync(process.argv[1]));if(m.manifest_version!==3||m.version_name!=="hey ext build "+process.argv[2]||!m.content_scripts[0].matches.includes("https://claude.ai/*")||m.content_scripts[0].matches.length!==1)process.exit(1)' "$M/manifest.json" "$B" || fail "manifest"
node --check "$M/content.js"; node --check "$M/background.js"
for n in 16 32 48 128; do [ -f "$M/icon-$n.png" ] || fail "icon $n"; done
ok "zip unzipped into a path with a space: manifest (claude.ai only), scripts, icons ($(du -h "$ROOT/dist/hey-ext.zip" | cut -f1))"
[ "${1:-}" = "--publish" ] || { echo "packed (not published)"; exit 0; }
SHA=$(sha256sum "$ROOT/dist/hey-ext.zip" | cut -d' ' -f1); KEY="hey-ext-$B-${SHA:0:16}.zip"
( cd "$ROOT/worker" && env -u CLOUDFLARE_WORKER_NAME npx wrangler r2 object put "gardenbuddy-media/$KEY" --file "$ROOT/dist/hey-ext.zip" --content-type application/zip --remote > "$T/r2.log" 2>&1 ) || { cat "$T/r2.log"; fail "R2 upload"; }
curl -s -m 60 "$MEDIA/$KEY" -o "$T/d.zip"; cmp -s "$T/d.zip" "$ROOT/dist/hey-ext.zip" || fail "downloaded zip differs"
ok "on R2, downloaded back byte-identical: $MEDIA/$KEY"
node -e 'const fs=require("fs"),[f,b,zip,sha]=process.argv.slice(1);const v=JSON.parse(fs.readFileSync(f));const ext={build:+b,zip,sha256:sha,config:(v.ext&&v.ext.config)||{},at:new Date().toISOString()};delete v.ext;fs.writeFileSync(f,JSON.stringify({ext,...v}))' "$ROOT/worker/public/version.json" "$B" "$MEDIA/$KEY" "$SHA"
( cd "$ROOT/worker" && env -u CLOUDFLARE_WORKER_NAME npx wrangler deploy --config ./wrangler.toml > "$T/dep.log" 2>&1 ) || { cat "$T/dep.log"; fail "deploy"; }
n=0; until curl -s "$BASE/version.json?t=$RANDOM" | grep -q "\"ext\":{\"build\":$B" || [ $n -ge 20 ]; do n=$((n+1)); sleep 3; done
curl -s "$BASE/version.json?t=$RANDOM" | grep -q "\"ext\":{\"build\":$B" || fail "version.json ext not live"
ok "version.json on the worker announces ext build $B"
echo "PUBLISHED hey ext build $B: $MEDIA/$KEY"
