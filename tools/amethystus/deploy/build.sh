#!/bin/sh
# Builds deploy/public with the same folder layout serve.mjs serves (tools/amethystus + tools/supercomputer pieces).
set -e
cd "$(dirname "$0")"
rm -rf public && mkdir -p public/amethystus public/supercomputer/engine
cp -r ../index.html ../style.css ../src ../art public/amethystus/
cp ../cursor-map.json public/cursor-map.json
cp -r ../../supercomputer/src public/supercomputer/
[ -d ../../supercomputer/model ] && cp -r ../../supercomputer/model public/supercomputer/
cp -r ../../supercomputer/engine/src public/supercomputer/engine/
cp -r ../../supercomputer/engine/proof ../../supercomputer/engine/state public/supercomputer/engine/ # per-coin settings + whale thresholds (were 404 live)
node -e 'import("../../supercomputer/src/lib/news.js").then(m=>{const h=[...new Set(Object.values(m.FEEDS).flat().map(f=>new URL(f.url).host)),"futures.kraken.com"];require("fs").writeFileSync("hosts.json",JSON.stringify(h))})'
