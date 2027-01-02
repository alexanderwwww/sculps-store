#!/usr/bin/env node
// Backtest of the classic opening range breakout (src/strategy/orb.js). node bin/backtest-orb.mjs [days=180]
// Same data, cache files, split and baseline method as bin/backtest-first-candle.mjs: Coinbase 1m BTC/ETH/SOL,
// Kraken Futures PF_XAUUSD 1m for gold (the API serves it from 5 Aug). First half of each market's bars = IN-SAMPLE,
// where ONE variant is chosen (pooled over the markets, plus each market's own best); the second half confirms it ONCE.
// Writes proof/orb-backtest.json (every variant x market) and proof/orb-choice.json (read by orb.decide()).
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
if ((process.env.HTTPS_PROXY || process.env.https_proxy) && process.env.NODE_USE_ENV_PROXY !== "1") {
  const r = spawnSync(process.execPath, process.argv.slice(1), { stdio: "inherit", env: { ...process.env, NODE_USE_ENV_PROXY: "1", NODE_NO_WARNINGS: "1" } });
  process.exit(r.status ?? 1);
}
const O = await import("../src/strategy/orb.js");
const { fillGaps } = await import("../../src/lib/indicators.js");
const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const days = +(process.argv[2] || 180), cache = path.join(dir, ".cache"); fs.mkdirSync(cache, { recursive: true });
const end = Math.floor(Date.now() / 86400000) * 86400, start = end - days * 86400;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Loaders: identical to backtest-first-candle.mjs, so both read the same cached bars.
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
for (const c of ["BTC", "ETH", "SOL"]) data[c] = await coinbase(c);
data.GOLD = await krakenGold();
for (const [m, b] of Object.entries(data)) console.log(`${m}: ${b.length} bars ${new Date(b[0].t * 1000).toISOString()} .. ${new Date(b[b.length - 1].t * 1000).toISOString()}`);

// Alex's account (amethystus brain.js DEFAULT_LIMITS): $5,000 Kraken Prop, leverage BTC 10x, ETH 5x, GOLD 5x, others 2x.
const ACCOUNT = { riskUsd: 15, equity: 5000, lev: { BTC: 10, ETH: 5, GOLD: 5, SOL: 2 } };
const pct = (r) => (r * ACCOUNT.riskUsd / ACCOUNT.equity) * 100;
const SEEDS = 10, MIN_IS = 30, MIN_OOS = 30, MIN_MKT = 20;
const ctx = {}, mid = {};
for (const [m, b] of Object.entries(data)) { ctx[m] = O.makeContext(b); mid[m] = b[Math.floor(b.length / 2)].t; }
const span = (m, half) => (half === "is" ? [-Infinity, mid[m]] : [mid[m], Infinity]);
const dayCount = (m, half) => { const b = data[m]; return half === "is" ? (mid[m] - b[0].t) / 86400 : (b[b.length - 1].t - mid[m]) / 86400; };
const slim = (s) => s.trades ? { trades: s.trades, winRate: +s.winRate.toFixed(3), avgNetR: +s.avgNetR.toFixed(3), avgGrossR: +s.avgGrossR.toFixed(3), avgFeeR: +s.avgFeeR.toFixed(3),
  netR: +s.netR.toFixed(2), netPct: +pct(s.netR).toFixed(2), maxDrawdownR: +s.maxDrawdownR.toFixed(2), maxDrawdownPct: +pct(s.maxDrawdownR).toFixed(2), tStat: s.tStat == null ? null : +s.tStat.toFixed(2), avgRiskPct: +(s.avgRiskPct * 100).toFixed(3) } : { trades: 0 };

const res = {};
for (const v of O.allVariants()) {
  const id = O.variantId(v), r = { markets: {} }, pool = { is: [], oos: [], rnd: [] }, pd = { is: 0, oos: 0 };
  for (const m of Object.keys(data)) {
    const A = O.backtestOrb(ctx[m], v, ...span(m, "is")), B = O.backtestOrb(ctx[m], v, ...span(m, "oos"));
    const sa = O.stats(A.trades, dayCount(m, "is")), sb = O.stats(B.trades, dayCount(m, "oos"));
    const riskPct = sa.avgRiskPct || 0.003, rr = A.trades.length ? A.trades.reduce((s, t) => s + t.rr, 0) / A.trades.length : parseFloat(v.target) || 1;
    const rnd = []; for (let s = 1; s <= SEEDS; s++) rnd.push(...O.randomOrb(ctx[m], v, riskPct, rr, s * 7919, ...span(m, "oos")));
    const sr = O.stats(rnd, dayCount(m, "oos") * SEEDS);
    r.markets[m] = { inSample: slim(sa), outOfSample: slim(sb), randomOutOfSample: slim(sr), sizing: O.sizing([...A.trades, ...B.trades], { ...ACCOUNT, lev: ACCOUNT.lev[m] }), _is: sa, _oos: sb, _rnd: sr };
    pool.is.push(...A.trades); pool.oos.push(...B.trades); pool.rnd.push(...rnd); pd.is += dayCount(m, "is"); pd.oos += dayCount(m, "oos");
  }
  r.pooled = { inSample: O.stats(pool.is, pd.is), outOfSample: O.stats(pool.oos, pd.oos), randomOutOfSample: O.stats(pool.rnd, pd.oos * SEEDS) };
  res[id] = r;
}

// ----- choose on the first half only -----
const ids = Object.keys(res);
const isBest = (get, min) => ids.filter((id) => (get(id).trades || 0) >= min).sort((a, b) => get(b).avgNetR - get(a).avgNetR)[0];
const confirm = (s, rnd, min) => s.trades >= min && s.avgNetR > 0 && s.avgNetR > (rnd.avgNetR ?? -Infinity);
const pooledPick = isBest((id) => res[id].pooled.inSample, MIN_IS);
const picks = { pooled: { variant: pooledPick, inSample: slim(res[pooledPick].pooled.inSample), outOfSample: slim(res[pooledPick].pooled.outOfSample), randomOutOfSample: slim(res[pooledPick].pooled.randomOutOfSample) } };
picks.pooled.isPositive = res[pooledPick].pooled.inSample.avgNetR > 0;
picks.pooled.confirmed = picks.pooled.isPositive && confirm(res[pooledPick].pooled.outOfSample, res[pooledPick].pooled.randomOutOfSample, MIN_OOS);
for (const m of Object.keys(data)) {
  const id = isBest((x) => res[x].markets[m]._is, MIN_MKT), c = res[id].markets[m];
  picks[m] = { variant: id, inSample: c.inSample, outOfSample: c.outOfSample, randomOutOfSample: c.randomOutOfSample, sizing: c.sizing,
    isPositive: c._is.avgNetR > 0, confirmed: c._is.avgNetR > 0 && confirm(c._oos, c._rnd, MIN_MKT) };
}
// How many of all 192 x 4 cells are positive out of sample (context for the multiple-testing risk, NOT used to choose).
let cells = 0, posOos = 0; for (const id of ids) for (const m of Object.keys(data)) { cells++; if ((res[id].markets[m]._oos.avgNetR ?? -1) > 0) posOos++; }

const winners = Object.entries(picks).filter(([, p]) => p.confirmed);
let choice;
// Markets for a pooled pick: those where the pick was positive IN-SAMPLE (decided on the first half only).
if (picks.pooled.confirmed) choice = { variant: pooledPick, markets: Object.keys(data).filter((m) => (res[pooledPick].markets[m]._is.avgNetR ?? -1) > 0),
  how: "pooled in-sample best, confirmed out of sample; markets = those positive in-sample", outOfSample: picks.pooled.outOfSample, randomOutOfSample: picks.pooled.randomOutOfSample };
else if (winners.length) { const [m, p] = winners[0]; choice = { variant: p.variant, markets: [m], how: `${m} in-sample best, confirmed out of sample` }; }
else choice = { variant: null, reason: "no opening-range-breakout variant chosen in-sample was positive after fees AND better than random out of sample" };
choice.made = new Date().toISOString();

for (const [k, p] of Object.entries(picks)) {
  const f = (s) => s.trades ? `${s.trades} tr win ${(s.winRate * 100).toFixed(0)}% avg ${s.avgNetR.toFixed(3)}R net ${s.netPct}% DD ${s.maxDrawdownPct}%` : "0 trades";
  console.log(`${k.padEnd(6)} ${p.variant.padEnd(28)} IS ${f(p.inSample)} | OOS ${f(p.outOfSample)} | RND ${f(p.randomOutOfSample)} | ${p.confirmed ? "CONFIRMED" : "fails"}`);
}
console.log(`cells positive OOS: ${posOos}/${cells}`);
const sz = Object.fromEntries(Object.keys(data).map((m) => { const all = ids.map((id) => res[id].markets[m].sizing).filter(Boolean);
  return [m, { lev: ACCOUNT.lev[m], capUsd: ACCOUNT.equity * ACCOUNT.lev[m], maxNotional: Math.round(Math.max(...all.map((s) => s.maxNotional))), worstOverCapPct: +Math.max(...all.map((s) => s.overCapPct)).toFixed(3), variantsEverOver: all.filter((s) => s.overCap > 0).length }]; }));
console.log("sizing $15", JSON.stringify(sz));
console.log("CHOICE", JSON.stringify(choice));

for (const id of ids) for (const m of Object.keys(data)) { const c = res[id].markets[m]; delete c._is; delete c._oos; delete c._rnd; }
for (const id of ids) for (const k of ["inSample", "outOfSample", "randomOutOfSample"]) res[id].pooled[k] = slim(res[id].pooled[k]);
const meta = { made: new Date().toISOString(), days, window: { start: new Date(start * 1000).toISOString(), end: new Date(end * 1000).toISOString() },
  split: Object.fromEntries(Object.entries(mid).map(([m, t]) => [m, new Date(t * 1000).toISOString()])),
  bars: Object.fromEntries(Object.entries(data).map(([k, b]) => [k, { n: b.length, from: new Date(b[0].t * 1000).toISOString(), to: new Date(b[b.length - 1].t * 1000).toISOString() }])),
  account: ACCOUNT, rules: "ranges 5/15/30/60m after NY 09:30 or London 08:00 (DST-correct); entry = first 5m close beyond range, filled at next 1m open; stop mid|far; target 1R/1.5R/2R/range height; filter none|1h EMA20 trend|prior UTC day; weekdays; entries 4h after open; flat 22:55 Athens; both-touched = stop; fee 0.04%/side; random = same days/window/flat time/fees, random 5m slot + side, stop = variant's IS avg risk %, target = its IS avg R, 10 seeds. Net % and DD % = R x $15 / $5,000." };
fs.writeFileSync(path.join(dir, "proof", "orb-backtest.json"), JSON.stringify({ ...meta, picks, cellsPositiveOutOfSample: `${posOos}/${cells}`, sizing: sz, results: res, choice }, null, 1));
fs.writeFileSync(path.join(dir, "proof", "orb-choice.json"), JSON.stringify(choice, null, 1));
