// Shared test bench for the smart-money rules (2026-11-22). Same fills, bracket simulator, fees and stats as
// firstCandle.js / orb.js, so every result in proof/ reads on one scale.
//   - Entry fills at the OPEN of a 1m bar (the bar after the signal is known). Fee 0.04% per side.
//   - Default bracket = the live CHIEF's (amethystus brain.js DEFAULT_LIMITS): stop 1.5 x ATR14 of 5m bars (simple mean of
//     the last 14 true ranges, supercomputer/src/lib/indicators.js atr), target 2R, plus a max hold.
//   - A 1m bar that touches both stop and target is a stop; a stop gapped through fills at that bar's open.
//   - Random baseline: for every real trade, a random minute of the same UTC day, a random side, the SAME stop distance in %,
//     the same R target and the same max hold. So the only thing that differs is the entry.
//   - Account replay: Alex's live limits (risk $25 fees in, one position at a time, max 3 entries per Athens day, day stop
//     -$75, leverage cap per market, start $4,951, floor $4,880).
import { index, aggregate, simulate, stats, rng, dateIn } from "./firstCandle.js";

export const LAB = { feePerSide: 0.0004, stopAtr: 1.5, rr: 2, maxHoldMin: 240 };
export const ACCOUNT = { riskUsd: 25, start: 4951, floor: 4880, dayStopUsd: 75, maxTradesDay: 3, lev: { BTC: 10, ETH: 5, GOLD: 5, other: 2 }, tz: "Europe/Athens" };

// ---------- market context ----------
export function market(b1, name = null) {
  const ix1 = index(b1), b5 = aggregate(b1, 5), ix5 = index(b5), atr5 = new Array(b5.length).fill(0);
  let s = 0; const tr = b5.map((b, i) => (i ? Math.max(b.h - b.l, Math.abs(b.h - b5[i - 1].c), Math.abs(b.l - b5[i - 1].c)) : b.h - b.l));
  for (let i = 0; i < b5.length; i++) { s += tr[i]; if (i >= 14) s -= tr[i - 14]; atr5[i] = i >= 14 ? s / 14 : 0; }
  return { name, b1, ix1, b5, ix5, atr5 };
}
// ATR14 of the 5m bars that CLOSED at or before tSec (causal).
export function atrAt(ctx, tSec) { const j = ctx.ix5.get(Math.floor(tSec / 300) * 300 - 300); return j == null ? 0 : ctx.atr5[j]; }
// GOLD follows the CME gold session (the underlying): closed Friday 17:00 to Sunday 18:00 New York and 17:00-18:00 New York
// each day. Checked 2026-11-22: Kraken PF_XAUUSD still prints on Saturday but at ~1 contract an hour against ~177 on a
// Friday afternoon (charts API), and Binance XAUUSDT's 5m ATR falls from ~0.09% on weekdays to ~0.012% on weekends, so a
// weekend entry has a stop smaller than the fees. No entries in those hours.
const NYF = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hourCycle: "h23", weekday: "short", hour: "2-digit" });
export function goldSession(tSec) {
  const p = Object.fromEntries(NYF.formatToParts(new Date(tSec * 1000)).map((x) => [x.type, x.value])), h = +p.hour, d = p.weekday;
  if (d === "Sat" || (d === "Fri" && h >= 17) || (d === "Sun" && h < 18)) return false;
  return h !== 17;
}
// Market open at tSec: the bar and the 5 before it are not all flat gap-fill, and GOLD is inside its session.
export function isOpen(ctx, tSec) { const i = ctx.ix1.get(tSec); if (i == null || i < 5) return false; if (ctx.name === "GOLD" && !goldSession(tSec)) return false;
  if (ctx.name === "US100") { for (let k = i - 5; k <= i; k++) if (ctx.b1[k].h > ctx.b1[k].l || ctx.b1[k].c !== ctx.b1[k - 1].c) return true; return false; } // Kraken index candles carry no volume: open = the price moves
  for (let k = i - 5; k <= i; k++) if (ctx.b1[k].v > 0) return true; return false; }
// First 1m bar start at or after tSec.
export const nextBar = (tSec) => Math.ceil(tSec / 60) * 60;

// Structure stop used by every rule that has one: 0.1 x ATR(5m) beyond the level; closer than 0.5 x ATR is widened to
// 0.5 x ATR; wider than 4 x ATR = no trade (null). Fixed before any test.
export function structStop(ctx, t, dir, level) {
  const a = atrAt(ctx, t); if (!(a > 0)) return null;
  const px = ctx.b1[ctx.ix1.get(t)]?.o; if (px == null) return null;
  let stop = level - dir * 0.1 * a; const risk = dir * (px - stop);
  if (risk > 4 * a) return null;
  if (risk < 0.5 * a) stop = px - dir * 0.5 * a;
  return stop;
}
// One bracket trade. o: {stopAtr, rr, maxHoldMin} or an explicit {stopPrice} / {riskPct}; extra exit: {exitAt} (sec) closes
// at the last 1m close before it (used for "exit when the wallet exits").
export function trade(ctx, fillT, dir, o = {}) {
  const q = { ...LAB, ...o }, i = ctx.ix1.get(fillT);
  if (i == null || !isOpen(ctx, fillT)) return null;
  const entry = ctx.b1[i].o;
  let stop;
  if (q.stopPrice != null) stop = q.stopPrice;
  else if (q.riskPct != null) stop = entry * (1 - dir * q.riskPct);
  else { const a = atrAt(ctx, fillT); if (!(a > 0)) return null; stop = entry - dir * q.stopAtr * a; }
  const exitBy = Math.min(fillT + q.maxHoldMin * 60, q.exitAt ?? Infinity);
  const tr = simulate(ctx.b1, ctx.ix1, fillT, dir, stop, Math.max(exitBy, fillT + 60), { rr: q.rr, feePerSide: q.feePerSide });
  return tr ? { ...tr, rr: q.rr, holdMin: q.maxHoldMin } : null;
}

// Matched random baseline (see top). trades need {entryT, riskPct, rr, holdMin, market}.
export function randomLike(ctxs, trades, seed = 1, o = {}) {
  const rand = rng(seed), out = [];
  for (const t of trades) {
    const ctx = ctxs[t.market], d0 = Math.floor(t.entryT / 86400) * 86400;
    for (let k = 0; k < 20; k++) {
      const fillT = d0 + 60 * Math.floor(rand() * 1440), dir = rand() < 0.5 ? 1 : -1;
      if (!isOpen(ctx, fillT)) continue;
      const r = trade(ctx, fillT, dir, { ...o, riskPct: t.riskPct, rr: t.rr, maxHoldMin: t.holdMin ?? LAB.maxHoldMin });
      if (r) { out.push({ ...r, market: t.market }); break; }
    }
  }
  return out;
}

// ---------- dollars at Alex's size ----------
// notional = risk$ / (stop % + both fees), capped by equity x leverage; $ result = notional x (move % - fees %).
export function usd(t, a = ACCOUNT, equity = a.start) {
  const lev = a.lev[t.market] ?? a.lev.other, n = Math.min(a.riskUsd / (t.riskPct + 2 * LAB.feePerSide), equity * lev);
  return n * (t.netR * t.riskPct);
}
// Replays trades (any markets) through the live limits. Returns the taken trades and the account path.
export function replay(trades, a = ACCOUNT) {
  const s = [...trades].sort((x, y) => x.entryT - y.entryT), taken = [], days = new Map();
  let busyUntil = -Infinity, eq = a.start, peak = a.start, maxDD = 0, minEq = a.start, breach = null;
  for (const t of s) {
    if (t.entryT < busyUntil) continue;                                   // one position at a time
    const day = dateIn(t.entryT, a.tz), d = days.get(day) || { n: 0, pnl: 0 };
    if (d.n >= a.maxTradesDay || d.pnl <= -a.dayStopUsd) continue;       // 3 a day, day stop
    const p = usd(t, a, eq);
    d.n++; d.pnl += p; days.set(day, d); eq += p; busyUntil = t.exitT + 60; taken.push({ ...t, usd: p, day });
    peak = Math.max(peak, eq); maxDD = Math.max(maxDD, peak - eq); minEq = Math.min(minEq, eq);
    if (breach == null && eq <= a.floor) breach = { day, eq: +eq.toFixed(2) };
  }
  const dl = [...days.values()].map((d) => d.pnl);
  return { taken: taken.length, pnlUsd: +(eq - a.start).toFixed(2), maxDrawdownUsd: +maxDD.toFixed(2), minEquity: +minEq.toFixed(2), floorBreach: breach,
    tradingDays: dl.length, greenDays: dl.filter((x) => x > 0).length, worstDayUsd: dl.length ? +Math.min(...dl).toFixed(2) : 0, bestDayUsd: dl.length ? +Math.max(...dl).toFixed(2) : 0, trades: taken };
}

// Short stats for the proof files. days = calendar days covered (for trades/day).
export function summary(tr, days) {
  const s = stats(tr, days);
  if (!s.trades) return { trades: 0 };
  const u = tr.map((t) => usd(t)), sd = Math.sqrt(u.reduce((a, x) => a + (x - u.reduce((p, q) => p + q, 0) / u.length) ** 2, 0) / Math.max(1, u.length - 1));
  let eq = 0, pk = 0, dd = 0; for (const t of [...tr].sort((a, b) => a.exitT - b.exitT)) { eq += usd(t); pk = Math.max(pk, eq); dd = Math.max(dd, pk - eq); }
  return { trades: s.trades, perDay: +(s.perDay ?? 0).toFixed(2), winRate: +s.winRate.toFixed(3), avgNetR: +s.avgNetR.toFixed(3), avgGrossR: +s.avgGrossR.toFixed(3), avgFeeR: +s.avgFeeR.toFixed(3),
    tStat: s.tStat == null ? null : +s.tStat.toFixed(2), netR: +s.netR.toFixed(2), maxDrawdownR: +s.maxDrawdownR.toFixed(2), avgRiskPct: +(s.avgRiskPct * 100).toFixed(3),
    usdAt25: +u.reduce((a, x) => a + x, 0).toFixed(0), maxDrawdownUsdAt25: +dd.toFixed(0), usdPerTradeSd: +sd.toFixed(1) };
}
export { index, aggregate, simulate, stats, rng, dateIn };
