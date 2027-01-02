// "How big is big" is learned per market from that market's own tape (rule 36), never a fixed number in code.
// Each key (e.g. "hyperliquid:BTC", "bitcoin:BTC") keeps a rolling window of recent sizes in USD; the cut is the
// chosen quantile of that window (default top 0.1%). Settings can pin a fixed USD cut per key or set a floor.
export class Thresholds {
  constructor({ quantile = 0.999, window = 20000, minSamples = 300, floorUsd = 0, fixedUsd = {}, perKeyQuantile = {} } = {}) {
    Object.assign(this, { quantile, window, minSamples, floorUsd, fixedUsd, perKeyQuantile });
    this.m = new Map();
  }
  #slot(key) {
    let s = this.m.get(key);
    if (!s) { s = { buf: new Float64Array(this.window), n: 0, i: 0, cut: null, dirty: 0 }; this.m.set(key, s); }
    return s;
  }
  add(key, usd) {
    if (!(usd > 0)) return;
    const s = this.#slot(key);
    s.buf[s.i] = usd; s.i = (s.i + 1) % this.window; s.n = Math.min(this.window, s.n + 1);
    // re-sorting on every sample is wasteful: refresh after 1% of the window has changed
    if (++s.dirty >= Math.max(1, Math.floor(this.window / 100)) || s.cut == null) s.cut = null;
  }
  samples(key) { return this.m.get(key)?.n || 0; }
  // null while the market is still warming up (fewer than minSamples seen) and no fixed cut is set
  cut(key) {
    if (this.fixedUsd[key] != null) return this.fixedUsd[key];
    const s = this.m.get(key);
    if (!s || s.n < this.minSamples) return null;
    if (s.cut == null) {
      const a = Array.from(s.buf.subarray(0, s.n)).sort((x, y) => x - y);
      s.cut = quantileSorted(a, this.perKeyQuantile[key] ?? this.quantile); s.dirty = 0;
    }
    return Math.max(this.floorUsd, s.cut);
  }
  isBig(key, usd) { const c = this.cut(key); return c != null && usd >= c; }
  snapshot() {
    const out = {};
    for (const k of this.m.keys()) out[k] = { samples: this.samples(k), cutUsd: this.cut(k) };
    return out;
  }
  // Persist the windows so a restart does not wait for a new warm-up.
  toJSON() { const o = {}; for (const [k, s] of this.m) o[k] = Array.from(s.buf.subarray(0, s.n)); return o; }
  load(o) { for (const [k, arr] of Object.entries(o || {})) for (const v of arr.slice(-this.window)) this.add(k, v); }
}

// Linear-interpolated quantile of an ascending array.
export function quantileSorted(a, q) {
  if (!a.length) return null;
  const pos = (a.length - 1) * q, lo = Math.floor(pos), hi = Math.ceil(pos);
  return a[lo] + (a[hi] - a[lo]) * (pos - lo);
}
