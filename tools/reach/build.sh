#!/usr/bin/env bash
# Build the Windows host, publish it as a static asset of the relay, deploy the relay.
#   ./build.sh           build + deploy (bumps nothing; edit host/BUILD to release a new build)
#   ./build.sh --no-deploy
# Every host that is running checks /download/version.txt every 10 minutes and swaps
# itself to whatever build is published there (different in either direction).
set -euo pipefail
cd "$(dirname "$0")"
B=$(tr -d ' \n' < host/BUILD)
export GOTOOLCHAIN=local CGO_ENABLED=0
: "${GOCACHE:=/tmp/reach-gocache}" "${GOMODCACHE:=/tmp/reach-gomod}"
export GOCACHE GOMODCACHE
(cd host && GOOS=windows GOARCH=amd64 go build -trimpath -ldflags "-s -w -X main.build=$B" -o ../public/download/reach.exe .)
printf '%s\n' "$B" > public/download/version.txt
ls -l public/download
[ "${1:-}" = "--no-deploy" ] && exit 0
# Name the config explicitly: a bare deploy can follow the repo root's redirect and hit another worker.
npx wrangler deploy -c wrangler.toml --dry-run | grep -E "reach|Total Upload" || true
npx wrangler deploy -c wrangler.toml
