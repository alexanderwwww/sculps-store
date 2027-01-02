// Reference price per asset: one chosen feed per asset (settings.priceRef), sampled at most once a second and kept
// for a few hours, so "what was the price 5 minutes after this whale bought" is read from a real print.
export class PriceBook {
  constructor({ keepSec = 3 * 3600 } = {}) { this.keepSec = keepSec; this.h = new Map(); }
  set(asset, price, tsMs) {
    if (!(price > 0) || !Number.isFinite(tsMs)) return;
    let a = this.h.get(asset); if (!a) { a = []; this.h.set(asset, a); }
    const sec = Math.floor(tsMs / 1000);
    const last = a[a.length - 1];
    if (last && last[0] === sec) { last[1] = price; return; }
    if (last && sec < last[0]) return; // out of order: ignore, the book only moves forward
    a.push([sec, price]);
    const cut = sec - this.keepSec; let i = 0; while (i < a.length && a[i][0] < cut) i++; if (i) a.splice(0, i);
  }
  last(asset) { const a = this.h.get(asset); return a && a.length ? { price: a[a.length - 1][1], ts: a[a.length - 1][0] * 1000 } : null; }
  // Last print at or before tsMs, if it is no older than maxAgeSec; otherwise null (never invented).
  at(asset, tsMs, maxAgeSec = 30) {
    const a = this.h.get(asset); if (!a || !a.length) return null;
    const s = tsMs / 1000; let lo = 0, hi = a.length - 1, best = -1;
    while (lo <= hi) { const m = (lo + hi) >> 1; if (a[m][0] <= s) { best = m; lo = m + 1; } else hi = m - 1; }
    if (best < 0 || s - a[best][0] > maxAgeSec) return null;
    return a[best][1];
  }
}
