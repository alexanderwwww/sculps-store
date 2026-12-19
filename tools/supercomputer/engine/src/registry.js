// The whale registry: every wallet the engine has seen move big money or hold a big position, with a nickname
// that never changes ("Whale #1" stays Whale #1 across restarts), its size, and what it holds per asset.
// Ranking is by live numbers only (account value, position size), never by a label.
export class Registry {
  constructor(state = {}) {
    this.w = new Map(Object.entries(state.wallets || {}));
    this.next = state.next || this.w.size + 1;
  }
  key(addr) { return String(addr).startsWith("0x") ? String(addr).toLowerCase() : String(addr); }
  get(addr) { return addr ? this.w.get(this.key(addr)) || null : null; }
  nickname(addr) { return this.get(addr)?.nickname || null; }

  // Adds or refreshes a wallet. Nicknames are handed out once, in order of first registration.
  upsert(addr, info = {}) {
    if (!addr) return null;
    const k = this.key(addr);
    let r = this.w.get(k);
    if (!r) {
      r = { address: k, nickname: info.label ? `${info.label}` : `Whale #${this.next++}`, chain: info.chain || null, label: info.label || null,
        firstSeen: info.ts || Date.now(), sizeUsd: null, positions: {}, moves: 0, movedUsd: 0, sources: [] };
      this.w.set(k, r);
    }
    if (info.chain && !r.chain) r.chain = info.chain;
    if (info.label && !r.label) r.label = info.label;
    if (info.sizeUsd != null && Number.isFinite(+info.sizeUsd)) { r.sizeUsd = +info.sizeUsd; r.sizedAt = info.ts || Date.now(); }
    if (info.positions) r.positions = info.positions; // {asset: {side, usd, sizeCoin, entry, liq, lev}}
    if (info.source && !r.sources.includes(info.source)) r.sources.push(info.source);
    r.lastSeen = Math.max(r.lastSeen || 0, info.ts || Date.now());
    return r;
  }
  noteMove(addr, usd, ts) {
    const r = this.get(addr); if (!r) return;
    r.moves++; r.movedUsd += usd || 0; r.lastSeen = Math.max(r.lastSeen || 0, ts || Date.now());
  }

  // Biggest wallets overall by size (account value / balance).
  top(n = 20) {
    return [...this.w.values()].filter((r) => r.sizeUsd > 0).sort((a, b) => b.sizeUsd - a.sizeUsd).slice(0, n);
  }
  // Biggest per asset: by open position in that asset, then by how much of it they moved while we watched.
  topByAsset(asset, n = 20) {
    const A = String(asset).toUpperCase();
    return [...this.w.values()]
      .map((r) => ({ r, pos: Math.abs(r.positions?.[A]?.usd || 0), moved: r.movedByAsset?.[A] || 0 }))
      .filter((x) => x.pos > 0 || x.moved > 0)
      .sort((a, b) => b.pos - a.pos || b.moved - a.moved).slice(0, n)
      .map(({ r, pos, moved }) => ({ address: r.address, nickname: r.nickname, sizeUsd: r.sizeUsd, positionUsd: pos, side: r.positions?.[A]?.side || null,
        entry: r.positions?.[A]?.entry ?? null, liq: r.positions?.[A]?.liq ?? null, movedUsd: moved }));
  }
  noteAssetMove(addr, asset, usd) {
    const r = this.get(addr); if (!r) return;
    r.movedByAsset = r.movedByAsset || {}; r.movedByAsset[asset] = (r.movedByAsset[asset] || 0) + (usd || 0);
  }
  // Per asset top N; a wallet outside every list and outside the overall top N is not a whale (yet).
  board(assets, n = 20) { return Object.fromEntries(assets.map((a) => [a, this.topByAsset(a, n)])); }
  get size() { return this.w.size; }
  toJSON() { return { next: this.next, wallets: Object.fromEntries(this.w) }; }
}
