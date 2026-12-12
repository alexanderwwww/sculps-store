#!/usr/bin/env node
// Smart-money rules backtest (src/strategy/smartMoney.js on the lab.js bench). node bin/backtest-smart-money.mjs [families]
// Data: bin/fetch-binance.mjs (Binance USD-M perps 1m klines with taker volume, 5m metrics, aggTrades large prints) and
// Kraken Futures hourly funding (.cache/kf-funding-<COIN>.json, GET futures.kraken.com/derivatives/api/v4/historicalfundingrates).
// Method (same as the ORB test): first half of the 180 days = IN-SAMPLE, where ONE variant per family is chosen (best pooled
// average net R with >= 60 trades); the second half confirms it ONCE. Markets for the pick = those positive in-sample.
// Baseline: lab.randomLike, 5 seeds, same stop %, R and max hold, random minute of the same day, random side.
// Verdict: SURVIVES = out of sample avg net R > 0, above random, t >= 2 and >= 60 trades; WEAK = > 0 and above random but t < 2;
// FAILS otherwise. Writes proof/smart-money-backtest.json.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as L from "../src/strategy/lab.js";
import * as SM from "../src/strategy/smartMoney.js";

const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), ".."), cache = path.join(dir, ".cache");
const want = process.argv[2] === "none" ? [] : (process.argv[2] || "sweep,fvg,bos,funding,oi,top,big,taker").split(","); // "none" = only rewrite the choice from the saved results
const MARKETS = ["BTC", "ETH", "SOL", "XRP", "GOLD", "ADA", "AVAX", "DOGE", "LINK", "LTC", "SUI"].filter((m) => fs.existsSync(path.join(cache, `bn-${m}-1m.json`)));
const read = (f) => JSON.parse(fs.readFileSync(path.join(cache, f), "utf8"));
const ctx = {}, metrics = {}, funding = {}, big = {};
for (const m of MARKETS) {
  ctx[m] = L.market(read(`bn-${m}-1m.json`), m);
  if (fs.existsSync(path.join(cache, `bn-${m}-metrics.json`))) metrics[m] = read(`bn-${m}-metrics.json`);
  if (fs.existsSync(path.join(cache, `kf-funding-${m}.json`))) funding[m] = read(`kf-funding-${m}.json`).rates.map((r) => ({ t: Date.parse(r.timestamp) / 1000, rate: r.relativeFundingRate }));
  if (fs.existsSync(path.join(cache, `bn-${m}-big.json`))) { const b = read(`bn-${m}-big.json`); if ((b.done || []).length >= 170) big[m] = b; }
}
const b0 = ctx.BTC.b1, START = b0[0].t, END = b0[b0.length - 1].t + 60, SPLIT = START + Math.floor((END - START) / 86400 / 2) * 86400;
const half = { is: [START, SPLIT], oos: [SPLIT, END] }, daysOf = (h) => (half[h][1] - half[h][0]) / 86400;
console.log(`markets ${MARKETS.join(",")} | ${new Date(START * 1000).toISOString().slice(0, 10)} .. ${new Date(END * 1000).toISOString().slice(0, 10)} split ${new Date(SPLIT * 1000).toISOString().slice(0, 10)} | big prints: ${Object.keys(big).join(",") || "none"}`);

// br "tight" = the live bracket (structure stop when the rule has one, else 1.5 x ATR5m; 4 h max hold); "wide" = 6 x ATR5m
// (about 1.5 x the 1h ATR) and a 24 h hold, so the 0.08% round-trip fee is a few hundredths of R instead of 0.2-0.4 R.
const grid = (o) => Object.entries(o).reduce((acc, [k, vs]) => acc.flatMap((a) => vs.map((v) => ({ ...a, [k]: v }))), [{}]).map((p) => ({ ...p, hold: p.br === "wide" ? 1440 : 240 }));
const BR = { rr: [1.5, 2, 3], br: ["tight", "wide"] };
const FAM = {
  sweep: { label: "Liquidity sweep of prior-day / Asia / London high-low, then reclaim", grid: grid({ level: ["pd", "asia", "london", "all"], reclaim: [1, 3], ...BR }), gen: (m, p) => SM.sweepSignals(ctx[m], p) },
  fvg: { label: "Fair value gap retest", grid: grid({ tf: [5, 15], disp: [1, 1.5], trend: ["none", "ema"], ...BR }), gen: (m, p) => SM.fvgSignals(ctx[m], p) },
  bos: { label: "Break of structure", grid: grid({ tf: [15, 60], k: [2, 3], stop: ["swing", "atr"], ...BR }), gen: (m, p) => SM.bosSignals(ctx[m], p) },
  funding: { label: "Funding-rate extreme (Kraken hourly)", grid: grid({ th: [1.5, 2, 2.5], mode: ["contra", "with"], ...BR }), gen: (m, p) => (funding[m] ? SM.fundingSignals(ctx[m], funding[m], p) : []) },
  oi: { label: "Open interest change vs price (incl. liquidation-cascade fade = unwind-fade on 15m)", grid: grid({ w: [3, 12, 48], th: [2, 3], mode: ["build-follow", "build-fade", "unwind-fade", "unwind-follow"], ...BR }), gen: (m, p) => (metrics[m] ? SM.oiSignals(ctx[m], metrics[m], p) : []) },
  top: { label: "Binance top-trader positioning change", grid: grid({ w: [12, 48], th: [2, 3], div: [false, true], mode: ["follow", "fade"], ...BR }), gen: (m, p) => (metrics[m] ? SM.topTraderSignals(ctx[m], metrics[m], p) : []) },
  big: { label: "Large taker prints (Binance aggTrades per taker order)", grid: grid({ src: ["big"], cut: [250e3, 1e6], w: [5, 15], th: [2, 3], mode: ["follow", "fade"], ...BR }), gen: (m, p) => (big[m] ? SM.flowSignals(ctx[m], big[m], p) : []) },
  taker: { label: "Taker buy/sell imbalance (all trades, klines)", grid: grid({ src: ["taker"], w: [5, 15, 60], th: [2, 3], mode: ["follow", "fade"], ...BR }), gen: (m, p) => SM.flowSignals(ctx[m], null, p) },
};
const vid = (p) => Object.entries(p).map(([k, v]) => `${k}=${v}`).join(",");
// signal list -> trades (bracket: structure stop when the rule gives one, else 1.5 x ATR; target rr; max hold)
function tradesFor(m, sigs, p, h) {
  const [a, b] = half[h], out = [];
  for (const s of sigs) {
    if (s.t < a || s.t + p.hold * 60 > b) continue;
    const t = L.trade(ctx[m], s.t, s.dir, p.br === "wide" ? { stopAtr: 6, rr: p.rr, maxHoldMin: p.hold } : { rr: p.rr, maxHoldMin: p.hold, ...(s.stopPrice != null ? { stopPrice: s.stopPrice } : {}) });
    if (t) out.push({ ...t, market: m, why: s.why });
  }
  return out;
}
const SEEDS = 5, MIN_IS = 60, MIN_OOS = 60;
const verdict = (o, r) => (o.trades >= MIN_OOS && o.avgNetR > 0 && o.avgNetR > (r.avgNetR ?? -Infinity) && o.tStat >= 2 ? "SURVIVES" : o.trades >= 20 && o.avgNetR > 0 && o.avgNetR > (r.avgNetR ?? -Infinity) ? "WEAK" : "FAILS");

const report = { made: new Date().toISOString(), window: { start: new Date(START * 1000).toISOString(), split: new Date(SPLIT * 1000).toISOString(), end: new Date(END * 1000).toISOString() },
  markets: MARKETS, account: L.ACCOUNT, bench: L.LAB, method: "first half picks one variant per family (best pooled avg net R, >= 60 trades); second half confirms once; random = same stop %, R, hold, random minute of the same UTC day and random side, 5 seeds; fee 0.04%/side; $ at $25 risk fees in, leverage-capped",
  families: {} };
for (const [fam, F] of Object.entries(FAM)) {
  if (!want.includes(fam)) continue;
  const t0 = Date.now(), cells = [];
  for (const p of F.grid) {
    const per = {}; for (const m of MARKETS) { const s = F.gen(m, p); per[m] = { is: tradesFor(m, s, p, "is"), oos: tradesFor(m, s, p, "oos") }; }
    const is = MARKETS.flatMap((m) => per[m].is), oos = MARKETS.flatMap((m) => per[m].oos);
    cells.push({ p, per, sIs: L.summary(is, daysOf("is")), sOos: L.summary(oos, daysOf("oos")) });
  }
  const ok = cells.filter((c) => c.sIs.trades >= MIN_IS).sort((a, b) => b.sIs.avgNetR - a.sIs.avgNetR);
  const posOos = cells.filter((c) => c.sOos.trades >= 20 && c.sOos.avgNetR > 0).length;
  if (!ok.length) { report.families[fam] = { label: F.label, variants: cells.length, verdict: "FAILS", reason: "no variant with >= 60 in-sample trades" }; console.log(`${fam}: no variant with enough trades`); continue; }
  const best = ok[0], mk = MARKETS.filter((m) => { const s = L.summary(best.per[m].is, daysOf("is")); return s.trades >= 5 && s.avgNetR > 0; });
  const oosTr = mk.flatMap((m) => best.per[m].oos), rnd = []; for (let k = 1; k <= SEEDS; k++) rnd.push(...L.randomLike(ctx, oosTr, k * 7919));
  const isTr = mk.flatMap((m) => best.per[m].is), sIs = L.summary(isTr, daysOf("is")), sOos = L.summary(oosTr, daysOf("oos")), sR = L.summary(rnd, daysOf("oos") * SEEDS);
  const rep = L.replay(oosTr); delete rep.trades;
  const v = verdict(sOos, sR);
  report.families[fam] = { label: F.label, variants: cells.length, pick: vid(best.p), params: best.p, markets: mk, verdict: v,
    inSamplePooledAllMarkets: best.sIs, inSample: sIs, outOfSample: sOos, randomOutOfSample: sR, outOfSampleAccountReplay: rep,
    perMarketOutOfSample: Object.fromEntries(MARKETS.map((m) => [m, { inSample: L.summary(best.per[m].is, daysOf("is")), outOfSample: L.summary(best.per[m].oos, daysOf("oos")), chosen: mk.includes(m) }])),
    variantsPositiveOutOfSample: `${posOos}/${cells.length}`,
    top5InSample: ok.slice(0, 5).map((c) => ({ v: vid(c.p), is: c.sIs.avgNetR, isN: c.sIs.trades, oos: c.sOos.avgNetR, oosN: c.sOos.trades, oosT: c.sOos.tStat })) };
  const f = (s) => (s.trades ? `${s.trades}tr win ${(s.winRate * 100).toFixed(0)}% ${s.avgNetR}R t=${s.tStat} $${s.usdAt25} DD$${s.maxDrawdownUsdAt25}` : "0");
  console.log(`${fam.padEnd(8)} ${vid(best.p).padEnd(48)} [${mk.join(",")}] IS ${f(sIs)} | OOS ${f(sOos)} | RND ${f(sR)} | ${v} | pos OOS ${posOos}/${cells.length} | ${((Date.now() - t0) / 1000).toFixed(0)}s`);
}
const out = path.join(dir, "proof", "smart-money-backtest.json");
const prev = fs.existsSync(out) ? JSON.parse(fs.readFileSync(out, "utf8")) : { families: {} };
const families = { ...prev.families, ...report.families };
fs.writeFileSync(out, JSON.stringify({ ...report, made: want.length ? report.made : prev.made, families }, null, 1));
console.log(`wrote ${out}`);
// The CHIEF's choice (smartMoney.decide): only families whose pick SURVIVED out of sample. Written here, never by hand.
const rules = Object.entries(families).filter(([, f]) => f.verdict === "SURVIVES").map(([family, f]) => ({ family, params: f.params, markets: f.markets, outOfSample: f.outOfSample }));
const choice = { made: new Date().toISOString(), rules, ...(rules.length ? {} : { reason: `no smart-money rule survived out of sample after fees (${Object.entries(families).map(([k, f]) => `${k} ${f.verdict}`).join(", ")})` }) };
fs.writeFileSync(path.join(dir, "proof", "smart-money-choice.json"), JSON.stringify(choice, null, 1));
console.log("CHOICE", JSON.stringify(choice));
