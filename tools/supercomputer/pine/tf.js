// Chart timeframes for the X Scalper overlay (Alex 24 Nov: "every chart timeframe: 1m, 5m, 15m, 1h, 4h, daily, weekly,
// monthly, and whatever the page offers"). Self-contained functions (sent as source into the chart pages).
//   tfOf(res)                TradingView resolution ("1", "45", "240", "D", "1D", "2D", "W", "1W", "M", "3M", "30S") ->
//                            {unit: "s"|"m"|"d"|"w"|"M", n, ms}  (ms of one bar; a month counts 31 days only for ranges)
//   sourceFor(tf, have)      the coarsest interval a data source HAS that builds this timeframe exactly, and how many of
//                            them make one bar: have = [{iv:"15m", unit:"m", n:15}, ...]
//   aggregate(bars, tf)      candles of a finer interval -> candles of tf (weeks start Monday 00:00 UTC like TradingView,
//                            months are calendar months UTC, days 00:00 UTC; open = first, close = last, h/l extremes, v sum)
export function tfOf(res) {
  const s = String(res == null ? "15" : res).trim().toUpperCase();
  let m = s.match(/^(\d+)$/); if (m) return { unit: "m", n: +m[1], ms: +m[1] * 60e3 };
  m = s.match(/^(\d*)([SDWM])$/); if (!m) return { unit: "m", n: 15, ms: 900e3 };
  const n = m[1] ? +m[1] : 1, u = { S: "s", D: "d", W: "w", M: "M" }[m[2]];
  return { unit: u, n, ms: n * { s: 1e3, d: 864e5, w: 6048e5, M: 31 * 864e5 }[u] };
}
export function sourceFor(tf, have) {
  const minOf = (x) => (x.unit === "s" ? x.n / 60 : x.unit === "m" ? x.n : x.unit === "h" ? x.n * 60 : x.unit === "d" ? x.n * 1440 : x.unit === "w" ? x.n * 10080 : null);
  if (tf.unit === "M") {
    const exact = have.find((h) => h.unit === "M" && h.n === tf.n) || (tf.n > 1 && have.find((h) => h.unit === "M" && h.n === 1));
    if (exact) return { iv: exact.iv, per: tf.n / exact.n, agg: exact.n !== tf.n };
    const d = have.filter((h) => h.unit === "d" && h.n === 1)[0]; return d ? { iv: d.iv, per: null, agg: true } : null;
  }
  const want = minOf(tf);
  // weeks: only from whole days (or weeks) so the Monday boundary is exact
  const ok = have.filter((h) => { const hm = minOf(h); return hm && hm <= want && want % hm === 0 && (tf.unit !== "w" || h.unit === "d" || h.unit === "w") && (h.unit !== "w" || tf.unit === "w"); });
  if (!ok.length) return null;
  const best = ok.sort((a, b) => minOf(b) - minOf(a))[0];
  return { iv: best.iv, per: want / minOf(best), agg: minOf(best) !== want };
}
export function aggregate(bars, tf) {
  const key = (t) => {
    if (tf.unit === "M") { const d = new Date(t), m = d.getUTCFullYear() * 12 + d.getUTCMonth(); const k = Math.floor(m / tf.n) * tf.n; return [k, Date.UTC(Math.floor(k / 12), k % 12, 1)]; }
    // weeks counted from Monday 1970-01-05 00:00 UTC
    const base = tf.unit === "w" ? 4 * 864e5 : 0, k = Math.floor((t - base) / tf.ms); return [k, k * tf.ms + base];
  };
  const out = []; let cur = null, ck = null;
  for (const b of bars) {
    const [k, t] = key(b.t);
    if (k !== ck) { if (cur) out.push(cur); ck = k; cur = { t, o: +b.o, h: +b.h, l: +b.l, c: +b.c, v: b.v == null ? null : +b.v }; }
    else { cur.h = Math.max(cur.h, +b.h); cur.l = Math.min(cur.l, +b.l); cur.c = +b.c; if (cur.v != null && b.v != null) cur.v += +b.v; }
  }
  if (cur) out.push(cur);
  return out;
}
