// "First candle rule" (Alex's reel, The Quant Room, 2026-11-21; rules in .claude/skills/amethystus/SKILL.md), generalized
// so the same rule can run on any anchor candle (Alex: "use it as a strategy all day"):
//   1. An ANCHOR candle (default: the first 5-minute candle after 9:30 New York) gives two levels, its high H and low L.
//   2. On entry bars (1m by default), wait for a break of H or L WITH a fair value gap: candle 2 closes beyond the level,
//      candle 1 closed inside, and candle 1 high < candle 3 low (break up) / candle 1 low > candle 3 high (break down).
//   3. Wait for price to come back into that gap (retest), then an engulfing candle in the break direction: enter.
//   4. Stop beyond the retest swing, target 3 x risk. One trade per anchor per market.
// Pure functions. Bars: [{t (sec, bar open, UTC), o, h, l, c, v}], oldest first, gap-filled.
// Choices the reel does not make are fixed BEFORE any test (rule 36: settings, never tuned on results):
//   fill = OPEN of the 1m bar after the engulfing bar closes; a setup dies when a bar closes back through the far side
//   of the gap; a 1m bar that touches both stop and target is a stop; a stop gapped through fills at that bar's open;
//   a trade still open at the variant's exit time is closed at the last 1m close before it; fee 0.04% per side.

export const DEFAULTS = { rr: 3, feePerSide: 0.0004, minRiskPct: 0.0001 };

// ---------- time zones (DST from the Intl database, never a fixed offset) ----------
const fmts = new Map();
function parts(tz, tSec) {
  let f = fmts.get(tz);
  if (!f) { f = new Intl.DateTimeFormat("en-US", { timeZone: tz, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }); fmts.set(tz, f); }
  const p = Object.fromEntries(f.formatToParts(new Date(tSec * 1000)).map((x) => [x.type, x.value]));
  return { y: +p.year, m: +p.month, d: +p.day, H: +p.hour, M: +p.minute };
}
// UTC epoch seconds of wall-clock `hhmm` on date `ymd` in zone `tz`.
export function zoneToUtc(ymd, hhmm, tz) {
  const [y, m, d] = ymd.split("-").map(Number), [H, M] = hhmm.split(":").map(Number);
  const want = Date.UTC(y, m - 1, d, H, M) / 1000;
  let t = want;
  for (let k = 0; k < 3; k++) { const p = parts(tz, t); t += want - Date.UTC(p.y, p.m - 1, p.d, p.H, p.M) / 1000; }
  const p = parts(tz, t);
  if (p.H !== H || p.M !== M || p.d !== d) throw new Error(`${ymd} ${hhmm} does not exist in ${tz}`);
  return t;
}
export const nyToUtc = (ymd, hhmm) => zoneToUtc(ymd, hhmm, "America/New_York");
export const dateIn = (tSec, tz) => { const p = parts(tz, tSec); return `${p.y}-${String(p.m).padStart(2, "0")}-${String(p.d).padStart(2, "0")}`; };

// ---------- variants ----------
// Each variant lists anchors for a calendar date: {id, start (UTC sec), anchorMin, barMin, until, exitBy}.
const SESSIONS = [
  { name: "tokyo", tz: "Asia/Tokyo", open: "09:00" },
  { name: "london", tz: "Europe/London", open: "08:00" },
  { name: "newyork", tz: "America/New_York", open: "09:30" },
];
const sessionAnchors = (ymd, anchorMin, barMin) => SESSIONS.map((s) => {
  const start = zoneToUtc(ymd, s.open, s.tz);
  return { id: `${ymd}:${s.name}`, start, anchorMin, barMin, until: start + 150 * 60, exitBy: start + 390 * 60 };
});
export const VARIANTS = {
  // (a) the reel exactly: NY 9:30, entries until 12:00 NY, flat by 16:00 NY
  nyOpen: { label: "NY open only (5m anchor, 1m entries)", anchors: (ymd) => { const s = nyToUtc(ymd, "09:30");
    return [{ id: `${ymd}:newyork`, start: s, anchorMin: 5, barMin: 1, until: nyToUtc(ymd, "12:00"), exitBy: nyToUtc(ymd, "16:00") }]; } },
  // (b) Tokyo 9:00 JST, London 8:00 London, NY 9:30 NY; same 2.5 h entry window and 6.5 h hold limit as the NY session
  sessions: { label: "Tokyo + London + NY opens (5m anchor, 1m entries)", anchors: (ymd) => sessionAnchors(ymd, 5, 1) },
  // (c) every UTC hour: first 5m candle of the hour, entries within that hour, flat 2 h after the hour starts
  hourly: { label: "first 5m of every hour (1m entries)", anchors: (ymd) => { const d0 = Date.UTC(...ymd.split("-").map((x, i) => (i === 1 ? +x - 1 : +x))) / 1000;
    return Array.from({ length: 24 }, (_, h) => ({ id: `${ymd}:h${h}`, start: d0 + h * 3600, anchorMin: 5, barMin: 1, until: d0 + h * 3600 + 3600, exitBy: d0 + h * 3600 + 7200 })); } },
  // (d) first 15m candle of each session, FVG/retest/engulfing on 5m bars
  sessions15: { label: "first 15m of each session (5m entries)", anchors: (ymd) => sessionAnchors(ymd, 15, 5) },
};

// ---------- core ----------
export function index(bars) { const m = new Map(); bars.forEach((b, i) => m.set(b.t, i)); return m; }
// 1m -> N-minute bars aligned on UTC multiples of N.
export function aggregate(b1, n) {
  if (n === 1) return b1;
  const out = [], s = n * 60;
  for (const b of b1) {
    const t = Math.floor(b.t / s) * s, x = out[out.length - 1];
    if (x && x.t === t) { x.h = Math.max(x.h, b.h); x.l = Math.min(x.l, b.l); x.c = b.c; x.v += b.v; x.k++; }
    else out.push({ t, o: b.o, h: b.h, l: b.l, c: b.c, v: b.v, k: 1 });
  }
  return out.filter((x) => x.k === n);
}

// Scans one anchor causally on `bars` (bar size = anchor.barMin) with lookup map `ix`. Returns the stage reached and the
// signal if one fired. Only bars that closed before `nowSec` are used, so a live call and a backtest see the same thing.
export function scanAnchor(bars, ix, a, nowSec = Infinity) {
  const bs = a.barMin * 60, nA = a.anchorMin / a.barMin;
  const st = { id: a.id, levels: null, stage: "waiting-anchor", setup: null, signal: null };
  const first = Array.from({ length: nA }, (_, k) => bars[ix.get(a.start + k * bs)]);
  if (first.some((b) => !b || b.t + bs > nowSec)) return st;
  if (first.reduce((s, b) => s + b.v, 0) <= 0) { st.stage = "market-closed"; return st; } // flat filled bars: no trading
  const H = Math.max(...first.map((b) => b.h)), L = Math.min(...first.map((b) => b.l));
  st.levels = { high: H, low: L }; st.stage = "waiting-break";
  const i0 = ix.get(a.start + a.anchorMin * 60); if (i0 == null) return st;
  let setup = null;
  for (let i = i0; i < bars.length && bars[i].t < a.until && bars[i].t + bs <= nowSec; i++) {
    const b = bars[i];
    if (!setup) {
      if (i < i0 + 2) continue;
      const c1 = bars[i - 2], c2 = bars[i - 1], c3 = b;
      if (c2.c > H && c1.c <= H && c1.h < c3.l) setup = { dir: 1, gapLow: c1.h, gapHigh: c3.l, fvgAt: c3.t, retestFrom: null, swing: null };
      else if (c2.c < L && c1.c >= L && c1.l > c3.h) setup = { dir: -1, gapLow: c3.h, gapHigh: c1.l, fvgAt: c3.t, retestFrom: null, swing: null };
      if (setup) st.stage = "waiting-retest";
      continue;
    }
    const d = setup.dir;
    if ((d > 0 && b.c < setup.gapLow) || (d < 0 && b.c > setup.gapHigh)) { st.stage = "setup-failed"; st.setup = setup; return st; }
    if (setup.retestFrom == null && (d > 0 ? b.l <= setup.gapHigh : b.h >= setup.gapLow)) { setup.retestFrom = b.t; setup.swing = d > 0 ? b.l : b.h; st.stage = "waiting-engulfing"; }
    if (setup.retestFrom == null) continue;
    setup.swing = d > 0 ? Math.min(setup.swing, b.l) : Math.max(setup.swing, b.h);
    const p = bars[i - 1];
    const engulf = d > 0 ? b.c > b.o && p.c < p.o && b.o <= p.c && b.c >= p.o : b.c < b.o && p.c > p.o && b.o >= p.c && b.c <= p.o;
    if (engulf && p.t >= setup.retestFrom - bs) {
      st.signal = { t: b.t, closeT: b.t + bs, dir: d, stop: setup.swing, ref: b.c }; st.stage = "signal"; st.setup = setup; return st;
    }
  }
  st.setup = setup;
  if (nowSec >= a.until) st.stage = "window-closed";
  return st;
}

// Plays a trade on 1m bars: fill at the open of the 1m bar starting at fillT, bracket, forced exit at exitBy.
export function simulate(b1, ix1, fillT, dir, stop, exitBy, opts = {}) {
  const o = { ...DEFAULTS, ...opts };
  const i = ix1.get(fillT); if (i == null || fillT >= exitBy) return null;
  const entry = b1[i].o, risk = dir * (entry - stop);
  if (!(risk > entry * o.minRiskPct)) return null; // stop on the wrong side of the fill, or ~zero risk
  const target = entry + dir * o.rr * risk;
  let exit = null, why = null, at = null;
  for (let k = i; k < b1.length; k++) {
    const b = b1[k];
    if (b.t >= exitBy) { exit = b1[k - 1].c; why = "time"; at = b1[k - 1].t; break; }
    const hs = dir > 0 ? b.l <= stop : b.h >= stop, ht = dir > 0 ? b.h >= target : b.l <= target;
    if (hs) { exit = dir > 0 ? Math.min(stop, b.o) : Math.max(stop, b.o); why = "stop"; at = b.t; break; }
    if (ht) { exit = target; why = "target"; at = b.t; break; }
  }
  if (exit == null) return null; // ran off the end of the data: not counted
  const grossR = (dir * (exit - entry)) / risk, feeR = (o.feePerSide * (entry + exit)) / risk;
  return { entryT: fillT, exitT: at, dir, entry, stop, target, exit, why, risk, riskPct: risk / entry, grossR, feeR, netR: grossR - feeR };
}

// All anchors of a variant over the data range.
export function anchorsFor(variant, b1) {
  const v = VARIANTS[variant], out = [], seen = new Set();
  if (!b1.length) return out;
  for (let t = b1[0].t - 86400; t <= b1[b1.length - 1].t + 86400; t += 86400) {
    const ymd = new Date(t * 1000).toISOString().slice(0, 10);
    for (const a of v.anchors(ymd)) if (!seen.has(a.id) && a.start >= b1[0].t && a.exitBy <= b1[b1.length - 1].t) { seen.add(a.id); out.push(a); }
  }
  return out.sort((x, y) => x.start - y.start);
}

export function backtest(variant, b1, opts = {}) {
  const bars = { 1: b1 }, ixs = { 1: index(b1) };
  const trades = [], anchors = anchorsFor(variant, b1);
  let live = 0;
  for (const a of anchors) {
    if (!bars[a.barMin]) { bars[a.barMin] = aggregate(b1, a.barMin); ixs[a.barMin] = index(bars[a.barMin]); }
    const st = scanAnchor(bars[a.barMin], ixs[a.barMin], a);
    if (st.stage === "market-closed" || st.stage === "waiting-anchor") continue;
    live++;
    if (!st.signal) continue;
    const tr = simulate(b1, ixs[1], st.signal.closeT, st.signal.dir, st.signal.stop, a.exitBy, opts);
    if (tr) trades.push({ ...tr, anchor: a.id });
  }
  return { trades, anchors: live };
}

// Same anchors, same windows, same bracket and fees, but a random minute and a random side; stop distance = the
// strategy's own average risk for that market, so the only thing that differs is the entry rule.
export function randomBaseline(variant, b1, riskPct, seed = 1, opts = {}) {
  const rand = rng(seed), ix = index(b1), trades = [];
  for (const a of anchorsFor(variant, b1)) {
    const first = ix.get(a.start); if (first == null) continue;
    const vol = b1.slice(first, first + a.anchorMin).reduce((s, b) => s + b.v, 0); if (vol <= 0) continue;
    const from = a.start + a.anchorMin * 60, mins = Math.floor((a.until - from) / 60);
    const fillT = from + 60 * (1 + Math.floor(rand() * mins)), dir = rand() < 0.5 ? 1 : -1;
    const i = ix.get(fillT); if (i == null) continue;
    const tr = simulate(b1, ix, fillT, dir, b1[i].o * (1 - dir * riskPct), a.exitBy, opts);
    if (tr) trades.push(tr);
  }
  return trades;
}

export function stats(trades, days) {
  const n = trades.length; if (!n) return { trades: 0, perDay: 0 };
  const s = [...trades].sort((a, b) => a.exitT - b.exitT);
  let eq = 0, peak = 0, dd = 0;
  for (const t of s) { eq += t.netR; peak = Math.max(peak, eq); dd = Math.max(dd, peak - eq); }
  const wins = s.filter((t) => t.netR > 0).length, sd = Math.sqrt(s.reduce((a, t) => a + (t.netR - eq / n) ** 2, 0) / Math.max(1, n - 1));
  return { trades: n, perDay: days ? n / days : null, winRate: wins / n, targets: s.filter((t) => t.why === "target").length, stops: s.filter((t) => t.why === "stop").length,
    timeExits: s.filter((t) => t.why === "time").length, avgGrossR: s.reduce((a, t) => a + t.grossR, 0) / n, avgFeeR: s.reduce((a, t) => a + t.feeR, 0) / n,
    avgNetR: eq / n, netR: eq, tStat: sd ? (eq / n) / (sd / Math.sqrt(n)) : null, maxDrawdownR: dd, avgRiskPct: s.reduce((a, t) => a + t.riskPct, 0) / n };
}
export function rng(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

// ---------- the CHIEF's call ----------
// The variant the backtest picked is written to proof/strategy-choice.json; `choice` is that file's content.
// state = { bars: recent 1m bars (closed, oldest first, gap-filled; >= 1 day), nowSec, tradedAnchors: Set of anchor ids }
// Returns {action:"stand-aside", reason} when no variant beat the baseline out of sample, else
// {action:"wait", stage, anchor, levels, reason} | {action:"enter", side, entryRef, stop, target, anchor, levels, reason}.
export function decide(state, choice = { variant: null }, opts = {}) {
  const o = { ...DEFAULTS, ...opts };
  if (!choice || !choice.variant) return { action: "stand-aside", reason: choice?.reason || "no variant of the first-candle rule beat the random baseline after fees out of sample" };
  const b1 = state.bars || []; if (b1.length < 30) return { action: "wait", stage: "no-data", reason: "not enough bars" };
  const now = state.nowSec ?? b1[b1.length - 1].t + 60, done = state.tradedAnchors || new Set();
  const todays = [now - 86400, now].flatMap((t) => VARIANTS[choice.variant].anchors(new Date(t * 1000).toISOString().slice(0, 10)))
    .filter((a) => a.start <= now && now < a.until).sort((x, y) => y.start - x.start);
  if (!todays.length) return { action: "wait", stage: "between-anchors", reason: "no anchor window open right now" };
  const a = todays[0];
  if (done.has(a.id)) return { action: "wait", stage: "done", anchor: a.id, reason: "one trade per anchor: already traded" };
  const bars = aggregate(b1, a.barMin), st = scanAnchor(bars, index(bars), a, now);
  if (st.stage === "signal" && st.signal.closeT === Math.floor(now / 60) * 60) {
    const s = st.signal, side = s.dir > 0 ? "buy" : "sell", risk = s.dir * (s.ref - s.stop);
    return { action: "enter", side, entryRef: s.ref, stop: s.stop, target: s.ref + s.dir * o.rr * risk, anchor: a.id, levels: st.levels,
      reason: `${side === "buy" ? "broke the anchor high" : "broke the anchor low"} with a fair value gap, retested it, engulfing candle; stop beyond the retest swing, ${o.rr}:1` };
  }
  const why = { "waiting-anchor": "anchor candle still forming", "market-closed": "market closed (no volume in the anchor candle)", "waiting-break": "no break with a fair value gap yet",
    "waiting-retest": "gap found, waiting for price to come back into it", "waiting-engulfing": "in the gap, waiting for an engulfing candle",
    "setup-failed": "price closed back through the gap: no trade on this anchor", "window-closed": "entry window closed", signal: "the signal already passed" }[st.stage];
  return { action: "wait", stage: st.stage, anchor: a.id, levels: st.levels, setup: st.setup, reason: why };
}
