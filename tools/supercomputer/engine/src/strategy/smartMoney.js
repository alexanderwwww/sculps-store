// Smart-money signal generators tested on 2026-11-22 (bin/backtest-smart-money.mjs). Every generator is causal: a signal
// at fill time T only uses 1m bars that closed by T and data rows that were published by T. Output: [{t: fill time
// (start of a 1m bar), dir: +1 long / -1 short, stopPrice?, why}]. The bracket (stop, R, max hold) comes from lab.js.
// Rules fixed BEFORE any test (rule 36: settings, never tuned on results):
//   stop buffer 0.1 x ATR beyond a structure level; a structure stop closer than 0.5 x ATR(5m) is widened to 0.5 x ATR;
//   a structure stop wider than 4 x ATR(5m) is no trade; z-scores use the trailing 7 days, never the current row;
//   Binance metrics rows stamped T cover [T, T+5m) (checked: taker ratio matched kline taker volume on 1880 of 2000 rows
//   for that window, 24 of 2000 for the window before), so a row is used from T+5m+1m; Kraken funding stamped T is used
//   from T+1m; cooldown: one signal per market per rule per hour (flow rules) / per day (funding).
import { aggregate, index, zoneToUtc } from "./firstCandle.js";
import { atrAt, market as labMarket } from "./lab.js";

const DAY = 86400;
const ymd = (t) => new Date(t * 1000).toISOString().slice(0, 10);
function atrSeries(bars, n = 14) {
  const out = new Array(bars.length).fill(0); let s = 0;
  const tr = bars.map((b, i) => (i ? Math.max(b.h - b.l, Math.abs(b.h - bars[i - 1].c), Math.abs(b.l - bars[i - 1].c)) : b.h - b.l));
  for (let i = 0; i < bars.length; i++) { s += tr[i]; if (i >= n) s -= tr[i - n]; out[i] = i >= n ? s / n : 0; }
  return out;
}
export function emaSeries(x, n) { const k = 2 / (n + 1), o = []; let e = null; for (const v of x) { e = e == null ? v : e + k * (v - e); o.push(e); } return o; }
// structure stop with the fixed floor / cap; null = no trade
function structStop(ctx, t, dir, level) {
  const a = atrAt(ctx, t); if (!(a > 0)) return null;
  let stop = level - dir * 0.1 * a;
  const px = ctx.b1[ctx.ix1.get(t)]?.o; if (px == null) return null;
  const risk = dir * (px - stop);
  if (risk > 4 * a) return null;
  if (risk < 0.5 * a) stop = px - dir * 0.5 * a;
  return stop;
}
// trailing z-score of x[i] against x[i-n..i-1] (exclusive); null until n samples
function rollingZ(x, n) {
  const z = new Array(x.length).fill(null); let s = 0, q = 0, k = 0;
  for (let i = 0; i < x.length; i++) {
    const v = x[i];
    if (k >= n && v != null) { const m = s / k, sd = Math.sqrt(Math.max(0, q / k - m * m)); z[i] = sd > 0 ? (v - m) / sd : null; }
    if (v != null) { s += v; q += v * v; k++; }
    const old = i - n; if (k > n && old >= 0 && x[old] != null) { s -= x[old]; q -= x[old] * x[old]; k--; }
  }
  return z;
}

// ---------- A. liquidity sweep of a session level, then reclaim ----------
// Levels: prior UTC day high/low ("pd", tradable 00:00-24:00 UTC), Asia 00:00-07:00 UTC ("asia", tradable 07:00-21:00 UTC),
// London 08:00-13:00 London time ("london", tradable from its close to 21:00 UTC). A 5m bar trades beyond the level and a
// 5m bar closes back inside within `reclaim` bars (1 = the same bar): fade it, stop beyond the sweep extreme.
// A level that is not reclaimed in time is broken for the day. First sweep of each level per day only.
export function sweepSignals(ctx, p) {
  const { b1, ix1, b5, ix5 } = ctx, out = [];
  const hl = (from, to) => { let h = -Infinity, l = Infinity; for (let t = from; t < to; t += 60) { const b = b1[ix1.get(t)]; if (b && b.v > 0) { h = Math.max(h, b.h); l = Math.min(l, b.l); } } return h > l ? { h, l } : null; };
  for (let d0 = Math.ceil(b1[0].t / DAY) * DAY + DAY; d0 <= b1[b1.length - 1].t; d0 += DAY) { // today included (live)
    const lv = [];
    if (p.level === "pd" || p.level === "all") { const r = hl(d0 - DAY, d0); if (r) lv.push({ ...r, from: d0, to: d0 + DAY, name: "prior day" }); }
    if (p.level === "asia" || p.level === "all") { const r = hl(d0, d0 + 7 * 3600); if (r) lv.push({ ...r, from: d0 + 7 * 3600, to: d0 + 21 * 3600, name: "Asia" }); }
    if (p.level === "london" || p.level === "all") { const s = zoneToUtc(ymd(d0), "08:00", "Europe/London"), r = hl(s, s + 5 * 3600); if (r) lv.push({ ...r, from: s + 5 * 3600, to: d0 + 21 * 3600, name: "London" }); }
    for (const L of lv) for (const side of [1, -1]) {           // side +1 = the high, -1 = the low
      const level = side > 0 ? L.h : L.l;
      for (let t = L.from; t < L.to; t += 300) {
        const i = ix5.get(t); if (i == null) continue; const b = b5[i];
        if (!(side > 0 ? b.h > level : b.l < level)) continue;
        let ext = side > 0 ? b.h : b.l, sig = null;
        for (let k = 0; k < p.reclaim && i + k < b5.length; k++) {
          const c = b5[i + k]; ext = side > 0 ? Math.max(ext, c.h) : Math.min(ext, c.l);
          if (side > 0 ? c.c < level : c.c > level) { sig = c.t + 300; break; }
        }
        if (sig && sig < L.to) { const dir = -side, stop = structStop(ctx, sig, dir, ext); if (stop != null) out.push({ t: sig, dir, stopPrice: stop, why: `swept the ${L.name} ${side > 0 ? "high" : "low"} and closed back inside` }); }
        break; // first touch decides the level for the day
      }
    }
  }
  return out.sort((a, b) => a.t - b.t);
}

// ---------- B. fair value gap retest ----------
// 3-bar gap on tf-minute bars with a displacement middle candle (body >= disp x ATR14 of that tf). Within 12 bars price
// trades back into the gap and that bar closes on the gap's far side or better: enter with the gap, stop beyond the gap.
// A close through the gap kills it. trend "ema": only in the direction of the last closed 1h bar vs its EMA20.
export function fvgSignals(ctx, p) {
  const bars = p.tf === 5 ? ctx.b5 : aggregate(ctx.b1, p.tf), A = atrSeries(bars), s = p.tf * 60, out = [];
  const b60 = aggregate(ctx.b1, 60), ix60 = index(b60), e60 = emaSeries(b60.map((b) => b.c), 20);
  const trend = (t) => { const j = ix60.get(Math.floor(t / 3600) * 3600 - 3600); return j == null || j < 20 ? 0 : Math.sign(b60[j].c - e60[j]); };
  let busy = -1;
  for (let i = 16; i < bars.length - 1; i++) {
    if (i <= busy) continue;
    const c1 = bars[i - 2], c2 = bars[i - 1], c3 = bars[i], a = A[i - 2]; if (!(a > 0)) continue;
    let dir = 0, lo, hi;
    if (c1.h < c3.l && c2.c - c2.o >= p.disp * a) { dir = 1; lo = c1.h; hi = c3.l; }
    else if (c1.l > c3.h && c2.o - c2.c >= p.disp * a) { dir = -1; lo = c3.h; hi = c1.l; }
    if (!dir) continue;
    if (p.trend === "ema" && trend(c3.t + s) !== dir) continue;
    for (let j = i + 1; j <= i + 12 && j < bars.length; j++) {
      const b = bars[j];
      if (dir > 0 ? b.c < lo : b.c > hi) { busy = j; break; }
      if (dir > 0 ? b.l <= hi : b.h >= lo) {
        const t = b.t + s, stop = structStop(ctx, t, dir, dir > 0 ? Math.min(lo, b.l) : Math.max(hi, b.h));
        if (stop != null) out.push({ t, dir, stopPrice: stop, why: `${dir > 0 ? "bullish" : "bearish"} fair value gap on ${p.tf}m retested and held` });
        busy = j; break;
      }
    }
  }
  return out;
}

// ---------- C. break of structure ----------
// Swing high/low on tf bars = higher/lower than k bars on each side (known k bars after it). A tf close beyond the last
// unbroken swing: enter with the break. Stop: the opposite swing ("swing") or 1.5 x ATR(5m) ("atr").
export function bosSignals(ctx, p) {
  const bars = aggregate(ctx.b1, p.tf), s = p.tf * 60, k = p.k, out = [];
  let sh = null, sl = null;
  for (let j = 2 * k; j < bars.length; j++) {
    const c = j - k, b = bars[c]; let isH = true, isL = true;
    for (let m = c - k; m <= c + k; m++) { if (m === c) continue; if (bars[m].h >= b.h) isH = false; if (bars[m].l <= b.l) isL = false; }
    if (isH) sh = { px: b.h, broken: false }; if (isL) sl = { px: b.l, broken: false };
    const x = bars[j], t = x.t + s;
    for (const [sw, dir] of [[sh, 1], [sl, -1]]) {
      if (!sw || sw.broken || !(dir > 0 ? x.c > sw.px : x.c < sw.px)) continue;
      sw.broken = true;
      const opp = dir > 0 ? sl : sh;
      const stop = p.stop === "swing" ? (opp ? structStop(ctx, t, dir, opp.px) : null) : undefined;
      if (p.stop === "swing" && stop == null) continue;
      out.push({ t, dir, ...(stop != null ? { stopPrice: stop } : {}), why: `${p.tf}m close ${dir > 0 ? "above the last swing high" : "below the last swing low"}` });
    }
  }
  return out;
}

// ---------- D. funding extreme (Kraken hourly relativeFundingRate) ----------
// z of the rate vs the trailing 7 days of hourly rates (168). |z| >= th: "contra" trades against the crowded side
// (high funding = longs pay = short), "with" trades with it. One signal per market per 24 h.
export function fundingSignals(ctx, funding, p) {
  const f = funding.filter((r) => r.t >= ctx.b1[0].t - 30 * DAY), z = rollingZ(f.map((r) => r.rate), 168), out = []; let last = -Infinity;
  for (let i = 0; i < f.length; i++) {
    if (z[i] == null || Math.abs(z[i]) < p.th) continue;
    const t = Math.ceil((f[i].t + 60) / 60) * 60; if (t - last < DAY) continue;
    const crowd = Math.sign(f[i].rate - 0) || Math.sign(z[i]);
    const dir = p.mode === "contra" ? -Math.sign(z[i]) : Math.sign(z[i]);
    if (!dir || !crowd) continue; last = t;
    out.push({ t, dir, why: `funding z ${z[i].toFixed(1)} (${(f[i].rate * 100).toFixed(4)}%/h)` });
  }
  return out;
}

// ---------- E. open interest change vs price (Binance 5m metrics) ----------
// Over w rows: dOI = OI change %, dP = price change % (1m closes at the same publish times). Trigger when |z(dOI)| >= th
// and |z(dP)| >= 1 (7-day trailing). Modes: build-follow (OI up: follow the price move), build-fade (OI up: fade it),
// unwind-fade (OI down: fade the move = liquidation/short-cover exhaustion), unwind-follow (OI down: follow it).
export function oiSignals(ctx, metrics, p) {
  const known = metrics.map((r) => ({ ...r, at: r.t + 360 })).filter((r) => ctx.ix1.has(r.at));
  const px = known.map((r) => ctx.b1[ctx.ix1.get(r.at) - 1].c);
  const dOI = known.map((r, i) => (i >= p.w ? Math.log(r.oi / known[i - p.w].oi) : null)), dP = px.map((v, i) => (i >= p.w ? Math.log(v / px[i - p.w]) : null));
  const zO = rollingZ(dOI, 2016), zP = rollingZ(dP, 2016), out = []; let last = -Infinity;
  for (let i = 0; i < known.length; i++) {
    if (zO[i] == null || zP[i] == null || Math.abs(zO[i]) < p.th || Math.abs(zP[i]) < 1) continue;
    const build = zO[i] > 0, move = Math.sign(dP[i]);
    if ((p.mode.startsWith("build") && !build) || (p.mode.startsWith("unwind") && build)) continue;
    const t = known[i].at; if (t - last < p.w * 300) continue; last = t;
    const dir = p.mode.endsWith("follow") ? move : -move;
    out.push({ t, dir, why: `OI ${build ? "up" : "down"} ${(dOI[i] * 100).toFixed(2)}% with price ${move > 0 ? "up" : "down"} over ${p.w * 5}m` });
  }
  return out;
}

// ---------- F. top-trader positioning (Binance sum_toptrader_long_short_ratio, top 20% accounts by margin per Binance) ----------
// Change of the top traders' long/short position ratio over w rows, z vs trailing 7 days. div: also require the crowd's
// account ratio (count_long_short_ratio) to move the other way. follow = trade the top traders' side.
export function topTraderSignals(ctx, metrics, p) {
  const known = metrics.map((r) => ({ ...r, at: r.t + 360 })).filter((r) => ctx.ix1.has(r.at) && r.topPos > 0 && r.glAcc > 0);
  const dT = known.map((r, i) => (i >= p.w ? Math.log(r.topPos / known[i - p.w].topPos) : null)), dG = known.map((r, i) => (i >= p.w ? Math.log(r.glAcc / known[i - p.w].glAcc) : null));
  const z = rollingZ(dT, 2016), out = []; let last = -Infinity;
  for (let i = 0; i < known.length; i++) {
    if (z[i] == null || Math.abs(z[i]) < p.th) continue;
    if (p.div && !(Math.sign(dG[i]) === -Math.sign(dT[i]))) continue;
    const t = known[i].at; if (t - last < p.w * 300) continue; last = t;
    const dir = (p.mode === "follow" ? 1 : -1) * Math.sign(dT[i]);
    out.push({ t, dir, why: `top traders ${dT[i] > 0 ? "added longs" : "added shorts"} (z ${z[i].toFixed(1)})${p.div ? ", crowd the other way" : ""}` });
  }
  return out;
}

// ---------- G. large taker prints (Binance aggTrades summed per taker order) / H. taker imbalance (all trades) ----------
// big = {cuts, m:{minute:[buy>=cut0, sell>=cut0, ...]}}; net big USD over the last w minutes, z vs the trailing 7 days of
// the same w-minute sums (sampled every minute). follow = trade with the big takers. Known at the minute's end.
export function flowSignals(ctx, big, p) {
  const k = big ? big.cuts.indexOf(p.cut) : -1, n = ctx.b1.length, net = new Array(n).fill(0);
  for (let i = 0; i < n; i++) {
    const b = ctx.b1[i];
    if (p.src === "big") { const a = big.m[b.t]; net[i] = a ? a[2 * k] - a[2 * k + 1] : 0; }
    else net[i] = b.v > 0 ? (2 * b.tb - b.v) * b.c : 0; // taker buy minus taker sell, USD
  }
  const sum = new Array(n).fill(null); let s = 0;
  for (let i = 0; i < n; i++) { s += net[i]; if (i >= p.w) s -= net[i - p.w]; if (i >= p.w - 1) sum[i] = s; }
  const z = rollingZ(sum, 10080), out = []; let last = -Infinity;
  for (let i = 0; i < n - 1; i++) {
    if (z[i] == null || Math.abs(z[i]) < p.th || ctx.b1[i].v <= 0) continue;
    const t = ctx.b1[i].t + 60; if (t - last < 3600) continue; last = t;
    const dir = (p.mode === "follow" ? 1 : -1) * Math.sign(sum[i]);
    out.push({ t, dir, why: `${p.src === "big" ? `takers >= $${p.cut / 1e3}K` : "all takers"} net ${sum[i] > 0 ? "bought" : "sold"} $${Math.round(Math.abs(sum[i]) / 1e3)}K in ${p.w}m (z ${z[i].toFixed(1)})` });
  }
  return out;
}

// ---------- the CHIEF's call ----------
// choice = proof/smart-money-choice.json {rules:[{family, params, markets, outOfSample}]} (only rules that survived out of
// sample are listed; empty = stand aside). state = {market, bars: 1m closed bars oldest first (>= 8 days for the z-scores),
// nowSec, metrics?: Binance 5m metrics rows, funding?: Kraken hourly [{t, rate}], big?: {cuts, m}}.
// Fires only when a signal's fill time is the current minute, exactly as in the backtest.
const GEN = { sweep: (c, s, p) => sweepSignals(c, p), fvg: (c, s, p) => fvgSignals(c, p), bos: (c, s, p) => bosSignals(c, p),
  funding: (c, s, p) => (s.funding ? fundingSignals(c, s.funding, p) : []), oi: (c, s, p) => (s.metrics ? oiSignals(c, s.metrics, p) : []),
  top: (c, s, p) => (s.metrics ? topTraderSignals(c, s.metrics, p) : []), big: (c, s, p) => (s.big ? flowSignals(c, s.big, p) : []), taker: (c, s, p) => flowSignals(c, null, p) };
export function decide(state, choice) {
  const rules = (choice && choice.rules) || [];
  if (!rules.length) return { action: "stand-aside", reason: choice?.reason || "no smart-money rule survived out of sample after fees" };
  const now = state.nowSec ?? state.bars[state.bars.length - 1].t + 60, minute = Math.floor(now / 60) * 60;
  const bars = state.bars.filter((b) => b.t < minute); if (bars.length < 3000) return { action: "wait", reason: "need about 2 days of 1m bars" };
  const ctx = labMarket([...bars, { ...bars[bars.length - 1], t: minute, o: bars[bars.length - 1].c, v: 1 }]);
  for (const r of rules) {
    if (r.markets && !r.markets.includes(state.market)) continue;
    const s = GEN[r.family](ctx, { ...state, metrics: state.metrics?.filter((x) => x.t + 360 <= minute), funding: state.funding?.filter((x) => x.t + 60 <= minute) }, r.params).find((x) => x.t === minute);
    if (s) return { action: "enter", family: r.family, side: s.dir > 0 ? "buy" : "sell", market: state.market, stopPrice: r.params.br === "wide" ? null : s.stopPrice ?? null, stopAtr: r.params.br === "wide" ? 6 : s.stopPrice == null ? 1.5 : null, rr: r.params.rr, maxHoldMin: r.params.hold, reason: s.why };
  }
  return { action: "wait", reason: "no smart-money signal this minute" };
}
