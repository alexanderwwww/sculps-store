// Insider-wallet event study: the pure parts (events from fills / daily positions / transfers, outcomes, matched random
// baseline, summaries, verdict). Used by bin/insider-wallets.mjs (the study) and test/insider.test.mjs. Method notes are at
// the top of bin/insider-wallets.mjs and in .claude/skills/trading-lab/insider-wallets-2026-11-22.md.
//   series: bars [[tSec, open, close]] with a fixed step (300 = Binance 5m, 3600 = Hyperliquid 1h).
//   fills: [{coin, px, sz, side:"B"|"A", t(ms), sp (startPosition)}]; funding: [{t(ms), coin, szi, n (hours, null = one hour)}];
//   transfers: [{t(sec), c, sym, dec, v (string, raw units), from, to}].
import { rng } from "./firstCandle.js";
const day = (s) => new Date(s * 1000).toISOString().slice(0, 10);

// ---------- price series ----------
export function series(bars, step) { const t = new Float64Array(bars.length), o = new Float64Array(bars.length), c = new Float64Array(bars.length); bars.forEach((b, i) => { t[i] = b[0]; o[i] = b[1]; c[i] = b[2]; }); return { t, o, c, step }; }
export function idxAtOrAfter(s, x) { let lo = 0, hi = s.t.length; while (lo < hi) { const m = (lo + hi) >> 1; if (s.t[m] < x) lo = m + 1; else hi = m; } return lo; }
export function openAt(s, x) { const i = idxAtOrAfter(s, x); if (i >= s.t.length || s.t[i] - x > 2 * s.step) return null; return { t: s.t[i], px: s.o[i] }; }
export function closeBefore(s, x) { const i = idxAtOrAfter(s, x) - 1; if (i < 0 || x - s.t[i] > 2 * s.step + s.step) return null; return s.c[i]; }
export const H = [3600, 4 * 3600, 86400];
export function outcome(s, tSec, dir) {
  const e = openAt(s, tSec); if (!e) return null; const r = [];
  for (const h of H) { const x = openAt(s, e.t + h); r.push(x ? dir * (x.px / e.px - 1) : null); }
  const p = closeBefore(s, tSec - 4 * 3600 + 1), pre = p ? dir * (e.px / p - 1) : null;
  return { entryT: e.t, entry: e.px, r, pre };
}

// ---------- events ----------
export const THRESH = [1e6, 5e6, 25e6];
export function fillEvents(w, fills, coinOk, min) {
  const by = new Map(); for (const f of fills) { if (!coinOk(f.coin)) continue; if (!by.has(f.coin)) by.set(f.coin, []); by.get(f.coin).push(f); }
  const ev = [];
  for (const [coin, fs_] of by) {
    let lastT = -Infinity, base = 0, pos = 0, peak = 0;
    for (const f of fs_) {
      if (f.t - lastT > 30 * 60000) { base = f.sp; peak = 0; }
      pos = f.sp + (f.side === "B" ? f.sz : -f.sz); lastT = f.t;
      const d = pos - base, usd = Math.abs(d) * f.px;
      if (usd >= min) { ev.push({ w: w.id, coin, src: "fills", t: Math.round(f.t / 1000) + 60, dir: Math.sign(d), usd, kind: Math.abs(pos) > Math.abs(base) && Math.sign(pos) === Math.sign(d) ? "add" : "cut" }); base = pos; }
    }
  }
  return ev;
}
export function dailyEvents(w, funding, coinOk, closeOf, min) {
  const by = new Map(); // coin -> Map(daySec -> time-weighted average position)
  for (const r of funding) { if (!coinOk(r.coin)) continue; const d = Math.floor(r.t / 86400000) * 86400; if (!by.has(r.coin)) by.set(r.coin, new Map()); const m = by.get(r.coin); m.set(d, (m.get(d) || 0) + r.szi * (r.n ?? 1) / 24); }
  const ev = [];
  for (const [coin, m] of by) {
    const days = [...m.keys()].sort((a, b) => a - b); if (!days.length) continue;
    for (let d = days[0]; d <= days[days.length - 1] + 86400; d += 86400) {
      const p0 = m.get(d - 86400) || 0, p1 = m.get(d) || 0, dlt = p1 - p0; if (!dlt) continue;
      const px = closeOf(coin, d + 86400); if (!px) continue;
      const usd = Math.abs(dlt) * px; if (usd < min) continue;
      ev.push({ w: w.id, coin, src: "daily", t: d + 86400, dir: Math.sign(dlt), usd, kind: Math.abs(p1) > Math.abs(p0) && Math.sign(p1) === Math.sign(dlt) ? "add" : "cut" });
    }
  }
  return ev;
}
export function transferEvents(w, transfers, tokOk, pxOf, min) {
  const by = new Map(); for (const x of transfers) { const k = tokOk(x); if (!k) continue; if (!by.has(k)) by.set(k, []); by.get(k).push(x); }
  const a = w.address.toLowerCase(), ev = [];
  for (const [coin, xs] of by) {
    let lastT = -Infinity, lastDir = 0, cum = 0;
    for (const x of xs) {
      const dir = x.to === a ? 1 : -1, amt = Number(BigInt(x.v)) / 10 ** x.dec, px = pxOf(coin, x.t); if (!px) continue;
      if (x.t - lastT > 3600 || dir !== lastDir) cum = 0;
      cum += amt * px; lastT = x.t; lastDir = dir;
      if (cum >= min) { ev.push({ w: w.id, coin, src: "transfers", t: x.t + 60, dir, usd: cum, kind: dir > 0 ? "in" : "out" }); cum = 0; }
    }
  }
  return ev;
}

// ---------- the study ----------
export function mean(a) { return a.length ? a.reduce((s, x) => s + x, 0) / a.length : null; }
export function tstat(a) { const n = a.length; if (n < 3) return null; const m = mean(a), sd = Math.sqrt(a.reduce((s, x) => s + (x - m) ** 2, 0) / (n - 1)); return sd ? m / (sd / Math.sqrt(n)) : null; }
export function independent(ev) { const last = new Map(), out = []; for (const e of [...ev].sort((x, y) => x.t - y.t)) { const l = last.get(e.coin); if (l != null && e.t - l < 86400) continue; last.set(e.coin, e.t); out.push(e); } return out; }
export function score(ev, seriesOf) {
  const R = rng(20261122), done = [];
  for (const e of ev) {
    const s = seriesOf(e.coin); if (!s) continue; const o = outcome(s, e.t, e.dir); if (!o || o.r.every((x) => x == null)) continue;
    const base = H.map(() => []);
    for (let k = 0; k < 100; k++) { const u = e.t + Math.round((R() * 2 - 1) * 15 * 86400); const b = outcome(s, u, e.dir); if (b) b.r.forEach((x, i) => x != null && base[i].push(x)); }
    done.push({ ...e, entry: o.entry, r: o.r, pre: o.pre, base: base.map((b) => (b.length >= 20 ? mean(b) : null)), baseHit: base.map((b) => (b.length >= 20 ? b.filter((x) => x > 0).length / b.length : null)) });
  }
  return done;
}
export const bp = (x) => (x == null ? null : Math.round(x * 1e5) / 10); // fraction -> basis points, 0.1 bp
export function summarize(sc) {
  const ind = independent(sc), out = { events: sc.length, independent: ind.length, from: sc.length ? day(Math.min(...sc.map((e) => e.t))) : null, to: sc.length ? day(Math.max(...sc.map((e) => e.t))) : null, h: {} };
  H.forEach((h, i) => {
    const ok = (e) => e.r[i] != null && e.base[i] != null, all = sc.filter(ok), ii = ind.filter(ok), x = ii.map((e) => e.r[i] - e.base[i]);
    const half = Math.floor(ii.length / 2), x1 = x.slice(0, half), x2 = x.slice(half);
    out.h[`${h / 3600}h`] = { n: all.length, nInd: ii.length, hit: all.length ? +(all.filter((e) => e.r[i] > 0).length / all.length).toFixed(3) : null, baseHit: all.length ? +mean(all.map((e) => e.baseHit[i])).toFixed(3) : null,
      avgBp: bp(mean(all.map((e) => e.r[i]))), baseBp: bp(mean(all.map((e) => e.base[i]))), excessBp: bp(mean(all.map((e) => e.r[i] - e.base[i]))), excessIndBp: bp(mean(x)), tInd: tstat(x) == null ? null : +tstat(x).toFixed(2),
      half1Bp: bp(mean(x1)), half2Bp: bp(mean(x2)) };
  });
  out.preMove4hBp = bp(mean(sc.filter((e) => e.pre != null).map((e) => e.pre)));
  return out;
}
export function verdict(s) {
  if (!s || s.independent < 20) return "TOO FEW";
  const cells = Object.values(s.h).filter((c) => c.nInd >= 20 && c.tInd != null);
  if (cells.some((c) => c.nInd >= 30 && c.tInd >= 3 && c.half1Bp > 0 && c.half2Bp > 0)) return "EDGE";
  if (cells.some((c) => c.tInd >= 2)) return "WEAK";
  return "NONE";
}
