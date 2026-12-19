// Executor interface (Alex, 2026-11-21): NO exchange API key. Execution, when it is built, is a visible cursor inside
// his own Chrome on the Kraken website: an extension that clicks Kraken's own buttons, and Esc stops it instantly.
// The whale engine never imports this file; it only reads public data and emits events. A future trading layer takes
// engine events + an executor, so another venue later is just another executor.
//
// An executor implements exactly these (all async; sizes in base coin, prices in USD):
//   balance()        -> { currency, total, available }            read from what the page shows
//   positions()      -> [{ symbol, side: "long"|"short", size, entry, upnl }]
//   placeOrder({ symbol, side: "buy"|"sell", size, type: "market"|"limit", price?, stop, target, clientId })
//                    -> { orderId|null, placed: bool }            stop and target are REQUIRED: no naked orders
//   cancel(orderId)  -> { ok }
//   closeAll()       -> { closed }
//   halt()           -> { halted: true }   the Esc kill switch: stops every action in flight, immediately
//   symbolFor(asset) -> the venue's symbol for an engine asset, or null when not listed
export const METHODS = ["balance", "positions", "placeOrder", "cancel", "closeAll", "halt", "symbolFor"];

export function assertExecutor(x) {
  const missing = METHODS.filter((m) => typeof x?.[m] !== "function");
  if (missing.length) throw new Error(`executor ${x?.name || "?"} is missing: ${missing.join(", ")}`);
  return x;
}

// Checks an order before any executor sees it. Pure: no network, no page.
export function validateOrder(o) {
  const errs = [];
  if (!o || !o.symbol) errs.push("symbol");
  if (!["buy", "sell"].includes(o?.side)) errs.push("side");
  if (!(o?.size > 0)) errs.push("size");
  if (!["market", "limit"].includes(o?.type)) errs.push("type");
  if (o?.type === "limit" && !(o.price > 0)) errs.push("price");
  if (!(o?.stop > 0)) errs.push("stop");
  if (!(o?.target > 0)) errs.push("target");
  const ref = o?.price || o?.refPrice;
  if (ref > 0 && o.stop > 0 && o.target > 0) {
    if (o.side === "buy" && !(o.stop < ref && o.target > ref)) errs.push("buy needs stop below and target above price");
    if (o.side === "sell" && !(o.stop > ref && o.target < ref)) errs.push("sell needs stop above and target below price");
  }
  return errs;
}
