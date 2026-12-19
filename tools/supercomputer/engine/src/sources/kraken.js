// Kraken public trades: no identity, but real-time prints on exactly Alex's markets. Shapes read live 2026-11-21:
//   spot v2  wss://ws.kraken.com/v2  {"channel":"trade","type":"update"|"snapshot","data":[{symbol, side, price, qty, ord_type, trade_id, timestamp(ISO)}]}
//            side = "The side of the taker order" (docs.kraken.com/api/docs/websocket-v2/trade)
//   futures  wss://futures.kraken.com/ws/v1  {"feed":"trade", product_id, uid, side, type:"fill"|"liquidation"|"termination"|"block", time(ms), qty, price}
//            and {"feed":"trade_snapshot", product_id, trades:[...]}; side = "the taker side" (docs.kraken.com/api/docs/futures-api/websocket/trade)
export const SPOT_WS = "wss://ws.kraken.com/v2";
export const FUT_WS = "wss://futures.kraken.com/ws/v1";

export function parseSpot(msg) {
  if (!msg || msg.channel !== "trade" || !Array.isArray(msg.data)) return [];
  return msg.data.map((t) => ({ market: t.symbol, venue: "kraken-spot", side: t.side === "buy" ? "buy" : "sell", price: +t.price, qty: +t.qty,
    usd: +t.price * +t.qty, ts: Date.parse(t.timestamp), id: t.trade_id, ordType: t.ord_type, snapshot: msg.type === "snapshot" }))
    .filter((t) => t.price > 0 && t.qty > 0 && Number.isFinite(t.ts));
}
export function parseFutures(msg) {
  const rows = msg && msg.feed === "trade" ? [msg] : msg && msg.feed === "trade_snapshot" ? (msg.trades || []) : [];
  return rows.map((t) => ({ market: t.product_id, venue: "kraken-futures", side: t.side === "buy" ? "buy" : "sell", price: +t.price, qty: +t.qty,
    usd: +t.price * +t.qty, ts: +t.time, id: t.uid, kind: t.type || "fill", snapshot: msg.feed === "trade_snapshot" }))
    .filter((t) => t.price > 0 && t.qty > 0 && Number.isFinite(t.ts));
}
// Several prints in the same millisecond on the same side are one taker order walking the book: merge them.
export function mergePrints(prints) {
  const m = new Map();
  for (const p of prints) {
    const k = `${p.market}|${p.ts}|${p.side}`;
    const x = m.get(k);
    if (!x) m.set(k, { ...p, ids: [p.id], parts: 1 });
    else { x.qty += p.qty; x.usd += p.usd; x.price = x.usd / x.qty; x.ids.push(p.id); x.parts++; if (p.kind === "liquidation") x.kind = "liquidation"; }
  }
  return [...m.values()];
}
export const spotSubscribe = (symbols, snapshot = true) => ({ method: "subscribe", params: { channel: "trade", symbol: symbols, snapshot } });
export const futSubscribe = (ids) => ({ event: "subscribe", feed: "trade", product_ids: ids });
