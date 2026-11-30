#!/bin/bash
# The launcher, run for real on Linux with the macOS tools it calls replaced by small stand-ins that record what
# they were asked to do. Proves the order of things: take the source (bundle / Mac / published, sha-checked),
# build only when the source changed, send a compile error to Claude, ask for Apple's tools when missing, open
# the bar with the path of hey.app. What it cannot prove: Apple's real swiftc, codesign and `open`.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
fails=0; oks=0
ok() { if eval "$1"; then oks=$((oks+1)); echo "  ok  $2"; else fails=$((fails+1)); echo "FAIL  $2"; fi; }

STUB="$T/stub"; mkdir -p "$STUB" "$T/home" "$T/served/src"
export REC="$T/rec"; mkdir -p "$REC"
cat > "$STUB/xcrun" <<'EOF'
#!/bin/bash
[ -n "${NO_SWIFT:-}" ] && exit 1
case "$*" in *"-f swiftc"*) echo "$(dirname "$0")/swiftc";; *show-sdk-path*) mkdir -p /tmp/fake-sdk.$$; echo /tmp/fake-sdk.$$;; esac
EOF
cat > "$STUB/swiftc" <<'EOF'
#!/bin/bash
echo "$*" >> "$REC/swiftc"
if [ -n "${SWIFT_FAIL:-}" ]; then echo "main.swift:42:7: error: cannot find 'Heyy' in scope"; exit 1; fi
out=""; prev=""; for a in "$@"; do [ "$prev" = "-o" ] && out="$a"; prev="$a"; done
printf '#!/bin/bash\necho fake\n' > "$out"; chmod +x "$out"
EOF
cat > "$STUB/md5" <<'EOF'
#!/bin/bash
md5sum | cut -d' ' -f1
EOF
cat > "$STUB/stat" <<'EOF'
#!/bin/bash
/usr/bin/stat -c%s "${@: -1}"
EOF
cat > "$STUB/shasum" <<'EOF'
#!/bin/bash
sha256sum "${@: -1}"
EOF
cat > "$STUB/curl" <<'EOF'
#!/bin/bash
# GET https://hey.../X → served/X ; POST to the log → recorded
url=""; out=""; form=""; prev=""
for a in "$@"; do case "$prev" in -o) out="$a";; -F) form="$form|$a";; esac; case "$a" in http*) url="$a";; esac; prev="$a"; done
if [[ "$url" == *push/log* ]]; then echo "$form $(cat)" >> "$REC/posts"; exit 0; fi
[ -n "${OFFLINE:-}" ] && exit 7
path="${url#https://hey.gardenbuddystore.workers.dev/}"; path="${path%%\?*}"
f="$SERVED/$path"; [ -f "$f" ] || exit 22
if [ -n "$out" ]; then cp "$f" "$out"; else cat "$f"; fi
EOF
for t in codesign pkill; do printf '#!/bin/bash\necho "$*" >> "$REC/%s"\n' "$t" > "$STUB/$t"; done
printf '#!/bin/bash\nexit 1\n' > "$STUB/pgrep"
printf '#!/bin/bash\necho "$*" >> "$REC/open"\n' > "$STUB/open"
printf '#!/bin/bash\necho "$*" >> "$REC/osascript"\n' > "$STUB/osascript"
printf '#!/bin/bash\necho "$*" >> "$REC/xcode-select"\n' > "$STUB/xcode-select"
chmod +x "$STUB"/*

# The app, with its absolute /usr/bin paths pointed at the stand-ins.
cp -R "$HERE/app/hey.app" "$T/hey.app"
mkdir -p "$T/hey.app/Contents/Resources/src"
for f in main.swift agent.js bar.html shell-Info.plist BUILD; do cp "$HERE/src/$f" "$T/hey.app/Contents/Resources/src/$f"; done
L="$T/hey.app/Contents/MacOS/hey"
sed -i -e 's#/usr/bin/##g' -e "s#^export PATH=.*#export PATH=\"$STUB:\$PATH\"#" "$L"
export HOME="$T/home" SERVED="$T/served"
SUP="$HOME/Library/Application Support/hey"
run() { bash "$L" "$@"; }

# 1. offline first run: bundle source, one build, the bar opened with the app's path
OFFLINE=1 run; code=$?
ok '[ $code = 0 ]' "first run exits 0"
ok '[ "$(cat "$SUP/src/BUILD")" = "$(cat "$HERE/src/BUILD")" ]' "source taken from the bundle"
ok '[ -x "$SUP/HeyShell.app/Contents/MacOS/HeyShell" ] && [ -f "$SUP/HeyShell.app/Contents/Info.plist" ]' "HeyShell.app built with its Info.plist"
ok 'grep -q "us.blackreaper.hey.shell" "$SUP/HeyShell.app/Contents/Info.plist"' "the shell keeps its one bundle id"
ok 'grep -q -- "-framework Speech" "$REC/swiftc" && grep -q -- "-framework IOKit" "$REC/swiftc" && grep -q "macosx13.0" "$REC/swiftc"' "compiled with Speech, IOKit, macOS 13 target"
ok 'grep -q "HeyShell.app --args $T/hey.app" "$REC/open"' "opens the bar with the path of hey.app"
ok 'grep -q "us.blackreaper.hey.shell" "$REC/codesign"' "signed ad hoc with the fixed identifier"

# 2. same source again: no rebuild
OFFLINE=1 run
ok '[ "$(wc -l < "$REC/swiftc")" = 1 ]' "unchanged source is not rebuilt"

# 3. a published build 2 with matching shas: taken and rebuilt
for f in main.swift agent.js bar.html shell-Info.plist; do cp "$HERE/src/$f" "$SERVED/src/$f"; done
B0=$(cat "$HERE/src/BUILD"); N=$((B0 + 1))
echo "// build $N" >> "$SERVED/src/main.swift"; echo $N > "$SERVED/src/BUILD"
shaof() { sha256sum "$SERVED/src/$1" | cut -d' ' -f1; }
printf '{"build":%s,"sha":{"main.swift":"%s","agent.js":"%s","bar.html":"%s","shell-Info.plist":"%s","BUILD":"%s"}}' "$N" \
  "$(shaof main.swift)" "$(shaof agent.js)" "$(shaof bar.html)" "$(shaof shell-Info.plist)" "$(shaof BUILD)" > "$SERVED/version.json"
run
ok '[ "$(cat "$SUP/src/BUILD")" = $N ] && grep -q "build $N" "$SUP/src/main.swift"' "published build N+1 taken"
ok '[ "$(wc -l < "$REC/swiftc")" = 2 ]' "and rebuilt once"

# 3b. the published build is OLDER than what is here: still taken (different in either direction)
echo $B0 > "$SERVED/src/BUILD"; sed -i "s/\"build\":$N/\"build\":$B0/" "$SERVED/version.json"
sed -i "s/\"BUILD\":\"[0-9a-f]*\"/\"BUILD\":\"$(shaof BUILD)\"/" "$SERVED/version.json"
run
ok '[ "$(cat "$SUP/src/BUILD")" = $B0 ]' "an older published build is taken too (either direction)"

# 4. a published build whose file does not match its sha: refused, nothing replaced
echo $((N + 1)) > "$SERVED/src/BUILD"; sed -i "s/\"build\":$B0/\"build\":$((N + 1))/" "$SERVED/version.json"
cp "$SUP/src/main.swift" "$T/before.swift"; echo "// tampered" >> "$SERVED/src/main.swift"
run
ok '[ "$(cat "$SUP/src/BUILD")" = $B0 ] && cmp -s "$T/before.swift" "$SUP/src/main.swift"' "a file that fails its sha is refused"

# 5. compile error: sent to Claude in pieces, an alert, no bar opened, nothing half-installed
rm -f "$REC/open"; echo "// change" >> "$SUP/src/main.swift"
OFFLINE=1 SWIFT_FAIL=1 run; code=$?
ok '[ $code = 1 ]' "compile failure exits 1"
ok 'grep -q "kind=hey-compile-1" "$REC/posts" && grep -q "cannot find" "$REC/posts"' "the compiler error is sent to Claude"
ok 'grep -q "error has been sent to Claude" "$REC/osascript"' "and Alex sees a plain alert"
ok '[ ! -f "$REC/open" ]' "no bar opened on a failed build"
ok '[ -x "$SUP/HeyShell.app/Contents/MacOS/HeyShell" ]' "the last good bar is still there"

# 6. no Apple build tools: Apple's installer is asked for, one plain alert
rm -rf "$SUP/HeyShell.app" "$SUP/HeyShell.key"
OFFLINE=1 NO_SWIFT=1 run; code=$?
ok '[ $code = 1 ] && grep -q -- "--install" "$REC/xcode-select" && grep -q "click Install" "$REC/osascript"' "missing tools → Apple's installer + one alert"

# 7. a path with a space in it (Application Support) and a restart order
OFFLINE=1 run --restart
ok '[ -x "$SUP/HeyShell.app/Contents/MacOS/HeyShell" ]' "runs under Application Support (space in the path)"

echo; [ $fails = 0 ] && echo "ALL OK ($oks)" || echo "$fails FAILED, $oks ok"
exit $fails
