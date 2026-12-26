#!/usr/bin/env node
// Smart-wallet copy test on Hyperliquid fills (bin/fetch-hl-wallets.mjs) with Binance perp 1m bars (bin/fetch-binance.mjs).
// node bin/backtest-smart-wallets.mjs
// 1. Wallets: a random pool of leaderboard wallets with >= $100M lifetime volume (no PnL ranking, so no look-ahead),
//    ranked by their perp PnL in the FIRST half only (portfolio history cut at the split); fills fetched for the best 150.
// 2. Events: every position open / flip on our markets (smartWallets.positionEvents). We copy it delaySec later at the next
//    1m open on Binance prices (Kraken Prop fills will differ by the basis; fee 0.04%/side as on Kraken).
// 3. Variants (all chosen on the first half): delay 60 s / 300 s; exit = live bracket 1.5 x ATR 2R 4h, 1R 4h, 3R 24h, or
//    "mirror" (out when the wallet is out, seen delaySec later; protective stop 1.5 x ATR; 24 h cap); minimum entry size;
//    wallet set = all 150 / those whose first-half copies were positive / their top 10 / FADE those whose copies lost;
//    k = 1 (any one wallet) or 2 (a second wallet on the same side and market within 60 min).
// 4. The second half confirms the one pick once, against lab.randomLike (5 seeds) and through Alex's live limits (lab.replay).
// Writes proof/smart-wallets-backtest.json and, only when the pick survives, state/smart-wallets.json (read by smartWallets.decide).
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as L from "../src/strategy/lab.js";
import * as W from "../src/strategy/smartWallets.js";

const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), ".."), cache = path.join(dir, ".cache");
const read = (f) => JSON.parse(fs.readFileSync(path.join(cache, f), "utf8"));
const R = read("hl-ranked.json"), START = R.START, SPLIT = R.SPLIT, END = R.END;
const MARKETS = [...new Set(Object.values(W.COIN_MARKET))].filter((m) => fs.existsSync(path.join(cache, `bn-${m}-1m.json`)));
const ctx = Object.fromEntries(MARKETS.map((m) => [m, L.market(read(`bn-${m}-1m.json`), m)]));
const isPnl = new Map(R.ranked.map((x) => [x.a, x.isPnl]));
const files = fs.readdirSync(path.join(cache, "hl-fills")).filter((f) => f.endsWith(".json"));
const DELAYS = [60, 300], EXITS = { b2: { stopAtr: 1.5, rr: 2, maxHoldMin: 240 }, b1: { stopAtr: 1.5, rr: 1, maxHoldMin: 240 }, b3: { stopAtr: 1.5, rr: 3, maxHoldMin: 1440 }, mirror: "mirror" };
const MINUSD = [0, 100e3, 1e6], SELS = ["all", "pos", "top10", "fadeNeg"], KS = [1, 2];
console.log(`markets ${MARKETS.join(",")} | wallets with fills ${files.length} | split ${new Date(SPLIT * 1000).toISOString().slice(0, 10)}`);

// ---------- events and their copy outcome for every (delay, exit) ----------
const wallets = [], coverage = [];
for (const f of files) {
  const j = read(`hl-fills/${f}`), a = j.a;
  const firstS = j.firstMs ? j.firstMs / 1000 : null;
  coverage.push({ a, total: j.total, truncated: j.truncated, from: firstS });
  if (j.truncated && (!firstS || firstS > SPLIT)) continue; // 10000-fill cap: no first-half history, cannot be chosen fairly
  const evs = {};
  for (const d of DELAYS) evs[d] = W.positionEvents(j.fills, d).filter((e) => ctx[e.market] && e.t >= START && e.t + d < END - 86400).map((e) => ({ ...e, wallet: a }));
  // own realized perp PnL from fills (all coins), first half and second half
  let own = { is: 0, oos: 0 }; for (const x of j.fills) { const t = x.t / 1000; if (t >= START && t < SPLIT) own.is += x.pnl - x.fee; else if (t >= SPLIT && t < END) own.oos += x.pnl - x.fee; }
  // history coverage: a truncated wallet's first half is only partly seen
  wallets.push({ a, evs, own, truncated: j.truncated, from: firstS, total: j.total, isPnl: isPnl.get(a) });
}
const outcome = new Map(); // key wallet|t|market|delay|exit -> trade or null
function copy(e, d, xk) {
  const key = `${e.wallet}|${e.t}|${e.market}|${d}|${xk}`; if (outcome.has(key)) return outcome.get(key);
  const fillT = L.nextBar(e.t + d), X = EXITS[xk];
  const tr = X === "mirror" ? L.trade(ctx[e.market], fillT, e.dir, { stopAtr: 1.5, rr: 50, maxHoldMin: 1440, ...(e.exitT ? { exitAt: L.nextBar(e.exitT + d) } : {}) })
    : L.trade(ctx[e.market], fillT, e.dir, X);
  const r = tr ? { ...tr, market: e.market, wallet: e.wallet, holdMin: X === "mirror" ? 1440 : X.maxHoldMin } : null;
  outcome.set(key, r); return r;
}
const half = (t) => (t < SPLIT ? "is" : "oos");
const days = { is: (SPLIT - START) / 86400, oos: (END - SPLIT) / 86400 };

// ---------- variants ----------
const results = [];
for (const d of DELAYS) for (const xk of Object.keys(EXITS)) for (const minUsd of MINUSD) {
  // per-wallet first-half copy record (k = 1), for the wallet sets
  const perW = wallets.map((w) => { const tr = w.evs[d].filter((e) => half(e.t) === "is" && e.usdIn >= minUsd).map((e) => copy(e, d, xk)).filter(Boolean);
    const s = L.summary(tr, days.is); return { a: w.a, n: s.trades || 0, avg: s.avgNetR ?? 0, sum: s.netR ?? 0, own: w.own.is }; });
  const sets = {
    all: new Set(wallets.map((w) => w.a)),
    pos: new Set(perW.filter((x) => x.n >= 10 && x.avg > 0 && x.own > 0).map((x) => x.a)),
    top10: new Set(perW.filter((x) => x.n >= 10 && x.avg > 0 && x.own > 0).sort((p, q) => q.sum - p.sum).slice(0, 10).map((x) => x.a)),
    fadeNeg: new Set(perW.filter((x) => x.n >= 10 && x.avg < 0).map((x) => x.a)),
  };
  for (const sel of SELS) for (const k of KS) {
    const set = sets[sel], sign = sel === "fadeNeg" ? -1 : 1; if (!set.size) continue;
    const evAll = wallets.filter((w) => set.has(w.a)).flatMap((w) => w.evs[d]).filter((e) => e.usdIn >= minUsd);
    const sig = W.consensus(evAll, k, 60);
    const tr = { is: [], oos: [] };
    for (const e of sig) { const t = copy(e, d, xk); if (!t) continue; const x = sign > 0 ? t : flip(e, d, xk); if (x) tr[half(e.t)].push({ ...x, wallets: e.wallets || [e.wallet] }); }
    results.push({ v: { delaySec: d, exit: xk, minUsd, sel, k }, set: [...set], perW, is: tr.is, oos: tr.oos, sIs: L.summary(tr.is, days.is), sOos: L.summary(tr.oos, days.oos) });
  }
}
// the fade copy: same fill, opposite side, same bracket
function flip(e, d, xk) { return copy({ ...e, dir: -e.dir, wallet: e.wallet + ":fade" }, d, xk); }

const vid = (v) => `d${v.delaySec}-${v.exit}-min${v.minUsd / 1e3}K-${v.sel}-k${v.k}`;
const ok = results.filter((r) => r.sIs.trades >= 60).sort((a, b) => b.sIs.avgNetR - a.sIs.avgNetR);
const best = ok[0];
if (!best) {
  const msg = `no wallet-copy variant reached 60 first-half trades (${wallets.length} wallets with fills)`;
  fs.writeFileSync(path.join(dir, "state", "smart-wallets.json"), JSON.stringify({ made: new Date().toISOString(), verdict: "FAILS", variant: null, reason: msg }, null, 1));
  console.log(msg); process.exit(0);
}
const rnd = []; for (let s = 1; s <= 5; s++) rnd.push(...L.randomLike(ctx, best.oos, s * 7919));
const sR = L.summary(rnd, days.oos * 5), sO = best.sOos;
const verdict = sO.trades >= 60 && sO.avgNetR > 0 && sO.avgNetR > (sR.avgNetR ?? -Infinity) && sO.tStat >= 2 ? "SURVIVES" : sO.trades >= 20 && sO.avgNetR > 0 && sO.avgNetR > (sR.avgNetR ?? -Infinity) ? "WEAK" : "FAILS";
const rep = L.replay(best.oos); delete rep.trades;
const perMarket = Object.fromEntries(MARKETS.map((m) => [m, { inSample: L.summary(best.is.filter((t) => t.market === m), days.is), outOfSample: L.summary(best.oos.filter((t) => t.market === m), days.oos) }]));
const perWallet = best.set.map((a) => { const w = wallets.find((x) => x.a === a), p = best.perW.find((x) => x.a === a);
  return { address: a, firstHalfPerpPnlUsd: Math.round(w.isPnl ?? 0), ownRealizedUsd: { is: Math.round(w.own.is), oos: Math.round(w.own.oos) }, copyInSample: { trades: p.n, avgNetR: +p.avg.toFixed(3) },
    copyOutOfSample: L.summary(best.oos.filter((t) => (t.wallets || [t.wallet]).includes(a)), days.oos), fillsSeen: w.total, truncated: w.truncated, historyFrom: w.from ? new Date(w.from * 1000).toISOString().slice(0, 10) : null }; });
// do they move together? share of all-wallet opens with another top-150 wallet on the same side and market within 60 min
const allEv = wallets.flatMap((w) => w.evs[60]), together = W.consensus(allEv, 2, 60).length;
const f = (s) => (s.trades ? `${s.trades}tr ${s.perDay}/day win ${(s.winRate * 100).toFixed(0)}% ${s.avgNetR}R t=${s.tStat} $${s.usdAt25} DD$${s.maxDrawdownUsdAt25}` : "0");
console.log("top 8 in-sample:"); for (const r of ok.slice(0, 8)) console.log(`  ${vid(r.v).padEnd(36)} IS ${f(r.sIs)} | OOS ${f(r.sOos)}`);
console.log(`PICK ${vid(best.v)} wallets ${best.set.length} | IS ${f(best.sIs)} | OOS ${f(sO)} | RND ${f(sR)} | ${verdict}`);
console.log("replay OOS with live limits:", JSON.stringify(rep));
const posOos = results.filter((r) => r.sOos.trades >= 20 && r.sOos.avgNetR > 0).length;
console.log(`variants positive OOS: ${posOos}/${results.length}; opens with a 2nd wallet same side within 60m: ${together}/${allEv.length}`);
// "all 150" with the live bracket, as the plain answer to "does copying first-half winners work"
const plain = results.find((r) => r.v.delaySec === 60 && r.v.exit === "b2" && r.v.minUsd === 0 && r.v.sel === "all" && r.v.k === 1);

const proof = { made: new Date().toISOString(), window: { start: new Date(START * 1000).toISOString(), split: new Date(SPLIT * 1000).toISOString(), end: new Date(END * 1000).toISOString() },
  markets: MARKETS, walletsWithFills: wallets.length, coverage: { truncated: coverage.filter((c) => c.truncated).length, fullHistory: coverage.filter((c) => !c.truncated).length },
  method: "pool = random 900 of leaderboard wallets with >= $100M lifetime volume; ranked by first-half perp PnL (portfolio history cut at the split); fills of the top 150; copy each position open delaySec later at the next 1m open (Binance perp prices), fee 0.04%/side; one variant chosen on the first half (>= 60 trades, best avg net R); second half once; random = same stop %, R, hold, random minute same day, random side, 5 seeds",
  pick: vid(best.v), variant: best.v, verdict, inSample: best.sIs, outOfSample: sO, randomOutOfSample: sR, outOfSampleAccountReplay: rep, perMarketOutOfSample: perMarket, wallets: perWallet,
  plainCopyAll150: plain ? { inSample: plain.sIs, outOfSample: plain.sOos } : null,
  moveTogether: { opens: allEv.length, withSecondWalletWithin60m: together },
  variantsPositiveOutOfSample: `${posOos}/${results.length}`,
  top10InSample: ok.slice(0, 10).map((r) => ({ v: vid(r.v), is: r.sIs, oos: r.sOos })),
  allVariants: results.map((r) => ({ v: vid(r.v), wallets: r.set.length, isN: r.sIs.trades || 0, isR: r.sIs.avgNetR ?? null, oosN: r.sOos.trades || 0, oosR: r.sOos.avgNetR ?? null, oosT: r.sOos.tStat ?? null, oosPerDay: r.sOos.perDay ?? 0 })) };
fs.writeFileSync(path.join(dir, "proof", "smart-wallets-backtest.json"), JSON.stringify(proof, null, 1));
const choiceFile = path.join(dir, "state", "smart-wallets.json");
if (verdict === "SURVIVES") {
  const X = EXITS[best.v.exit];
  fs.writeFileSync(choiceFile, JSON.stringify({ made: proof.made, verdict, variant: { ...best.v, exit: X, dir: best.v.sel === "fadeNeg" ? -1 : 1, windowMin: 60 },
    pooledOutOfSample: sO, randomOutOfSample: sR, wallets: perWallet.map((w) => ({ address: w.address, why: `first-half perp PnL $${w.firstHalfPerpPnlUsd}, first-half copies ${w.copyInSample.trades} at ${w.copyInSample.avgNetR}R`, oos: w.copyOutOfSample })) }, null, 1));
  console.log(`wrote ${choiceFile}`);
} else {
  fs.writeFileSync(choiceFile, JSON.stringify({ made: proof.made, verdict, variant: null, reason: `best first-half wallet-copy variant (${vid(best.v)}) did not survive the second half: ${sO.trades} trades, ${sO.avgNetR}R, t=${sO.tStat}, random ${sR.avgNetR}R`,
    // WATCH ONLY, NOT TRADABLE: the wallets the first half picked, with what they did after. decide() ignores them while variant is null.
    watchOnly: perWallet.map((w) => ({ address: w.address, why: `first-half perp PnL $${w.firstHalfPerpPnlUsd}; first-half copies ${w.copyInSample.trades} at ${w.copyInSample.avgNetR}R`, ownRealizedSecondHalfUsd: w.ownRealizedUsd.oos, copyOutOfSample: w.copyOutOfSample })) }, null, 1));
  console.log(`no survivor; wrote stand-aside ${choiceFile}`);
}
