// Classic OPENING RANGE BREAKOUT. Same method as firstCandle.js (same fills, bracket simulator, fees, stats), so the two
// results can be read side by side.
//   1. Opening range = high H and low L of the first N minutes (5, 15, 30, 60) after the session open
//      (New York 09:30 or London 08:00, DST from the Intl database).
//   2. Entry: the first 5m bar (UTC-aligned) after the range that CLOSES above H (long) or below L (short).
//      Fill at the open of the next 1m bar (= the 5m bar's close time).
//   3. Stop: range midpoint ("mid") or the opposite side of the range ("far").
//      Target: 1R, 1.5R, 2R, or "range height" (entry +/- (H - L)).
//   4. Optional filter: trade only in the direction of the 1h trend (last closed 1h close vs its EMA20) or of the prior
//      UTC day (close vs open). A flat filter reading = no trade.
//   5. One trade per day per market per variant. Flat by 22:55 Athens.
// Choices the task did not make, fixed BEFORE any test (rule 36: settings, not tuned on results):
//   weekdays only (Mon-Fri in the session's zone); entries allowed for 4 h after the open; a range with no volume
//   (market closed) is skipped; a 1m bar touching both stop and target is a stop; a stop gapped through fills at that
//   bar's open; fee 0.04% per side.
import { zoneToUtc, index, aggregate, simulate, stats, rng, DEFAULTS } from "./firstCandle.js";

export const ORB_DEFAULTS = { ...DEFAULTS, entryHours: 4, flatBy: "22:55", flatTz: "Europe/Athens", emaLen: 20 };
export const SESSIONS = { ny: { tz: "America/New_York", open: "09:30" }, london: { tz: "Europe/London", open: "08:00" } };
export const RANGES = [5, 15, 30, 60];
export const STOPS = ["mid", "far"];
export const TARGETS = ["1R", "1.5R", "2R", "range"];
export const FILTERS = ["none", "trend1h", "priorDay"];

export const variantId = (v) => `${v.session}-${v.rangeMin}m-${v.stop}-${v.target}-${v.filter}`;
export function parseVariant(id) {
  const [session, r, stop, target, filter] = id.split("-");
  return { session, rangeMin: parseInt(r, 10), stop, target, filter };
}
export function allVariants() {
  const out = [];
  for (const session of Object.keys(SESSIONS)) for (const rangeMin of RANGES) for (const stop of STOPS) for (const target of TARGETS) for (const filter of FILTERS)
    out.push({ session, rangeMin, stop, target, filter });
  return out;
}

const WD = new Intl.DateTimeFormat("en-US", { weekday: "short", timeZone: "UTC" });
// The session of calendar date ymd: {id, start, rangeEnd, until, exitBy} in UTC seconds, or null on a weekend.
export function sessionDay(ymd, v, o = ORB_DEFAULTS) {
  const S = SESSIONS[v.session], wd = WD.format(new Date(ymd + "T12:00:00Z"));
  if (wd === "Sat" || wd === "Sun") return null;
  const start = zoneToUtc(ymd, S.open, S.tz);
  return { id: `${ymd}:${v.session}`, ymd, start, rangeEnd: start + v.rangeMin * 60, until: start + o.entryHours * 3600, exitBy: zoneToUtc(ymd, o.flatBy, o.flatTz) };
}

// ---------- filters (causal: only bars closed before tSec) ----------
export function emaSeries(closes, n) { const k = 2 / (n + 1), out = []; let e = null; for (const c of closes) { e = e == null ? c : e + k * (c - e); out.push(e); } return out; }
export function makeContext(b1, o = ORB_DEFAULTS) {
  const ix1 = index(b1), b5 = aggregate(b1, 5), b60 = aggregate(b1, 60);
  return { b1, ix1, b5, ix5: index(b5), b60, ix60: index(b60), ema60: emaSeries(b60.map((b) => b.c), o.emaLen) };
}
// +1 / -1 / 0: last 1h bar that closed by tSec, close vs EMA. Needs emaLen hours of history.
export function trendDir(ctx, tSec, o = ORB_DEFAULTS) {
  const i = ctx.ix60.get(Math.floor(tSec / 3600) * 3600 - 3600);
  if (i == null || i < o.emaLen) return 0;
  return Math.sign(ctx.b60[i].c - ctx.ema60[i]);
}
// +1 / -1 / 0: the prior UTC day's close vs its open.
export function priorDayDir(ctx, ymd) {
  const d0 = Date.parse(ymd + "T00:00:00Z") / 1000, a = ctx.ix1.get(d0 - 86400), b = ctx.ix1.get(d0 - 60);
  if (a == null || b == null) return 0;
  return Math.sign(ctx.b1[b].c - ctx.b1[a].o);
}

// ---------- the scan for one session day (causal up to nowSec) ----------
export function scanDay(ctx, v, day, nowSec = Infinity, o = ORB_DEFAULTS) {
  const st = { id: day.id, stage: "waiting-range", range: null, signal: null };
  const n5 = v.rangeMin / 5, first = [];
  for (let k = 0; k < v.rangeMin; k++) { const b = ctx.b1[ctx.ix1.get(day.start + k * 60)]; if (!b || b.t + 60 > nowSec) return st; first.push(b); }
  if (first.reduce((s, b) => s + b.v, 0) <= 0) { st.stage = "market-closed"; return st; }
  const H = Math.max(...first.map((b) => b.h)), L = Math.min(...first.map((b) => b.l));
  st.range = { high: H, low: L, mid: (H + L) / 2, height: H - L };
  if (!(H > L)) { st.stage = "flat-range"; return st; }
  const want = v.filter === "trend1h" ? trendDir(ctx, day.rangeEnd, o) : v.filter === "priorDay" ? priorDayDir(ctx, day.ymd) : null;
  if (want === 0) { st.stage = "filter-flat"; return st; }
  st.stage = "waiting-break";
  const i0 = ctx.ix5.get(day.rangeEnd); if (i0 == null || n5 < 1) return st;
  for (let i = i0; i < ctx.b5.length && ctx.b5[i].t < day.until && ctx.b5[i].t + 300 <= nowSec; i++) {
    const b = ctx.b5[i], dir = b.c > H ? 1 : b.c < L ? -1 : 0;
    if (!dir) continue;
    if (want != null && dir !== want) { st.stage = "against-filter"; st.broke = dir; return st; } // first break is the day's break
    const stop = v.stop === "mid" ? st.range.mid : dir > 0 ? L : H;
    st.signal = { t: b.t, closeT: b.t + 300, dir, stop, ref: b.c }; st.stage = "signal"; return st;
  }
  if (nowSec >= day.until) st.stage = "window-closed";
  return st;
}
export const rrFor = (v, entry, stop, height) => (v.target === "range" ? height / Math.abs(entry - stop) : parseFloat(v.target));

export function daysOf(b1) {
  const out = []; if (!b1.length) return out;
  for (let t = Math.floor(b1[0].t / 86400) * 86400; t <= b1[b1.length - 1].t; t += 86400) out.push(new Date(t * 1000).toISOString().slice(0, 10));
  return out;
}

export function backtestOrb(ctx, v, from = -Infinity, to = Infinity, o = ORB_DEFAULTS) {
  const trades = []; let live = 0;
  for (const ymd of daysOf(ctx.b1)) {
    const day = sessionDay(ymd, v, o); if (!day || day.start < from || day.exitBy > to || day.start < ctx.b1[0].t || day.exitBy > ctx.b1[ctx.b1.length - 1].t) continue;
    const st = scanDay(ctx, v, day, Infinity, o);
    if (st.stage === "market-closed" || st.stage === "waiting-range") continue;
    live++;
    if (!st.signal) continue;
    const s = st.signal, i = ctx.ix1.get(s.closeT); if (i == null) continue;
    const entry = ctx.b1[i].o, rr = rrFor(v, entry, s.stop, st.range.height);
    const tr = simulate(ctx.b1, ctx.ix1, s.closeT, s.dir, s.stop, day.exitBy, { ...o, rr });
    if (tr) trades.push({ ...tr, rr, day: day.id });
  }
  return { trades, days: live };
}

// Random-entry baseline with the same bracket: same session days, same entry window, same flat time, same fees;
// random 5m close and random side; stop distance = the variant's own in-sample average risk %, target = its average R.
export function randomOrb(ctx, v, riskPct, rr, seed, from = -Infinity, to = Infinity, o = ORB_DEFAULTS) {
  const rand = rng(seed), trades = [];
  for (const ymd of daysOf(ctx.b1)) {
    const day = sessionDay(ymd, v, o); if (!day || day.start < from || day.exitBy > to || day.start < ctx.b1[0].t || day.exitBy > ctx.b1[ctx.b1.length - 1].t) continue;
    const st = scanDay(ctx, v, { ...day }, day.rangeEnd, o); if (st.stage === "market-closed" || st.stage === "waiting-range") continue;
    const slots = Math.floor((day.until - day.rangeEnd) / 300), fillT = day.rangeEnd + 300 * (1 + Math.floor(rand() * slots)), dir = rand() < 0.5 ? 1 : -1;
    const i = ctx.ix1.get(fillT); if (i == null) continue;
    const tr = simulate(ctx.b1, ctx.ix1, fillT, dir, ctx.b1[i].o * (1 - dir * riskPct), day.exitBy, { ...o, rr });
    if (tr) trades.push(tr);
  }
  return trades;
}

// Sizing for Alex's account: risk $ per trade INCLUDING both fees (as the office sizes), capped by the market's leverage.
export function sizing(trades, { riskUsd = 15, equity = 5000, lev = 2, feePerSide = 0.0004 } = {}) {
  if (!trades.length) return null;
  const cap = equity * lev, n = trades.map((t) => riskUsd / (t.riskPct + 2 * feePerSide));
  const over = n.filter((x) => x > cap).length;
  return { riskUsd, lev, capUsd: cap, medianNotional: [...n].sort((a, b) => a - b)[Math.floor(n.length / 2)], maxNotional: Math.max(...n), overCap: over, overCapPct: over / n.length };
}
export { stats };

// ---------- the CHIEF's call ----------
// choice = proof/orb-choice.json: {variant: "<id>" | null, markets: [...]}. state = {bars: 1m closed bars (>= 2 days,
// gap-filled, oldest first), nowSec, market, tradedDays: Set of day ids}.
export function decide(state, choice = { variant: null }, o = ORB_DEFAULTS) {
  if (!choice || !choice.variant) return { action: "stand-aside", reason: choice?.reason || "no opening-range-breakout variant won out of sample after fees" };
  if (choice.markets && state.market && !choice.markets.includes(state.market)) return { action: "stand-aside", reason: `${state.market}: the chosen ORB variant was not confirmed on this market` };
  const b1 = state.bars || []; if (b1.length < 120) return { action: "wait", stage: "no-data", reason: "not enough bars" };
  const v = parseVariant(choice.variant), now = state.nowSec ?? b1[b1.length - 1].t + 60, done = state.tradedDays || new Set();
  const ymd = new Date(now * 1000).toISOString().slice(0, 10), day = sessionDay(ymd, v, o);
  if (!day || now < day.start || now >= day.until) return { action: "wait", stage: "outside-session", reason: "no opening-range window open right now" };
  if (done.has(day.id)) return { action: "wait", stage: "done", day: day.id, reason: "one trade per day: already traded" };
  const ctx = makeContext(b1, o), st = scanDay(ctx, v, day, now, o);
  if (st.stage === "signal" && st.signal.closeT === Math.floor(now / 60) * 60) {
    const s = st.signal, side = s.dir > 0 ? "buy" : "sell", rr = rrFor(v, s.ref, s.stop, st.range.height);
    return { action: "enter", side, entryRef: s.ref, stop: s.stop, target: s.ref + s.dir * rr * Math.abs(s.ref - s.stop), day: day.id, range: st.range, flatBy: day.exitBy,
      reason: `5m close ${side === "buy" ? "above" : "below"} the ${v.rangeMin}-minute opening range; stop ${v.stop === "mid" ? "at the midpoint" : "at the other side"}, target ${v.target}` };
  }
  const why = { "waiting-range": "opening range still forming", "market-closed": "market closed (no volume in the range)", "flat-range": "range has no height",
    "filter-flat": "filter has no direction today: no trade", "against-filter": "the break went against the filter: no trade today", "waiting-break": "no 5m close beyond the range yet",
    "window-closed": "entry window closed", signal: "today's break already happened" }[st.stage];
  return { action: "wait", stage: st.stage, day: day.id, range: st.range, reason: why || st.stage };
}
