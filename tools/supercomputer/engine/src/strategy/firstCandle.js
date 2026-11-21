// "First candle rule" (Alex's reel, The Quant Room, 2026-11-21; rules in .claude/skills/amethystus/SKILL.md):
//   1. 9:30 New York: the first 5-minute candle (9:30-9:35) gives the day's only two levels, its high H and low L.
//   2. On 1-minute bars, wait for a break of H or L WITH a fair value gap: 3 candles where candle 2 closes beyond the
//      level and candle 1 high < candle 3 low (break up) / candle 1 low > candle 3 high (break down).
//   3. Wait for price to come back into that gap (retest), then an engulfing candle in the break direction: enter.
//   4. Stop beyond the retest swing, target 3 x risk. One trade per day per market.
// Pure functions on 1-minute bars [{t (sec, bar open, UTC), o, h, l, c, v}]. No network.
// Choices the reel does not specify are settings (rule 36) with these defaults, never tuned on results:
//   entryUntil 12:00 NY (no new entries after), exitBy 16:00 NY (open trade closed at that bar's close),
//   fill = OPEN of the bar after the engulfing bar, a setup dies if a bar closes back through the far side of the gap,
//   a bar that touches both stop and target counts as a stop, a stop gapped through fills at the bar open.

export const DEFAULTS = { rr: 3, entryUntil: "12:00", exitBy: "16:00", feePerSide: 0.0004, minRiskPct: 0.0001 };

// UTC epoch seconds of a New York wall-clock time on a calendar date; DST handled by the Intl time-zone database.
const NYF = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
export function nyToUtc(ymd, hhmm) {
  const [y, m, d] = ymd.split("-").map(Number), [H, M] = hhmm.split(":").map(Number);
  for (const off of [4, 5]) { // New York is UTC-4 (EDT) or UTC-5 (EST)
    const t = Date.UTC(y, m - 1, d, H + off, M) / 1000;
    const p = Object.fromEntries(NYF.formatToParts(new Date(t * 1000)).map((x) => [x.type, x.value]));
    if (+p.hour === H && +p.minute === M && +p.day === d) return t;
  }
  throw new Error(`no NY time ${ymd} ${hhmm}`);
}
export const nyDate = (tSec) => { const p = Object.fromEntries(NYF.formatToParts(new Date(tSec * 1000)).map((x) => [x.type, x.value])); return `${p.year}-${p.month}-${p.day}`; };

// Scans one New York day causally. Returns the state after the last bar given: the levels, the setup stage, and the
// signal if one fired (index of the engulfing bar; the trade fills at the next bar's open). Because the scan only looks
// backwards, running it on bars up to "now" (decide) and on the whole day (backtest) gives the same signal.
export function scanDay(bars, ymd, opts = {}) {
  const o = { ...DEFAULTS, ...opts };
  const open = nyToUtc(ymd, "09:30"), until = nyToUtc(ymd, o.entryUntil);
  const idx = new Map(bars.map((b, i) => [b.t, i]));
  const first = [0, 1, 2, 3, 4].map((k) => bars[idx.get(open + 60 * k)]);
  const st = { ymd, open, levels: null, stage: "waiting-open", setup: null, signal: null };
  if (first.some((b) => !b)) { st.stage = first[0] ? "forming-first-candle" : "waiting-open"; return st; }
  const H = Math.max(...first.map((b) => b.h)), L = Math.min(...first.map((b) => b.l));
  st.levels = { high: H, low: L }; st.stage = "waiting-break";
  const start = idx.get(open + 300);
  if (start == null) return st;
  let setup = null;
  for (let i = start; i < bars.length && bars[i].t < until; i++) {
    const b = bars[i];
    if (!setup) {
      if (i < start + 2) continue;
      const c1 = bars[i - 2], c2 = bars[i - 1], c3 = b;
      if (c1.t < open + 300) continue; // the three candles come after the first 5-minute candle
      if (c2.c > H && c1.h < c3.l && c1.c <= H) setup = { dir: 1, gapLow: c1.h, gapHigh: c3.l, fvgAt: c3.t, retestFrom: null, swing: null };
      else if (c2.c < L && c1.l > c3.h && c1.c >= L) setup = { dir: -1, gapLow: c3.h, gapHigh: c1.l, fvgAt: c3.t, retestFrom: null, swing: null };
      if (setup) st.stage = "waiting-retest";
      continue;
    }
    const d = setup.dir;
    // dead if a bar closes through the far side of the gap
    if ((d > 0 && b.c < setup.gapLow) || (d < 0 && b.c > setup.gapHigh)) { st.stage = "setup-failed"; st.setup = setup; return st; }
    const inGap = d > 0 ? b.l <= setup.gapHigh : b.h >= setup.gapLow;
    if (setup.retestFrom == null && inGap) { setup.retestFrom = b.t; setup.swing = d > 0 ? b.l : b.h; st.stage = "waiting-engulfing"; }
    if (setup.retestFrom == null) continue;
    setup.swing = d > 0 ? Math.min(setup.swing, b.l) : Math.max(setup.swing, b.h);
    const p = bars[i - 1];
    const engulf = d > 0 ? b.c > b.o && p.c < p.o && b.o <= p.c && b.c >= p.o : b.c < b.o && p.c > p.o && b.o >= p.c && b.c <= p.o;
    if (engulf && p.t >= setup.retestFrom - 60) {
      st.signal = { i, t: b.t, dir: d, stop: setup.swing, ref: b.c }; st.stage = "signal"; st.setup = setup; return st;
    }
  }
  st.setup = setup;
  if (bars.length && bars[bars.length - 1].t >= until - 60) st.stage = st.stage === "signal" ? st.stage : "done-no-trade";
  return st;
}

// Plays one trade forward on 1m bars: fill at the open of bar i+1, bracket stop/target, forced exit at exitBy.
export function simulate(bars, i, dir, stop, ymd, opts = {}) {
  const o = { ...DEFAULTS, ...opts };
  const exitBy = nyToUtc(ymd, o.exitBy);
  const f = bars[i + 1]; if (!f || f.t >= exitBy) return null;
  const entry = f.o, risk = dir * (entry - stop);
  if (!(risk > entry * o.minRiskPct)) return null; // stop on the wrong side of the fill, or a zero-width stop
  const target = entry + dir * o.rr * risk;
  let exit = null, why = null, at = null;
  for (let k = i + 1; k < bars.length; k++) {
    const b = bars[k];
    if (b.t >= exitBy) { const pb = bars[k - 1]; exit = pb.c; why = "time"; at = pb.t; break; }
    const hitStop = dir > 0 ? b.l <= stop : b.h >= stop, hitTgt = dir > 0 ? b.h >= target : b.l <= target;
    if (hitStop) { exit = dir > 0 ? Math.min(stop, b.o) : Math.max(stop, b.o); why = "stop"; at = b.t; break; }
    if (hitTgt) { exit = target; why = "target"; at = b.t; break; }
  }
  if (exit == null) { const lb = bars[bars.length - 1]; exit = lb.c; why = "end-of-data"; at = lb.t; }
  const grossR = (dir * (exit - entry)) / risk, feeR = (o.feePerSide * (entry + exit)) / risk;
  return { entry, stop, target, exit, why, entryT: f.t, exitT: at, dir, risk, riskPct: risk / entry, grossR, feeR, netR: grossR - feeR };
}

// decide(state) for the office's CHIEF. state = { bars (today's 1m bars, closed only, oldest first), nowSec?, tradedToday? }
// Returns one of: {action:"wait", stage, levels?, reason} | {action:"enter", side, entryRef, stop, target, levels, reason}
// "enter" means: place at the next bar's open with this stop and a target of rr x the real fill-to-stop distance.
export function decide(state, opts = {}) {
  const o = { ...DEFAULTS, ...opts };
  const bars = state.bars || []; if (!bars.length) return { action: "wait", stage: "no-data", reason: "no bars" };
  const lastT = bars[bars.length - 1].t, ymd = nyDate(state.nowSec ?? lastT + 60);
  if (state.tradedToday) return { action: "wait", stage: "done", reason: "one trade per day per market: already traded" };
  const day = bars.filter((b) => nyDate(b.t) === ymd);
  const st = scanDay(day, ymd, o);
  if (st.stage === "signal" && st.signal.t === day[day.length - 1].t) {
    const s = st.signal, side = s.dir > 0 ? "buy" : "sell", risk = s.dir * (s.ref - s.stop);
    return { action: "enter", side, entryRef: s.ref, stop: s.stop, target: s.ref + s.dir * o.rr * risk, levels: st.levels,
      reason: `${side === "buy" ? "broke the 9:30 high" : "broke the 9:30 low"} with a fair value gap, retested the gap, engulfing candle` };
  }
  const why = { "waiting-open": "before 9:30 New York", "forming-first-candle": "first 5-minute candle still forming", "waiting-break": "no break with a fair value gap yet",
    "waiting-retest": "gap found, waiting for price to come back into it", "waiting-engulfing": "in the gap, waiting for an engulfing candle",
    "setup-failed": "price closed back through the gap: no trade today", "done-no-trade": "entry window closed", signal: "signal already passed" }[st.stage];
  return { action: "wait", stage: st.stage, levels: st.levels, setup: st.setup, reason: why };
}

// ---------- backtest helpers ----------
export function groupByNyDay(bars) {
  const m = new Map();
  for (const b of bars) { const d = nyDate(b.t); let a = m.get(d); if (!a) { a = []; m.set(d, a); } a.push(b); }
  return m;
}
export function stats(trades) {
  const n = trades.length; if (!n) return { trades: 0 };
  let eq = 0, peak = 0, dd = 0;
  for (const t of trades) { eq += t.netR; peak = Math.max(peak, eq); dd = Math.max(dd, peak - eq); }
  const wins = trades.filter((t) => t.netR > 0).length;
  return { trades: n, winRate: wins / n, targets: trades.filter((t) => t.why === "target").length, stops: trades.filter((t) => t.why === "stop").length,
    timeExits: trades.filter((t) => t.why === "time").length, avgGrossR: trades.reduce((a, t) => a + t.grossR, 0) / n, avgNetR: eq / n, netR: eq,
    maxDrawdownR: dd, avgRiskPct: trades.reduce((a, t) => a + t.riskPct, 0) / n, avgFeeR: trades.reduce((a, t) => a + t.feeR, 0) / n };
}
// Deterministic PRNG for the random baseline.
export function rng(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
// Random entries with the SAME bracket: a random minute between 9:35 and entryUntil, a random side, stop at the same
// distance the strategy used on average for that market (riskPct), target 3R, same fills, fees and exit rules.
export function randomTrade(day, ymd, riskPct, rand, opts = {}) {
  const o = { ...DEFAULTS, ...opts };
  const a = nyToUtc(ymd, "09:35"), z = nyToUtc(ymd, o.entryUntil);
  const cand = day.map((b, i) => [b, i]).filter(([b]) => b.t >= a && b.t < z);
  if (!cand.length) return null;
  const [b, i] = cand[Math.floor(rand() * cand.length)], dir = rand() < 0.5 ? 1 : -1;
  const f = day[i + 1]; if (!f) return null;
  return simulate(day, i, dir, f.o * (1 - dir * riskPct), ymd, o);
}
