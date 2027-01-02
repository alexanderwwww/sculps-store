#!/bin/bash
# hey — test, pack, publish.
#   tools/hey/pack.sh            tests + zip only (dist/hey.zip)
#   tools/hey/pack.sh --publish  ... then the zip goes to R2 (kerberos /media link) and the source + version.json
#                                go to hey.gardenbuddystore.workers.dev, where every installed hey picks them up.
# The worker deploy always names its config: without it wrangler can pick up the repo root's Kerberos config
# and redeploy the live store.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
BASE="https://hey.gardenbuddystore.workers.dev"; MEDIA="https://kerberos.gardenbuddystore.workers.dev/media"
FILES="main.swift agent.js bar.html shell-Info.plist BUILD"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
fail() { echo "FAIL  $*"; exit 1; }
ok() { echo "  ok  $*"; }

# The build number: one above what is live (or what is here), never reused.
LIVE=$(curl -s -m 10 "$BASE/version.json" | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{try{console.log(+JSON.parse(s).build||0)}catch(e){console.log(0)}})')
HERE_B=$(tr -d '[:space:]' < "$HERE/src/BUILD")
B=$(( (LIVE > HERE_B ? LIVE : HERE_B) + 1 ))
[ "${1:-}" = "--publish" ] || B=$HERE_B
echo "$B" > "$HERE/src/BUILD"
sed -i "s/const AGENT_BUILD = [0-9]*;/const AGENT_BUILD = $B;/" "$HERE/src/agent.js"
grep -q "const AGENT_BUILD = $B;" "$HERE/src/agent.js" || fail "agent build number did not land"
echo "build $B"

node "$HERE/check-swift.mjs" "$HERE/src/main.swift"
node --check "$HERE/src/agent.js"
python3 -c "import plistlib,sys;[plistlib.load(open(f,'rb')) for f in sys.argv[1:]]" "$HERE/src/shell-Info.plist" "$HERE/app/hey.app/Contents/Info.plist" && ok "plists parse"
bash -n "$HERE/app/hey.app/Contents/MacOS/hey" && ok "launcher parses"
# Words that must never be in this app (it only talks to his Claude chat).
! grep -niE "gmgn|depop|hyperliquid|kraken|wallet|genie" "$HERE/src/"*.js "$HERE/src/"*.html "$HERE/src/main.swift" "$HERE/app/hey.app/Contents/MacOS/hey" || fail "a word from another app is in hey"
ok "no other app's words in the bundle"
( cd "$HERE" && node test/agent.test.mjs > "$T/agent.log" 2>&1 ) || { cat "$T/agent.log"; fail "agent loop"; }; ok "agent loop: $(tail -1 "$T/agent.log")"
( cd "$HERE" && node test/bar.test.mjs > "$T/bar.log" 2>&1 ) || { cat "$T/bar.log"; fail "bar"; }; ok "bar: $(tail -1 "$T/bar.log" | cut -c1-40)"
( cd "$HERE" && bash test/launcher.test.sh > "$T/launch.log" 2>&1 ) || { cat "$T/launch.log"; fail "launcher"; }; ok "launcher: $(tail -1 "$T/launch.log")"

# the bundle
node "$HERE/make-icon.mjs" "$HERE/design/icon-source.png" "$HERE/app/hey.app/Contents/Resources/AppIcon.icns" >/dev/null
rm -rf "$HERE/app/hey.app/Contents/Resources/src"; mkdir -p "$HERE/app/hey.app/Contents/Resources/src"
for f in $FILES; do cp "$HERE/src/$f" "$HERE/app/hey.app/Contents/Resources/src/$f"; done
mkdir -p "$HERE/dist"; rm -f "$HERE/dist/hey.zip"
( cd "$HERE/app" && zip -qr "$HERE/dist/hey.zip" hey.app -x '*.DS_Store' )
# check the archive, not the checkout
( cd "$T" && unzip -q "$HERE/dist/hey.zip" )
C="$T/hey.app/Contents"
[ -x "$C/MacOS/hey" ] || fail "launcher not executable in the zip"
for f in $FILES; do cmp -s "$C/Resources/src/$f" "$HERE/src/$f" || fail "zip src/$f differs"; done
[ "$(tr -d '[:space:]' < "$C/Resources/src/BUILD")" = "$B" ] || fail "zip build number"
[ -f "$C/Resources/AppIcon.icns" ] || fail "icon missing"
grep -q "us.blackreaper.hey" "$C/Info.plist" || fail "bundle id"
grep -q "us.blackreaper.hey.shell" "$C/Resources/src/shell-Info.plist" || fail "the shell's bundle id changed — that signs him out of Claude"
ok "zip checked ($(du -h "$HERE/dist/hey.zip" | cut -f1))"

[ "${1:-}" = "--publish" ] || { echo "packed (not published)"; exit 0; }

# the published source + version.json (the launcher checks every file against these sha256s)
P="$HERE/worker/public"; mkdir -p "$P/src"
for f in $FILES; do cp "$HERE/src/$f" "$P/src/$f"; done
[ -f "$P/cmd.json" ] || echo '{"id":""}' > "$P/cmd.json"
SHA=$(sha256sum "$HERE/dist/hey.zip" | cut -d' ' -f1)
KEY="hey-$B-${SHA:0:16}.zip"
( cd "$HERE/worker" && env -u CLOUDFLARE_WORKER_NAME npx wrangler r2 object put "gardenbuddy-media/$KEY" --file "$HERE/dist/hey.zip" --content-type application/zip --remote > "$T/r2.log" 2>&1 ) || { cat "$T/r2.log"; fail "R2 upload"; }
curl -s -m 60 "$MEDIA/$KEY" -o "$T/d.zip"; cmp -s "$T/d.zip" "$HERE/dist/hey.zip" || fail "downloaded zip differs"
ok "zip on R2, downloaded back byte-identical: $MEDIA/$KEY"
node -e '
const fs=require("fs"),c=require("crypto"),[dir,files,b,zip,sha]=process.argv.slice(1);
const s={};for(const f of files.split(" "))s[f]=c.createHash("sha256").update(fs.readFileSync(dir+"/src/"+f)).digest("hex");
fs.writeFileSync(dir+"/version.json",JSON.stringify({build:+b,sha:s,zip,zipSha256:sha,at:new Date().toISOString()}));' "$P" "$FILES" "$B" "$MEDIA/$KEY" "$SHA"
( cd "$HERE/worker" && env -u CLOUDFLARE_WORKER_NAME npx wrangler deploy --config ./wrangler.toml --dry-run > "$T/dry.log" 2>&1 ) || { cat "$T/dry.log"; fail "dry run"; }
grep -q "hey" "$T/dry.log" || fail "dry run did not name hey"
( cd "$HERE/worker" && env -u CLOUDFLARE_WORKER_NAME npx wrangler deploy --config ./wrangler.toml > "$T/dep.log" 2>&1 ) || { cat "$T/dep.log"; fail "deploy"; }
sleep 3
curl -s "$BASE/version.json?t=$(date +%s)" | grep -q "\"build\":$B" || fail "version.json not live"
for f in $FILES; do curl -s "$BASE/src/$f?b=$B" -o "$T/live"; cmp -s "$T/live" "$P/src/$f" || fail "live src/$f differs"; done
ok "version.json build $B and every source file live, byte-identical"
echo "PUBLISHED build $B: $MEDIA/$KEY"
