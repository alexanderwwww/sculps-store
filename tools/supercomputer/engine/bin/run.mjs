#!/usr/bin/env node
// Live run: node bin/run.mjs [minutes=20]. Writes every event to proof/events-<date>.jsonl and, at the end,
// proof/summary-<stamp>.json with counts per source, thresholds, scoring and the whale board.
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

// Node's built-in fetch/WebSocket only use an HTTPS proxy when NODE_USE_ENV_PROXY=1 (this sandbox has one; a Mac does not).
if ((process.env.HTTPS_PROXY || process.env.https_proxy) && process.env.NODE_USE_ENV_PROXY !== "1") {
  const r = spawnSync(process.execPath, process.argv.slice(1), { stdio: "inherit", env: { ...process.env, NODE_USE_ENV_PROXY: "1", NODE_NO_WARNINGS: "1" } });
  process.exit(r.status ?? 1);
}
const { startEngine } = await import("../src/engine.js");
const { describe } = await import("../src/events.js");

const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const minutes = +(process.argv[2] || 20);
const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
const logFile = fs.createWriteStream(path.join(dir, "proof", `run-${stamp}.log`), { flags: "a" });
const log = (s) => { const line = `${new Date().toISOString()} ${s}`; logFile.write(line + "\n"); if (!process.env.QUIET) console.log(line); };
const samples = {};
const eng = await startEngine({ dir, log, onEvent: (e) => {
  const s = (samples[e.source] ||= { first: [], biggest: [] });
  if (s.first.length < 3) s.first.push(e);
  s.biggest.push(e); s.biggest.sort((a, b) => (b.sizeUsd || 0) - (a.sizeUsd || 0)); s.biggest.length = Math.min(3, s.biggest.length);
  if (e.sizeUsd >= 1e6) log(`EVENT ${describe(e)}`);
} });
log(`engine up: markets ${JSON.stringify(eng.assets)}; running ${minutes} min; events -> ${eng.eventsFile}`);
const progress = setInterval(() => {
  const c = Object.fromEntries(Object.entries(eng.counts).map(([k, v]) => [k, v.events]));
  log(`progress events ${JSON.stringify(c)} feeds ${JSON.stringify(eng.feedStats())} registry ${eng.registry.size} pending ${eng.scorer.pending.length} settled ${eng.scorer.settled}`);
}, 60000);

const finish = async () => {
  clearInterval(progress);
  await eng.stop();
  const sources = Object.keys(eng.counts);
  const summary = {
    startedAt: new Date(eng.startedAt).toISOString(), endedAt: new Date().toISOString(), minutes: (Date.now() - eng.startedAt) / 60000,
    markets: eng.assets, counts: eng.counts, feeds: eng.feedStats(), thresholds: eng.thresholds.snapshot(),
    scoring: { settled: eng.scorer.settled, expired: eng.scorer.expired, pending: eng.scorer.pending.length,
      bySource: Object.fromEntries(sources.map((s) => [s, eng.scorer.report(`source:${s}`)])),
      byAsset: Object.fromEntries(Object.keys(eng.scorer.stats).filter((k) => k.startsWith("asset:")).map((k) => [k.slice(6), eng.scorer.report(k)])),
      goodWallets: eng.scorer.good({ h: 300, minN: eng.settings.scoring.goodMinN, minLower: eng.settings.scoring.goodMinLower }) },
    board: eng.board(10), registrySize: eng.registry.size, samples,
  };
  const f = path.join(dir, "proof", `summary-${stamp}.json`);
  fs.writeFileSync(f, JSON.stringify(summary, null, 1));
  log(`done. summary -> ${f}`);
  logFile.end(); process.exit(0);
};
setTimeout(finish, minutes * 60000);
process.on("SIGINT", finish); process.on("SIGTERM", finish);
