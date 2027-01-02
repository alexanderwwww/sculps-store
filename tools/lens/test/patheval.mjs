// lens: how often the drawn path's DIRECTION was right on charts it never saw.
// For NQ (Dukascopy NAS100), gold (Dukascopy XAUUSD) and BTC (Binance BTCUSDT) x 5m/15m/1h/4h: query windows of N closed candles taken
// from the NEWEST 20% of that series, spaced N+H apart (no shared outcomes). The search is chartread's own (alignAll, Pearson >= 0.9,
// causal: a match AND the 50 candles after it closed before the query's last candle). The path's call at horizon h = the sign of the
// matches' median move; graded on what the series really did next. Chance = the majority direction of those same test windows (the best
// constant guess, so a market that only went up gives no credit). One-sided binomial p, Holm over every cell x horizon.
//   node test/patheval.mjs EXT_DIR OUT.json [N=60] [maxQueries=150]
import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
const req = createRequire(import.meta.url);
const [, , EXT = "ext", OUT = "patheval.json", N0 = "60", MQ = "150"] = process.argv;
const CR = req(path.resolve(EXT, "core.js")), LP = req(path.resolve(EXT, "path.js"));
const b = fs.readFileSync(path.join(EXT, "memory", "mem.bin")), meta = JSON.parse(fs.readFileSync(path.join(EXT, "memory", "mem.json")));
const ix = CR.memIndex({ bin: b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), meta });
const N = +N0, HS = [10, 20], HMAX = 20, CELLS = { NQ: "duka_NAS100_", GOLD: "duka_XAUUSD_", BTC: "binance_BTCUSDT_" };
const logC = (n, k) => { let s = 0; for (let i = 0; i < k; i++) s += Math.log(n - i) - Math.log(i + 1); return s; };
const pBinom = (n, k, p) => { let s = 0; for (let j = k; j <= n; j++) s += Math.exp(logC(n, j) + j * Math.log(p) + (n - j) * Math.log(1 - p)); return Math.min(1, s); };
const atrAt = (bars, e) => { let tr = 0; for (let j = e - 13; j <= e; j++) tr += Math.max(bars[j].h - bars[j].l, Math.abs(bars[j].h - bars[j - 1].c), Math.abs(bars[j].l - bars[j - 1].c)); return tr / 14; };
const cells = {}; const t0 = Date.now();
for (const [g, pre] of Object.entries(CELLS)) for (const tf of ["5m", "15m", "1h", "4h"]) {
  const si = meta.series.findIndex(s => s.name === pre + tf); if (si < 0) { console.log("no series", pre + tf); continue; }
  // the series' positions (it may sit in several blocks): [start, len] in order
  const parts = meta.blocks.filter(([s]) => s === si).map(([, st, len]) => [st, len]);
  const total = parts.reduce((s, p) => s + p[1], 0), testFrom = Math.floor(total * 0.8);
  const qs = []; let seen = 0;
  for (const [st, len] of parts) { for (let k = 0; k < len; k++) { const pos = seen + k; if (pos >= testFrom && k >= N + 14 && k + N + HMAX <= len) qs.push(st + k); } seen += len; }
  // spaced N+H apart, at most MQ, spread over the whole test stretch
  const spaced = []; for (const s of qs) if (!spaced.length || s - spaced[spaced.length - 1] >= N + HMAX) spaced.push(s);
  const step = Math.max(1, spaced.length / +MQ), pick = []; for (let k = 0; k < spaced.length && pick.length < +MQ; k += step) pick.push(spaced[Math.floor(k)]);
  const rows = [];
  for (const s0 of pick) {
    const s = s0 - N;   // the window ends at s0-1
    const all = CR.memBars(ix, s - 14, N + 14, HMAX), q = all.slice(14, 14 + N), e = 14 + N - 1, A = atrAt(all, e), C = all[e].c;
    const found = CR.alignAll([ix], q, { tq: q[N - 1].t });
    const r = { t: q[N - 1].t, n: found.matches.length };
    for (const h of HS) { const pe = LP.pathEnd(CR.memBars, found.matches, N, h); r["act" + h] = (all[e + h].c - C) / A; if (pe) { r["pred" + h] = pe.med; r["up" + h] = pe.up; } }
    rows.push(r);
  }
  const cell = { series: pre + tf, test_from: rows.length ? rows[0].t : null, to: rows.length ? rows[rows.length - 1].t : null, windows: rows.length, h: {} };
  for (const h of HS) {
    const all = rows.filter(r => r["act" + h] !== 0), withPath = all.filter(r => r["pred" + h] != null && r["pred" + h] !== 0);
    const upAll = all.filter(r => r["act" + h] > 0).length, base = Math.max(upAll, all.length - upAll) / Math.max(1, all.length);
    const hits = withPath.filter(r => Math.sign(r["pred" + h]) === Math.sign(r["act" + h])).length, n = withPath.length;
    // the path's size too: mean |error| of its median move vs a flat "no move" guess, both in ATR
    const mae = n ? withPath.reduce((s, r) => s + Math.abs(r["pred" + h] - r["act" + h]), 0) / n : null, mae0 = n ? withPath.reduce((s, r) => s + Math.abs(r["act" + h]), 0) / n : null;
    cell.h[h] = { n, coverage: all.length ? n / all.length : 0, hit: n ? hits / n : null, base, p: n ? pBinom(n, hits, Math.min(0.999, base)) : 1, mae, mae0 };
  }
  cells[`${g} ${tf}`] = cell;
  console.log(`${g} ${tf}: ${rows.length} windows, ` + HS.map(h => { const c = cell.h[h]; return `h${h}: path on ${c.n} (${(c.coverage * 100).toFixed(0)}%), right ${c.hit == null ? "-" : (c.hit * 100).toFixed(1)}% vs ${(c.base * 100).toFixed(1)}% chance, p ${c.p.toFixed(3)}, |err| ${c.mae == null ? "-" : c.mae.toFixed(2)} vs ${c.mae0 == null ? "-" : c.mae0.toFixed(2)} ATR`; }).join(" | ") + ` (${((Date.now() - t0) / 1000).toFixed(0)} s)`);
}
for (const c of Object.values(cells)) for (const v of Object.values(c.h)) { v.pass = false; v.holm = null; }   // under 20 paths: not tested, never a pass
// Holm over every cell x horizon that had a path at all
const tests = Object.entries(cells).flatMap(([k, c]) => Object.entries(c.h).filter(([, v]) => v.n >= 20).map(([h, v]) => ({ k, h, v }))).sort((a, b) => a.v.p - b.v.p);
tests.forEach((x, i) => { x.v.holm = Math.min(1, x.v.p * (tests.length - i)); x.v.pass = x.v.holm < 0.05 && x.v.hit > x.v.base; });
const out = { built: new Date().toISOString().slice(0, 10), N, horizons: HS, minMatches: 8, method: "chartread alignAll (Pearson>=0.9, causal), median path direction vs the test set's majority direction, newest 20% of each series, Holm", cells, passed: tests.filter(x => x.v.pass).map(x => `${x.k} h${x.h}`) };
fs.writeFileSync(OUT, JSON.stringify(out, null, 1));
console.log("passed after Holm:", out.passed.length ? out.passed.join(", ") : "none");
