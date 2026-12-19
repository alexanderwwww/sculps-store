// Whale scoring: after every directional move, read the reference price 1m/5m/15m/1h later and record whether price
// went the whale's way. Per wallet (and per source, for anonymous prints) the engine keeps a hit rate with a 95%
// Wilson lower bound, so "good wallet" means measurably good, not lucky on three trades.
import { direction } from "./events.js";

export class Scorer {
  constructor({ horizonsSec = [60, 300, 900, 3600], prices, maxAgeSec = 30, state = {} } = {}) {
    this.H = horizonsSec; this.prices = prices; this.maxAgeSec = maxAgeSec;
    this.pending = state.pending || []; // {due, h, key, asset, dir, p0, ts}
    this.stats = state.stats || {};     // key -> {h -> {n, hit, flat, sumRet}}
    this.settled = state.settled || 0; this.expired = state.expired || 0;
  }
  // Keys a move is scored under: the wallet if there is one, and always its source and source+asset.
  keysOf(e) { return [e.wallet ? `wallet:${e.wallet}` : null, `source:${e.source}`, `asset:${e.source}:${e.asset}`].filter(Boolean); }
  track(e, p0 = e.price) {
    const dir = direction(e.side);
    if (!dir || !(p0 > 0)) return 0;
    for (const h of this.H) this.pending.push({ due: e.ts + h * 1000, h, keys: this.keysOf(e), asset: e.asset, dir, p0, ts: e.ts });
    return this.H.length;
  }
  // Settle every check that is due. A check whose later price is missing (feed gap) is dropped, never guessed.
  tick(nowMs) {
    const keep = [];
    for (const c of this.pending) {
      if (c.due > nowMs) { keep.push(c); continue; }
      const p1 = this.prices.at(c.asset, c.due, this.maxAgeSec);
      if (p1 == null) { if (nowMs - c.due > this.maxAgeSec * 1000) this.expired++; else keep.push(c); continue; }
      this.#record(c, p1); this.settled++;
    }
    this.pending = keep;
  }
  #record(c, p1) {
    const ret = c.dir * Math.log(p1 / c.p0);
    for (const k of c.keys) {
      const s = (this.stats[k] ||= {}), x = (s[c.h] ||= { n: 0, hit: 0, flat: 0, sumRet: 0 });
      x.n++; x.sumRet += ret; if (ret > 0) x.hit++; else if (ret === 0) x.flat++;
    }
  }
  // Hit rate counts flat outcomes as not-a-hit (a move that did nothing did not pay).
  report(key) {
    const s = this.stats[key] || {};
    return Object.fromEntries(this.H.map((h) => { const x = s[h] || { n: 0, hit: 0, flat: 0, sumRet: 0 };
      return [h, { n: x.n, hitRate: x.n ? x.hit / x.n : null, lowerBound: wilsonLower(x.hit, x.n), avgRetBps: x.n ? (x.sumRet / x.n) * 1e4 : null, flat: x.flat }]; }));
  }
  // Wallets worth copying: enough settled moves at horizon h and a lower bound above minLower.
  good({ h = 900, minN = 20, minLower = 0.5 } = {}) {
    return Object.keys(this.stats).filter((k) => k.startsWith("wallet:")).map((k) => ({ wallet: k.slice(7), ...this.report(k)[h] }))
      .filter((r) => r.n >= minN && r.lowerBound > minLower).sort((a, b) => b.lowerBound - a.lowerBound);
  }
  toJSON() { return { pending: this.pending, stats: this.stats, settled: this.settled, expired: this.expired }; }
}

// 95% Wilson score lower bound of a binomial proportion.
export function wilsonLower(k, n, z = 1.96) {
  if (!n) return null;
  const p = k / n, d = 1 + (z * z) / n, c = p + (z * z) / (2 * n), r = z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n));
  return (c - r) / d;
}
