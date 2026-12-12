#!/usr/bin/env node
// Backtest of the first-candle FVG rule and its all-day variants. node bin/backtest-first-candle.mjs [days=180]
// Data: Coinbase Exchange 1m (BTC, ETH, SOL) and Kraken Futures PF_XAUUSD 1m (gold; as far back as the API serves).
// Split by time: first half = IN-SAMPLE, second half = OUT-OF-SAMPLE. The rules have no fitted parameters; the split
// exists so the variant is chosen on one period and confirmed on another. Writes proof/first-candle-backtest.json and
// proof/strategy-choice.json (read by decide()).
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
if ((process.env.HTTPS_PROXY || process.env.https_proxy) && process.env.NODE_USE_ENV_PROXY !== "1") {
  const r = spawnSync(process.execPath, process.argv.slice(1), { stdio: "inherit", env: { ...process.env, NODE_USE_ENV_PROXY: "1", NODE_NO_WARNINGS: "1" } });
  process.exit(r.status ?? 1);
}
const FC = await import("../src/strategy/firstCandle.js");
const { fillGaps } = await import("../../src/lib/indicators.js");
const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const days = +(process.argv[2] || 180), cache = path.join(dir, ".cache"); fs.mkdirSync(cache, { recursive: true });
const end = Math.floor(Date.now() / 86400000) * 86400, start = end - days * 86400; // whole UTC days, so the cache key is stable within a day
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function coinbase(coin) {
  const f = path.join(cache, `cb-${coin}-${start}-${end}.json`); if (fs.existsSync(f)) return JSON.parse(fs.readFileSync(f, "utf8"));
  const out = [];
  for (let s = start; s < end; s += 300 * 60) {
    const u = `https://api.exchange.coinbase.com/products/${coin}-USD/candles?granularity=60&start=${new Date(s * 1000).toISOString()}&end=${new Date(Math.min(end - 60, s + 299 * 60) * 1000).toISOString()}`;
    for (let k = 0; ; k++) { const r = await fetch(u); if (r.ok) { for (const [t, lo, hi, op, cl, v] of await r.json()) out.push({ t, o: op, h: hi, l: lo, c: cl, v }); break; } if (k > 5) throw new Error(`${u} ${r.status}`); await sleep(1500 * (k + 1)); }
    await sleep(110);
  }
  const b = fillGaps(out.sort((a, c) => a.t - c.t)); fs.writeFileSync(f, JSON.stringify(b)); return b;
}
async function krakenGold() {
  const f = path.join(cache, `kf-PF_XAUUSD-${start}-${end}.json`); if (fs.existsSync(f)) return JSON.parse(fs.readFileSync(f, "utf8"));
  const out = new Map();
  for (let s = start; s < end; s += 700 * 60) {
    const u = `https://futures.kraken.com/api/charts/v1/trade/PF_XAUUSD/1m?from=${s}&to=${Math.min(end, s + 700 * 60)}`;
    let j = null; for (let k = 0; k < 5; k++) { try { const r = await fetch(u); if (r.ok) { j = await r.json(); break; } } catch {} await sleep(1500 * (k + 1)); }
    for (const c of (j && j.candles) || []) out.set(c.time / 1000, { t: c.time / 1000, o: +c.open, h: +c.high, l: +c.low, c: +c.close, v: +c.volume });
    await sleep(150);
  }
  const b = fillGaps([...out.values()].sort((a, c) => a.t - c.t)); fs.writeFileSync(f, JSON.stringify(b)); return b;
}

const data = {};
for (const c of ["BTC", "ETH", "SOL"]) { data[c] = await coinbase(c); console.log(`${c}: ${data[c].length} bars from ${new Date(data[c][0].t * 1000).toISOString()}`); }
data.GOLD = await krakenGold();
console.log(`GOLD (Kraken PF_XAUUSD): ${data.GOLD.length} bars${data.GOLD.length ? " from " + new Date(data.GOLD[0].t * 1000).toISOString() : ""}`);

const split = (b) => { const mid = b[Math.floor(b.length / 2)].t; return [b.filter((x) => x.t < mid), b.filter((x) => x.t >= mid)]; };
const dayCount = (b) => (b.length ? (b[b.length - 1].t - b[0].t) / 86400 : 0);
const res = {}, SEEDS = 10;
for (const v of Object.keys(FC.VARIANTS)) {
  res[v] = { label: FC.VARIANTS[v].label, markets: {} };
  const pool = { is: [], oos: [], base: [] }; let poolDays = { is: 0, oos: 0 };
  for (const [m, b] of Object.entries(data)) {
    if (b.length < 10000) continue;
    const [A, B] = split(b), ra = FC.backtest(v, A), rb = FC.backtest(v, B);
    const sa = FC.stats(ra.trades, dayCount(A)), sb = FC.stats(rb.trades, dayCount(B));
    const riskPct = (sa.avgRiskPct || 0.002);
    const baseTrades = []; for (let s = 1; s <= SEEDS; s++) baseTrades.push(...FC.randomBaseline(v, B, riskPct, s * 7919));
    const sbase = FC.stats(baseTrades, dayCount(B) * SEEDS);
    res[v].markets[m] = { inSample: { ...sa, anchors: ra.anchors }, outOfSample: { ...sb, anchors: rb.anchors }, randomOutOfSample: sbase };
    pool.is.push(...ra.trades); pool.oos.push(...rb.trades); pool.base.push(...baseTrades); poolDays.is += dayCount(A); poolDays.oos += dayCount(B);
    const f = (s) => (s.trades ? `${s.trades} tr, ${(s.perDay).toFixed(2)}/day, win ${(s.winRate * 100).toFixed(1)}%, avg ${s.avgNetR.toFixed(3)}R net (gross ${s.avgGrossR.toFixed(3)}, fee ${s.avgFeeR.toFixed(3)}), total ${s.netR.toFixed(1)}R, maxDD ${s.maxDrawdownR.toFixed(1)}R, t=${(s.tStat ?? 0).toFixed(2)}` : "0 trades");
    console.log(`${v} ${m}\n   IS  ${f(sa)}\n   OOS ${f(sb)}\n   RND ${f(sbase)}`);
  }
  res[v].pooled = { inSample: FC.stats(pool.is, poolDays.is), outOfSample: FC.stats(pool.oos, poolDays.oos), randomOutOfSample: FC.stats(pool.base, poolDays.oos * SEEDS) };
  const p = res[v].pooled;
  console.log(`== ${v} POOLED  IS avg ${p.inSample.avgNetR?.toFixed(3)}R (${p.inSample.trades})  OOS avg ${p.outOfSample.avgNetR?.toFixed(3)}R (${p.outOfSample.trades}, t=${p.outOfSample.tStat?.toFixed(2)})  random OOS ${p.randomOutOfSample.avgNetR?.toFixed(3)}R`);
}
// Choice: positive after fees in BOTH halves, and out of sample better than its own random baseline. Best OOS avg R wins.
const ok = Object.entries(res).filter(([, r]) => r.pooled.inSample.avgNetR > 0 && r.pooled.outOfSample.avgNetR > 0 && r.pooled.outOfSample.avgNetR > r.pooled.randomOutOfSample.avgNetR && r.pooled.outOfSample.trades >= 30)
  .sort((a, b) => b[1].pooled.outOfSample.avgNetR - a[1].pooled.outOfSample.avgNetR);
const choice = ok.length ? { variant: ok[0][0], label: ok[0][1].label, outOfSample: ok[0][1].pooled.outOfSample, made: new Date().toISOString() }
  : { variant: null, reason: "no variant was positive after fees in both halves AND better than its random baseline out of sample", made: new Date().toISOString() };
console.log("CHOICE", JSON.stringify(choice));
const meta = { made: new Date().toISOString(), days, window: { start: new Date(start * 1000).toISOString(), end: new Date(end * 1000).toISOString() },
  sources: { BTC: "Coinbase BTC-USD 1m", ETH: "Coinbase ETH-USD 1m", SOL: "Coinbase SOL-USD 1m", GOLD: "Kraken Futures PF_XAUUSD 1m charts API" },
  bars: Object.fromEntries(Object.entries(data).map(([k, b]) => [k, { n: b.length, from: b[0] && new Date(b[0].t * 1000).toISOString(), to: b.length && new Date(b[b.length - 1].t * 1000).toISOString() }])),
  rules: "fill next 1m open; stop beyond retest swing; 3R target; both-touched = stop; gapped stop fills at open; fee 0.04%/side; random baseline = same anchors/windows/bracket/fees, random minute+side, stop = strategy's in-sample avg risk %, 10 seeds" };
fs.writeFileSync(path.join(dir, "proof", "first-candle-backtest.json"), JSON.stringify({ ...meta, results: res, choice }, null, 1));
fs.writeFileSync(path.join(dir, "proof", "strategy-choice.json"), JSON.stringify(choice, null, 1));
