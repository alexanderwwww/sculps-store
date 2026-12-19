#!/usr/bin/env node
// Backtest of the NY opening-range retest 1:2/1:3 (src/strategy/orbRetest.js). node bin/backtest-orb-retest.mjs
// Data: BTC/ETH/SOL = Binance USD-M perp 1m bars (bin/fetch-binance.mjs, 180 days). US100 = Kraken Futures PF_US100USD.
// Read first (2026-11-22): GET futures.kraken.com/api/charts/v1/{trade|mark|spot}/PF_US100USD/1m?from&to -> {candles:[{time ms,
// open,high,low,close (strings),volume}], more_candles}; max 1001 candles a call. "trade" candles start ~1 Sep and are
// almost empty (about one traded minute an hour, volume 0.0001-0.02), so they cannot carry a 1m backtest. "spot" (the index
// the perp tracks) has a candle every minute from ~25 Aug with volume always 0 and moves around the clock. US100 uses "spot".
// Split: each market's own bars, first half = IN-SAMPLE (one variant chosen, pooled), second half once. Random = every live
// day, random 1m fill 09:46-12:00 NY, random side, the variant's IS stop %, same R, flat 16:00 NY, 10 seeds.
// Writes proof/orb-retest-backtest.json and proof/orb-retest-choice.json (read by orbRetest.decide()).
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
if ((process.env.HTTPS_PROXY || process.env.https_proxy) && process.env.NODE_USE_ENV_PROXY !== "1") {
  const r = spawnSync(process.execPath, process.argv.slice(1), { stdio: "inherit", env: { ...process.env, NODE_USE_ENV_PROXY: "1", NODE_NO_WARNINGS: "1" } });
  process.exit(r.status ?? 1);
}
const O = await import("../src/strategy/orbRetest.js");
const L = await import("../src/strategy/lab.js");
const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), ".."), cache = path.join(dir, ".cache");
const read = (f) => JSON.parse(fs.readFileSync(path.join(cache, f), "utf8"));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const END = read("bn-BTC-1m.json").slice(-1)[0].t + 60;

async function us100() {
  const f = path.join(cache, `kf-spot-US100-${END}.json`); if (fs.existsSync(f)) return read(path.basename(f));
  const out = new Map(), from = Date.parse("2026-08-15T00:00:00Z") / 1000;
  for (let s = from; s < END; s += 900 * 60) {
    const u = `https://futures.kraken.com/api/charts/v1/spot/PF_US100USD/1m?from=${s}&to=${Math.min(END, s + 900 * 60)}`;
    let j = null; for (let k = 0; k < 5; k++) { try { const r = await fetch(u); if (r.ok) { j = await r.json(); break; } } catch {} await sleep(1500 * (k + 1)); }
    for (const c of (j && j.candles) || []) { const t = c.time / 1000; if (t < END) out.set(t, { t, o: +c.open, h: +c.high, l: +c.low, c: +c.close, v: 0 }); }
    await sleep(120);
  }
  const raw = [...out.values()].sort((a, b) => a.t - b.t), bars = [];
  for (const b of raw) { const p = bars[bars.length - 1]; if (p) for (let t = p.t + 60; t < b.t; t += 60) bars.push({ t, o: p.c, h: p.c, l: p.c, c: p.c, v: 0 }); bars.push(b); }
  fs.writeFileSync(f, JSON.stringify(bars)); return bars;
}
const data = { BTC: read("bn-BTC-1m.json"), ETH: read("bn-ETH-1m.json"), SOL: read("bn-SOL-1m.json"), US100: await us100() };
const ctx = {}, mid = {};
for (const [m, b] of Object.entries(data)) { ctx[m] = L.market(b, m); mid[m] = b[Math.floor(b.length / 2)].t; console.log(`${m}: ${b.length} bars ${new Date(b[0].t * 1000).toISOString().slice(0, 16)} .. ${new Date(b[b.length - 1].t * 1000).toISOString().slice(0, 16)} split ${new Date(mid[m] * 1000).toISOString().slice(0, 10)}`); }
const span = (m, h) => (h === "is" ? [-Infinity, mid[m]] : [mid[m], Infinity]);
const dayN = (m, h) => { const b = data[m]; return h === "is" ? (mid[m] - b[0].t) / 86400 : (b[b.length - 1].t - mid[m]) / 86400; };
const SEEDS = 10, MIN_IS = 30, MIN_OOS = 30;

const res = {};
for (const v of O.allVariants()) {
  const id = O.variantId(v), r = { markets: {} }, pool = { is: [], oos: [], rnd: [] }; let dIs = 0, dOos = 0;
  for (const m of Object.keys(data)) {
    const A = O.backtest(ctx[m], v, ...span(m, "is")), B = O.backtest(ctx[m], v, ...span(m, "oos"));
    const riskPct = A.trades.length ? A.trades.reduce((s, t) => s + t.riskPct, 0) / A.trades.length : 0.003;
    const rnd = []; for (let s = 1; s <= SEEDS; s++) rnd.push(...O.randomDays(ctx[m], riskPct, v.rr, s * 7919, ...span(m, "oos")));
    r.markets[m] = { liveDays: { is: A.days, oos: B.days }, inSample: L.summary(A.trades, dayN(m, "is")), outOfSample: L.summary(B.trades, dayN(m, "oos")), randomOutOfSample: L.summary(rnd, dayN(m, "oos") * SEEDS), _is: A.trades, _oos: B.trades, _rnd: rnd };
    pool.is.push(...A.trades); pool.oos.push(...B.trades); pool.rnd.push(...rnd); dIs += dayN(m, "is"); dOos += dayN(m, "oos");
  }
  r.pooled = { inSample: L.summary(pool.is, dIs), outOfSample: L.summary(pool.oos, dOos), randomOutOfSample: L.summary(pool.rnd, dOos * SEEDS) };
  res[id] = r;
}
const ids = Object.keys(res);
const pick = ids.filter((id) => res[id].pooled.inSample.trades >= MIN_IS).sort((a, b) => res[b].pooled.inSample.avgNetR - res[a].pooled.inSample.avgNetR)[0];
const P = res[pick], mk = Object.keys(data).filter((m) => P.markets[m].inSample.trades >= 5 && P.markets[m].inSample.avgNetR > 0);
const oos = mk.flatMap((m) => P.markets[m]._oos), rnd = mk.flatMap((m) => P.markets[m]._rnd), isT = mk.flatMap((m) => P.markets[m]._is);
const dO = mk.reduce((s, m) => s + dayN(m, "oos"), 0), dI = mk.reduce((s, m) => s + dayN(m, "is"), 0);
const sO = L.summary(oos, dO), sR = L.summary(rnd, dO * SEEDS), sI = L.summary(isT, dI);
const verdict = !mk.length ? "FAILS" : sO.trades >= MIN_OOS && sO.avgNetR > 0 && sO.avgNetR > (sR.avgNetR ?? -Infinity) && sO.tStat >= 2 ? "SURVIVES"
  : sO.trades >= 20 && sO.avgNetR > 0 && sO.avgNetR > (sR.avgNetR ?? -Infinity) ? "WEAK" : "FAILS";
const rep = L.replay(oos); delete rep.trades;
const f = (s) => (s.trades ? `${s.trades}tr win ${(s.winRate * 100).toFixed(0)}% ${s.avgNetR}R t=${s.tStat} $${s.usdAt25} DD$${s.maxDrawdownUsdAt25}` : "0");
for (const id of ids) console.log(`${id.padEnd(12)} IS ${f(res[id].pooled.inSample).padEnd(52)} OOS ${f(res[id].pooled.outOfSample)}`);
console.log(`PICK ${pick} on [${mk.join(",")}] IS ${f(sI)} | OOS ${f(sO)} | RND ${f(sR)} | ${verdict}`);
for (const m of Object.keys(data)) console.log(`  ${m.padEnd(6)} IS ${f(P.markets[m].inSample).padEnd(52)} OOS ${f(P.markets[m].outOfSample)}`);
const posOos = ids.filter((id) => res[id].pooled.outOfSample.trades >= 20 && res[id].pooled.outOfSample.avgNetR > 0).length;
for (const id of ids) for (const m of Object.keys(data)) { const c = res[id].markets[m]; delete c._is; delete c._oos; delete c._rnd; }
const choice = verdict === "SURVIVES" ? { variant: pick, markets: mk, outOfSample: sO, randomOutOfSample: sR } : { variant: null, reason: `NY opening-range retest: in-sample pick ${pick}${mk.length ? ` on ${mk.join(",")}` : ""} ${verdict === "WEAK" ? "was positive but not significant" : "did not hold"} out of sample (${sO.trades || 0} trades, ${sO.avgNetR ?? "n/a"}R, t=${sO.tStat ?? "n/a"}; random ${sR.avgNetR ?? "n/a"}R)` };
choice.made = new Date().toISOString(); choice.verdict = verdict;
fs.writeFileSync(path.join(dir, "proof", "orb-retest-backtest.json"), JSON.stringify({ made: choice.made, split: Object.fromEntries(Object.entries(mid).map(([m, t]) => [m, new Date(t * 1000).toISOString()])),
  data: { BTC: "Binance BTCUSDT perp 1m", ETH: "Binance ETHUSDT perp 1m", SOL: "Binance SOLUSDT perp 1m", US100: "Kraken PF_US100USD spot index 1m (trade candles too thin)" },
  rules: "range 09:30-09:45 NY; first 1m/5m close beyond = break; 1m candle into the range that closes back beyond with a body in the break direction = entry at next 1m open; close through the far side kills it; stop wick (lab.structStop) or 1.5 x ATR5m; 2R/3R; entries to 12:00 NY, flat 16:00 NY; weekdays; one per day per market; fee 0.04%/side",
  pick, markets: mk, verdict, inSample: sI, outOfSample: sO, randomOutOfSample: sR, outOfSampleAccountReplay: rep, variantsPositiveOutOfSample: `${posOos}/${ids.length}`, results: res, choice }, null, 1));
fs.writeFileSync(path.join(dir, "proof", "orb-retest-choice.json"), JSON.stringify(choice, null, 1));
console.log(`variants positive OOS ${posOos}/${ids.length} | replay ${JSON.stringify(rep)} | CHOICE ${JSON.stringify(choice).slice(0, 300)}`);
