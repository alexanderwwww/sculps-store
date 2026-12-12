// NEW YORK OPENING RANGE, BREAK, RETEST, 1:2 / 1:3 (Alex's reel 2026-11-22, .claude/skills/trading-lab/reels/orb-retest-1to3.md).
// Same bench as lab.js (fills at the next 1m open, both-touched = stop, gapped stop fills at the open, fee 0.04%/side).
//   1. Range = high H and low L of the 09:30-09:45 New York 15-minute candle (DST from the Intl database).
//   2. Break of structure: the first 1m (brk "1m") or 5m (brk "5m", UTC-aligned) close beyond H or L after 09:45.
//      The first break sets the day's side.
//   3. Retest + rejection on 1m: a 1m candle that trades back INTO the range (low <= H for a long / high >= L for a short)
//      and closes back beyond the level in the break direction, with a body in that direction. Enter at the next 1m open.
//      A 1m close through the far side of the range kills the setup.
//   4. Stop: "wick" = beyond the rejection candle's low/high (lab.structStop: 0.1 x ATR buffer, floor 0.5 x ATR, cap 4 x ATR)
//      or "atr" = 1.5 x ATR14(5m) (the reel's fixed 20-25 Nasdaq points, scaled to each market). Target 2R or 3R.
//   5. One trade per day per market; entries until 12:00 New York; flat by 16:00 New York; weekdays only.
// Choices the reel does not make, fixed BEFORE any test: the entry window, the flat time, the rejection definition above.
import { zoneToUtc, dateIn } from "./firstCandle.js";
import { market, structStop, trade, isOpen, rng, summary, aggregate, index } from "./lab.js";

export const NY = "America/New_York";
export const BRK = ["1m", "5m"], STOPS = ["wick", "atr"], TARGETS = [2, 3];
export const variantId = (v) => `${v.brk}-${v.stop}-${v.rr}R`;
export function parseVariant(id) { const [brk, stop, r] = id.split("-"); return { brk, stop, rr: parseFloat(r) }; }
export function allVariants() { const o = []; for (const brk of BRK) for (const stop of STOPS) for (const rr of TARGETS) o.push({ brk, stop, rr }); return o; }

const WD = new Intl.DateTimeFormat("en-US", { weekday: "short", timeZone: NY });
export function sessionDay(ymd) {
  const start = zoneToUtc(ymd, "09:30", NY), wd = WD.format(new Date(start * 1000));
  if (wd === "Sat" || wd === "Sun") return null;
  return { id: `${ymd}:ny`, ymd, start, rangeEnd: start + 900, until: zoneToUtc(ymd, "12:00", NY), exitBy: zoneToUtc(ymd, "16:00", NY) };
}

// Causal scan of one day up to nowSec (only bars that closed by nowSec). ctx = lab.market(bars, name) plus ctx.b5x/ix5x.
export function scanDay(ctx, v, day, nowSec = Infinity) {
  const st = { id: day.id, stage: "waiting-range", range: null, brk: null, signal: null }, first = [];
  for (let k = 0; k < 15; k++) { const b = ctx.b1[ctx.ix1.get(day.start + k * 60)]; if (!b || b.t + 60 > nowSec) return st; first.push(b); }
  if (!isOpen(ctx, day.start + 14 * 60)) { st.stage = "market-closed"; return st; }
  const H = Math.max(...first.map((b) => b.h)), L = Math.min(...first.map((b) => b.l));
  st.range = { high: H, low: L };
  if (!(H > L)) { st.stage = "flat-range"; return st; }
  st.stage = "waiting-break";
  const step = v.brk === "5m" ? 300 : 60;
  let tb = null, dir = 0;
  for (let t = day.rangeEnd; t < day.until && t + step <= nowSec; t += step) {
    const b = step === 60 ? ctx.b1[ctx.ix1.get(t)] : ctx.b5[ctx.ix5.get(t)]; if (!b) continue;
    if (b.c > H) { dir = 1; tb = t + step; break; } if (b.c < L) { dir = -1; tb = t + step; break; }
  }
  if (!dir) { if (nowSec >= day.until) st.stage = "window-closed"; return st; }
  st.brk = { dir, at: tb }; st.stage = "waiting-retest";
  for (let t = tb; t < day.until && t + 60 <= nowSec; t += 60) {
    const b = ctx.b1[ctx.ix1.get(t)]; if (!b) continue;
    if (dir > 0 ? b.c < L : b.c > H) { st.stage = "setup-failed"; return st; }
    const into = dir > 0 ? b.l <= H : b.h >= L, back = dir > 0 ? b.c > H && b.c > b.o : b.c < L && b.c < b.o;
    if (into && back) {
      const fillT = t + 60, stop = v.stop === "wick" ? structStop(ctx, fillT, dir, dir > 0 ? b.l : b.h) : undefined;
      if (v.stop === "wick" && stop == null) { st.stage = "stop-too-wide"; return st; }
      st.signal = { t: fillT, dir, stop, ref: b.c }; st.stage = "signal"; return st;
    }
  }
  if (nowSec >= day.until) st.stage = "window-closed";
  return st;
}
export function daysOf(b1) { const o = []; for (let t = Math.floor(b1[0].t / 86400) * 86400; t <= b1[b1.length - 1].t; t += 86400) o.push(new Date(t * 1000).toISOString().slice(0, 10)); return o; }
const bracket = (v, s, day) => ({ rr: v.rr, maxHoldMin: 1440, exitAt: day.exitBy, ...(v.stop === "wick" ? { stopPrice: s.stop } : { stopAtr: 1.5 }) });

export function backtest(ctx, v, from = -Infinity, to = Infinity) {
  const trades = []; let live = 0;
  for (const ymd of daysOf(ctx.b1)) {
    const day = sessionDay(ymd); if (!day || day.start < from || day.exitBy > to || day.start < ctx.b1[0].t + 86400 || day.exitBy > ctx.b1[ctx.b1.length - 1].t) continue;
    const st = scanDay(ctx, v, day); if (["market-closed", "waiting-range", "flat-range"].includes(st.stage)) continue;
    live++; if (!st.signal) continue;
    const tr = trade(ctx, st.signal.t, st.signal.dir, bracket(v, st.signal, day));
    if (tr) trades.push({ ...tr, market: ctx.name, day: day.id });
  }
  return { trades, days: live };
}
// Random baseline: every live day, a random 1m fill between 09:46 and 12:00 New York, a random side, the variant's own
// average stop % on that market, the same R, flat at 16:00 New York.
export function randomDays(ctx, riskPct, rr, seed, from = -Infinity, to = Infinity) {
  const rand = rng(seed), out = [];
  for (const ymd of daysOf(ctx.b1)) {
    const day = sessionDay(ymd); if (!day || day.start < from || day.exitBy > to || day.start < ctx.b1[0].t + 86400 || day.exitBy > ctx.b1[ctx.b1.length - 1].t) continue;
    const st = scanDay(ctx, { brk: "1m", stop: "atr", rr }, day, day.rangeEnd); if (["market-closed", "waiting-range", "flat-range"].includes(st.stage)) continue;
    const slots = (day.until - day.rangeEnd) / 60 - 1, fillT = day.rangeEnd + 60 * (1 + Math.floor(rand() * slots)), dir = rand() < 0.5 ? 1 : -1;
    const tr = trade(ctx, fillT, dir, { riskPct, rr, maxHoldMin: 1440, exitAt: day.exitBy });
    if (tr) out.push({ ...tr, market: ctx.name });
  }
  return out;
}

// ---------- the CHIEF's call ----------
// choice = proof/orb-retest-choice.json {variant: "<id>" | null, markets}. state = {bars: 1m closed bars (>= 2 days, oldest
// first, gap-filled), nowSec, market, tradedDays: Set of day ids}. Enters only on the minute the signal's fill bar opens.
export function decide(state, choice = { variant: null }) {
  if (!choice || !choice.variant) return { action: "stand-aside", reason: choice?.reason || "the NY opening-range retest did not survive out of sample after fees" };
  if (choice.markets && !choice.markets.includes(state.market)) return { action: "stand-aside", reason: `${state.market}: not confirmed on this market` };
  const b1 = state.bars || []; if (b1.length < 2000) return { action: "wait", reason: "need about 2 days of 1m bars" };
  const v = parseVariant(choice.variant), now = state.nowSec ?? b1[b1.length - 1].t + 60, minute = Math.floor(now / 60) * 60;
  const day = sessionDay(dateIn(now, NY));
  if (!day || now < day.start || now >= day.until) return { action: "wait", stage: "outside-session", reason: "no NY opening-range window open" };
  if (state.tradedDays && state.tradedDays.has(day.id)) return { action: "wait", stage: "done", reason: "one trade per day: already traded" };
  const bars = b1.filter((b) => b.t < minute), last = bars[bars.length - 1];
  const ctx = market([...bars, { ...last, t: minute, o: last.c, h: last.c, l: last.c, v: last.v }], state.market);
  const st = scanDay(ctx, v, day, minute);
  if (st.stage === "signal" && st.signal.t === minute) {
    const s = st.signal, side = s.dir > 0 ? "buy" : "sell";
    return { action: "enter", side, market: state.market, entryRef: s.ref, stopPrice: s.stop ?? null, stopAtr: v.stop === "atr" ? 1.5 : null, rr: v.rr, flatBy: day.exitBy, day: day.id, range: st.range,
      reason: `NY 15m range ${side === "buy" ? "broken up" : "broken down"}, retested on 1m, rejection candle; ${v.rr}:1` };
  }
  return { action: "wait", stage: st.stage, day: day.id, range: st.range, reason: st.stage };
}
export { summary, aggregate, index };
