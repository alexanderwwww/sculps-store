/* lens: the two BTC short setups that survived Alex's bear-market test (edge-lab/bear-shorts-2026-11-28.md, hlscalp/bearshorts.py),
   coded exactly as tested (test/setups.parity.mjs runs them against bearshorts.py on the same cached candles, every signal equal).
   R1: 15m range breakdown + retest, wide stop, maker entry, 3R target, Alex's crypto windows, BTC regime (e).
       OOS (newest third of regime-e bear days, BTC+ETH+SOL book) n 71, +0.290R; all 190 trades +0.280R, 46% wins.
   R2: Mon-Fri 16:30 Athens, the first 5m candle's low broken by a 1m close within 60 min, short, out after 2 h, BTC regime (b).
       OOS n 46, +0.433R; all 155 trades +0.383R, 43% wins. Same rule with no regime: +0.003R (the regime is the edge).
   Short only (Alex: "short only, while the market is bearish"); no long setup passed, so lens never makes one up. */
(function (root) {
  "use strict";
  const MIN = 60e3, DAY = 864e5, B5 = 0.0005, MAKER = 0.00015, TAKER = 0.00045, SLIP = 0.0002, MINSTOP = 0.0025;
  const MAXSTOP = { 5: 0.012, 15: 0.02 }, HOLD = { 5: 120, 15: 360 }, RANGE = { 15: 16 };
  const TESTED = {
    R1: { name: "15m breakdown + retest", regime: "e", window: "alex", tf: 15, entry: "maker", target: 3, oos: { n: 71, r: 0.290 }, all: { n: 190, r: 0.280, win: 0.46 }, noRegime: 0.112, src: "edge-lab/bear-shorts-2026-11-28.md" },
    R2: { name: "16:30 Athens first 5m low broken", regime: "b", window: "24/7", tf: 5, entry: "taker", target: "time", oos: { n: 46, r: 0.433 }, all: { n: 155, r: 0.383, win: 0.43 }, noRegime: 0.003, src: "edge-lab/bear-shorts-2026-11-28.md" },
  };
  /* Athens wall clock of t (ms) */
  function athensParts(t) {
    const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", weekday: "short" }).formatToParts(new Date(t)).map(x => [x.type, x.value]));
    return { y: +p.year, mo: +p.month, d: +p.day, h: +p.hour, mi: +p.minute, wd: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].indexOf(p.weekday) };
  }
  /* Alex's crypto windows (tools/supercomputer/schedule.py CRYPTO): 22:00-01:00 full, 15:00-19:00 half, the session's start day Mon-Fri */
  const WINDOWS = [["22:00", "01:00", 1.0], ["15:00", "19:00", 0.5]];
  function alexWindow(t) {
    const p = athensParts(t), mins = p.h * 60 + p.mi, m = s => +s.slice(0, 2) * 60 + +s.slice(3);
    for (const [st, en, f] of WINDOWS) { const a = m(st), b = m(en); let inside, day;
      if (a < b) { inside = a <= mins && mins < b; day = p.wd; } else if (mins >= a) { inside = true; day = p.wd; } else { inside = mins < b; day = (p.wd + 6) % 7; }
      if (inside && day < 5) return { on: true, size: f }; }
    return { on: false, size: 0 };
  }
  /* the Athens time 16:30 on the UTC day of t, as ms */
  function athensAt(y, mo, d, h, mi) {
    let t = Date.UTC(y, mo - 1, d, h, mi);   // guess UTC, then correct by Athens' offset at that moment (2 or 3 h)
    for (let k = 0; k < 2; k++) { const p = athensParts(t); t += ((h - p.h) * 60 + (mi - p.mi)) * MIN + (d - p.d) * DAY; }
    return t;
  }
  /* bars: {t (open ms), o,h,l,c} oldest first. n-minute candles from 1m, UTC-aligned; strict keeps only full ones (bearshorts agg). */
  function agg(bars, n, strict = true) {
    const out = []; let cur = null, cnt = 0;
    for (const b of bars) { const g = b.t - (b.t % (n * MIN));
      if (!cur || cur.t !== g) { if (cur && (!strict || cnt === n)) out.push(cur); cur = { t: g, o: b.o, h: b.h, l: b.l, c: b.c }; cnt = 1; }
      else { cur.h = Math.max(cur.h, b.h); cur.l = Math.min(cur.l, b.l); cur.c = b.c; cnt++; } }
    if (cur && (!strict || cnt === n)) out.push(cur);
    return out;
  }
  const sma = (c, n, i) => { if (i + 1 < n) return NaN; let s = 0; for (let k = i - n + 1; k <= i; k++) s += c[k]; return s / n; };
  /* regime at time t, from DAILY candles {t,o,h,l,c} (UTC days): the state for day D uses closes up to D-1 (bearshorts Regime.daystate).
     a: close < SMA20. b: close < SMA50 and SMA20 < SMA50. e: price at t < this week's Monday 00:00 UTC open, and a. */
  function regime(daily, t, price, weekOpen) {
    const d = Math.floor(t / DAY) - 1, i = daily.findIndex(x => Math.floor(x.t / DAY) === d); if (i < 0) return null;
    const c = daily.map(x => x.c), s20 = sma(c, 20, i), s50 = sma(c, 50, i);
    const a = isFinite(s20) && c[i] < s20, b = isFinite(s50) && c[i] < s50 && s20 < s50;
    const e = weekOpen != null && price < weekOpen && a;
    return { a, b, e, day: daily[i].t, close: c[i], sma20: s20, sma50: s50, weekOpen };
  }
  const weekStart = t => { const day = Math.floor(t / DAY); return (day - ((day - 4) % 7 + 7) % 7) * DAY; };
  /* R1 signals on 15m candles (strict, UTC): range = previous 16 bars, height 0.4-3%, a close below its low; within 6 bars a red bar
     tags the low (>= low x (1-0.15%)) and closes below it (a close above the range high first cancels). Wide stop = low + half the range. */
  function r1Signals(k15) {
    const n = RANGE[15], out = [], used = new Set();
    for (let i = n; i < k15.length - 1; i++) {
      let hi = -Infinity, lo = Infinity; for (let j = i - n; j < i; j++) { if (k15[j].h > hi) hi = k15[j].h; if (k15[j].l < lo) lo = k15[j].l; }
      if (!((hi - lo) / lo >= 0.004 && (hi - lo) / lo <= 0.03) || !(k15[i].c < lo)) continue;
      for (let k = i + 1; k < Math.min(k15.length, i + 7); k++) {
        const x = k15[k]; if (x.c > hi) break;
        if (x.h >= lo * (1 - 0.0015) && x.c < lo && x.c < x.o) { if (!used.has(k)) { used.add(k); out.push({ t: x.t + 15 * MIN, e: x.c, stop: lo + 0.5 * (hi - lo), edge: lo, hi, lo, bar: k }); } break; }
      }
    }
    return out.sort((x, y) => x.t - y.t);   // bearshorts out_ orders by time (stable)
  }
  /* R2 signals: m1 = 1m candles, k5 = strict 5m. Mon-Fri, the 1m bar at 16:30 Athens must exist and 60 bars before it (bearshorts f_session) */
  function r2Signals(m1, k5, live = false) {
    const out = [], idx = new Map(m1.map((b, i) => [b.t, i])), k5i = new Map(k5.map((b, i) => [b.t, i]));
    if (!m1.length) return out;
    const days = new Set(); for (let t = m1[0].t - DAY; t <= m1[m1.length - 1].t + DAY; t += DAY) { const p = athensParts(t); days.add(`${p.y}-${p.mo}-${p.d}`); }
    for (const s of days) {
      const [y, mo, d] = s.split("-").map(Number), T0 = athensAt(y, mo, d, 16, 30), p = athensParts(T0); if (p.wd > 4) continue;
      const i0 = idx.get(T0); if (i0 == null || i0 < 60 || (!live && i0 >= m1.length - 120)) continue;   // the backtest needed 2 h after; live does not
      const j = k5i.get(T0); if (j == null) continue; const K = k5[j];
      const a = m1.findIndex(b => b.t >= T0 + 5 * MIN); if (a < 0) continue;
      for (let k = a; k < Math.min(m1.length, a + 60); k++) if (m1[k].c < K.l) { out.push({ t: m1[k].t + MIN, e: m1[k].c, stop: K.h * (1 + B5), edge: K.l, k5: K, bar: k }); break; }
    }
    return out.sort((x, y) => x.t - y.t);
  }
  /* the trade as tested: entry (R1 maker at the signal close; R2 taker at the next 1m open, here the signal close + the live price),
     stop clamped to 0.25% min, refused above the max stop; target 3R (R1) or time exit (R2); the reborn "not late" check and calc.plan gates */
  function plan(rule, sig, px) {
    const T = TESTED[rule], tf = T.tf; let e = T.entry === "taker" && px > 0 ? px : sig.e, stop = sig.stop;
    if (!(stop > e)) return { ok: false, why: "price is already above the stop" };
    if ((stop - e) / e < MINSTOP) stop = e * (1 + MINSTOP);
    if ((stop - e) / e > MAXSTOP[tf]) return { ok: false, why: `stop ${((stop - e) / e * 100).toFixed(2)}% away, over the tested ${MAXSTOP[tf] * 100}% cap` };
    const d = stop - e, R = T.target === "time" ? 1 : T.target, tgt = e - R * d;
    if (sig.edge != null && Math.abs(e - sig.edge) > 0.5 * Math.abs(tgt - sig.edge)) return { ok: false, why: "late: price ran more than halfway to the target from the level" };
    const fin = T.entry === "maker" ? MAKER : TAKER + SLIP, fees = e * fin + tgt * MAKER;
    if ((R * d - fees) / d < 0.5 || fees / (R * d) > 0.2) return { ok: false, why: "fees too big a share of the target (tested gate)" };
    return { ok: true, side: "SHORT", entry: e, stop, target: T.target === "time" ? null : tgt, exitAfterMin: HOLD[tf], entryHow: T.entry === "maker" ? "post-only limit at " + e.toFixed(1) + " (fills only if price trades through it within 2 min)" : "market", risk: d };
  }
  const API = { TESTED, alexWindow, athensParts, athensAt, agg, regime, weekStart, r1Signals, r2Signals, plan, MIN, DAY };
  root.LensSetups = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof globalThis !== "undefined" ? globalThis : this);
