// WHALES desk: the whale engine's own normalizers, run inside the page on the feeds a browser can open keylessly
// (Kraken spot + futures trades, Hyperliquid trades with both wallets). Same code as tools/supercomputer/engine:
// KR.parseSpot/parseFutures/mergePrints, HL.walletFlows, Thresholds (top 0.1% of each market's own tape, $50K floor),
// makeEvent. The on-chain sources (BTC mempool, ETH, XRP, SOL) need the Node engine; that part shows as
// "on-chain: engine not connected" unless serve.mjs --engine streams the full engine's events.
import * as KR from "../../supercomputer/engine/src/sources/kraken.js";
import * as HL from "../../supercomputer/engine/src/sources/hyperliquid.js";
import { Thresholds } from "../../supercomputer/engine/src/thresholds.js";
import { makeEvent, direction, short, fmt } from "../../supercomputer/engine/src/events.js";

export const ENGINE_THRESHOLDS = { quantile: 0.999, window: 20000, minSamples: 300, floorUsd: 50000 }; // engine/settings.json

export class WhaleDesk {
  constructor({ assets, thresholds = ENGINE_THRESHOLDS, keep = 200 } = {}) {
    this.assets = assets; // [{ key, ws, fut, hl }]
    this.T = new Thresholds(thresholds); this.events = []; this.keep = keep; this.prints = 0; this.biggest = null;
    this.seen = new Set(); this.tape = [];
    this.remote = false; // true while the online watcher streams: its events replace the page's own (no double count)
  }
  warm(state) { this.T.load(state || {}); }
  warmFromRest(key, usdList) { for (const u of usdList) this.T.add(key, u); }
  #asset(field, sym) { return this.assets.find((a) => a[field] === sym)?.key || null; }
  #push(e, key) {
    const k = `${e.source}|${e.raw?.id ?? ""}|${e.wallet ?? ""}|${e.side}|${e.ts}`;
    if (this.seen.has(k)) return null; this.seen.add(k); if (this.seen.size > 5000) this.seen = new Set([...this.seen].slice(-2500));
    e.cutUsd = this.T.cut(key);
    this.events.unshift(e); this.events.length = Math.min(this.keep, this.events.length);
    return e;
  }
  #consider(key, e, snapshot) {
    this.prints++;
    if (!this.biggest || e.sizeUsd > this.biggest.sizeUsd) this.biggest = e;
    if (!snapshot) { this.tape.unshift({ usd: e.sizeUsd, side: e.side }); if (this.tape.length > 40) this.tape.length = 40; } // every print, for the desk monitor
    const big = this.T.isBig(key, e.sizeUsd); // decided against the tape BEFORE this print joins it
    this.T.add(key, e.sizeUsd);
    return big && !snapshot && !this.remote ? this.#push(e, key) : null;
  }
  // Kraken WS v2 spot "trade" message or futures "trade"/"trade_snapshot" -> new whale events
  onKraken(msg) {
    const spot = KR.parseSpot(msg), fut = spot.length ? [] : KR.parseFutures(msg), out = [];
    for (const p of KR.mergePrints(spot.length ? spot : fut)) {
      const venue = p.venue, asset = venue === "kraken-spot" ? this.#asset("ws", p.market) : this.#asset("fut", p.market);
      if (!asset || p.kind === "termination" || p.kind === "block") continue;
      const e = makeEvent({ ts: p.ts, asset, side: p.side, sizeCoin: p.qty, sizeUsd: p.usd, price: p.price, source: venue, raw: { id: p.ids[0], kind: p.kind || "fill" } });
      const r = this.#consider(`${venue}:${asset}`, e, p.snapshot); if (r) out.push(r);
    }
    return out;
  }
  // Hyperliquid WS {"channel":"trades","data":[...]}: only the taker side is "a whale moved" (the maker was resting)
  onHyperliquid(msg) {
    if (!msg || msg.channel !== "trades" || !Array.isArray(msg.data)) return [];
    const out = [];
    for (const f of HL.walletFlows(msg.data)) {
      if (!f.taker) continue;
      const asset = this.#asset("hl", f.coin); if (!asset) continue;
      const e = makeEvent({ ts: f.time, asset, side: f.side, sizeCoin: f.sz, sizeUsd: f.usd, price: f.px, wallet: f.wallet, source: "hyperliquid", raw: { id: f.tids[0], hash: f.hashes[0] || null } });
      const r = this.#consider(`hyperliquid:${asset}`, e, false); if (r) out.push(r);
    }
    return out;
  }
  // From the full Node engine (serve.mjs --engine) or the online watcher (/stream): already normalized and judged big.
  onEngine(e) { return this.#push({ ...e, cutUsd: null, fromEngine: true }, `${e.source}:${e.asset}`); }

  // Net whale flow on an asset over the last windowMs: sum of sizeUsd * direction (buy +, sell -).
  flow(asset, nowMs, windowMs = 15 * 60e3) {
    let net = 0, n = 0;
    // streamed events can arrive slightly out of order, so every event is checked (no early break)
    for (const e of this.events) { if (nowMs - e.ts > windowMs || e.asset !== asset) continue; net += (e.sizeUsd || 0) * direction(e.side); n++; }
    return { net, n };
  }
}

const VENUE = { "kraken-spot": "Kraken", "kraken-futures": "Kraken Fut", hyperliquid: "Hyperliquid", bitcoin: "BTC chain", ethereum: "ETH chain", xrpl: "XRP Ledger" };
export function whaleLine(e, nowMs) {
  const verb = { buy: "BOUGHT", sell: "SOLD", deposit_to_exchange: "SENT TO EXCHANGE", withdraw_from_exchange: "WITHDREW", transfer: "MOVED" }[e.side];
  const who = e.nickname || (e.wallet ? short(e.wallet) : "taker");
  const size = e.sizeCoin != null ? `${+e.sizeCoin.toPrecision(3)} ${e.asset}` : e.asset;
  const s = Math.max(0, Math.round((nowMs - e.ts) / 1000));
  const age = s < 60 ? `${s}s ago` : s < 3600 ? `${Math.round(s / 60)}m ago` : `${Math.round(s / 3600)}h ago`;
  const sc = e.score && e.score[900], rec = sc && sc.n ? ` · ${Math.round(sc.hitRate * 100)}% right of ${sc.n} at 15m` : "";
  return `${VENUE[e.source] || e.source} ${who} ${verb} ${size} ($${fmt(e.sizeUsd || 0)}) · ${age}${rec}`;
}
export { fmt };
