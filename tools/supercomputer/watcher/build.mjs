// Builds gen/ for the Worker bundle from the engine's own files (nothing re-typed):
//   gen/seed.json    engine/state/registry.json (so Whale #N is the same wallet online and in the Node engine) and
//                    the last 5,000 sizes per market from engine/state/thresholds.json (warm start for the size cuts)
//   gen/labels.json  the public label lists, turned into address maps by engine/src/labels.js
//   gen/build.json   the build stamp shown on /health
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { bitbLabels, xrpLabels } from "../engine/src/labels.js";

const HERE = path.dirname(fileURLToPath(import.meta.url)), ENG = path.join(HERE, "../engine");
const read = (p) => { try { return JSON.parse(fs.readFileSync(path.join(ENG, p), "utf8")); } catch { return null; } };
fs.mkdirSync(path.join(HERE, "gen"), { recursive: true });

const registry = read("state/registry.json") || {};
const thr = read("state/thresholds.json") || {};
const thresholds = Object.fromEntries(Object.entries(thr).filter(([k]) => !k.startsWith("solana:")).map(([k, a]) => [k, a.slice(-5000).map((x) => Math.round(x))]));
fs.writeFileSync(path.join(HERE, "gen/seed.json"), JSON.stringify({ registry, thresholds }));

const btc = [...bitbLabels(read("labels/btc-bitwise-bitb.json") || [])];
const xrp = [...xrpLabels(read("labels/xrp-xrpscan-well-known.json") || [])];
const eth = Object.entries(read("labels/eth-etherscan-exchanges.json") || {});
fs.writeFileSync(path.join(HERE, "gen/labels.json"), JSON.stringify({ btc, xrp, eth }));

const build = new Date().toISOString().slice(0, 16).replace(/[-:T]/g, "").replace(/^(\d{8})(\d{4})$/, "$1-$2");
fs.writeFileSync(path.join(HERE, "gen/build.json"), JSON.stringify({ build }));
console.log(`gen: registry ${Object.keys(registry.wallets || {}).length} wallets (next ${registry.next}), thresholds ${Object.keys(thresholds).length} markets, labels btc ${btc.length} xrp ${xrp.length} eth ${eth.length}, build ${build}`);
