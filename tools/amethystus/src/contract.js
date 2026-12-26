// amethystus <-> supercomputer extension: the message contract (v1). Pure: no DOM, no network.
//
// Every message is an envelope { ns: "amethystus", v: 1, from: "page" | "ext", type, id, ts, payload }.
// Two transports carry the same envelopes (see link.js):
//   1. window.postMessage: a content script the extension injects on this page relays envelopes to and from the
//      extension (works without knowing the extension id).
//   2. chrome.runtime.connect(extensionId) from the page, when the extension lists this page's origin in
//      "externally_connectable" (developer.chrome.com/docs/extensions/develop/concepts/messaging: web pages use
//      runtime.sendMessage()/runtime.connect() to a specific extension; the extension listens with
//      runtime.onMessageExternal / onConnectExternal; an extension cannot message a page first, so the page holds the port).
//
// page -> ext   hello     { app, build }
//               state     { state: RUNNING|PAUSED|STOPPED, by: "page" }
//               decision  { id, market, side: buy|sell|none, size, stop, target, refPrice, why, ts }
//               fetch     { id, url }                      (relay a GET the page cannot make itself: CORS)
// ext -> page   hello     { app, build, cursor: "ready"|"not-built"|"halted" }
//               state     { state, by: "esc"|"widget"|"extension"|"page" }   (Esc on Kraken pauses the office too)
//               fill      { decisionId, orderId, market, side: buy|sell, size, price, fee, ts }
//               closed    { decisionId, market, pnl, fee, ts }                 (pnl = gross realized, USD)
//               account   { equity, dayStartBalance?, ts }        (read by the cursor from the Kraken page; else the office estimates)
//               fetched   { id, ok, status, body }
//               error     { message }
// Nothing the page shows as a trade or as profit comes from anywhere but ext "fill" / "closed" messages.
import { validateOrder } from "../../supercomputer/engine/src/executor/executor.js";

export const NS = "amethystus";
export const V = 1;
export const STATES = ["RUNNING", "PAUSED", "STOPPED"];
export const PAGE_TYPES = ["hello", "state", "decision", "fetch"];
export const EXT_TYPES = ["hello", "state", "fill", "closed", "account", "fetched", "error"];

let seq = 0;
export function envelope(from, type, payload = {}, { id, ts } = {}) {
  return { ns: NS, v: V, from, type, id: id || `${from}-${Date.now().toString(36)}-${(++seq).toString(36)}`, ts: ts ?? Date.now(), payload };
}

const isStr = (x) => typeof x === "string" && x.length > 0 && x.length < 2000;
const isNum = (x) => typeof x === "number" && Number.isFinite(x);
const pos = (x) => isNum(x) && x > 0;

// Returns [] when valid, else the list of problems. `from` is who must have sent it.
export function validate(msg, from) {
  const e = [];
  if (!msg || typeof msg !== "object") return ["not an object"];
  if (msg.ns !== NS) e.push("ns");
  if (msg.v !== V) e.push("version");
  if (msg.from !== from) e.push("from");
  const types = from === "page" ? PAGE_TYPES : EXT_TYPES;
  if (!types.includes(msg.type)) e.push(`type ${msg.type}`);
  if (!isStr(msg.id)) e.push("id");
  if (!isNum(msg.ts)) e.push("ts");
  const p = msg.payload;
  if (!p || typeof p !== "object") return e.concat("payload");
  if (e.length) return e;
  switch (msg.type) {
    case "hello":
      if (!isStr(p.app)) e.push("app");
      if (from === "ext" && !["ready", "not-built", "halted"].includes(p.cursor)) e.push("cursor");
      break;
    case "state":
      if (!STATES.includes(p.state)) e.push("state");
      break;
    case "decision":
      if (!isStr(p.id)) e.push("decision id");
      if (!isStr(p.market)) e.push("market");
      if (!["buy", "sell", "none"].includes(p.side)) e.push("side");
      if (!isStr(p.why)) e.push("why");
      if (p.side !== "none") {
        // an order the cursor may act on: same checks the engine's executor applies (stop and target required)
        for (const x of validateOrder({ symbol: p.market, side: p.side, size: p.size, type: "market", stop: p.stop, target: p.target, refPrice: p.refPrice })) e.push(x);
        if (!pos(p.refPrice)) e.push("refPrice");
      }
      break;
    case "fetch":
      if (!isStr(p.id)) e.push("fetch id");
      if (!isStr(p.url) || !/^https:\/\//.test(p.url)) e.push("url");
      break;
    case "fill":
      if (!isStr(p.decisionId)) e.push("decisionId");
      if (!isStr(p.orderId)) e.push("orderId");
      if (!isStr(p.market)) e.push("market");
      if (!["buy", "sell"].includes(p.side)) e.push("side");
      if (!pos(p.size)) e.push("size");
      if (!pos(p.price)) e.push("price");
      if (!(isNum(p.fee) && p.fee >= 0)) e.push("fee");
      if (!isNum(p.ts)) e.push("fill ts");
      break;
    case "closed":
      if (!isStr(p.decisionId)) e.push("decisionId");
      if (!isStr(p.market)) e.push("market");
      if (!isNum(p.pnl)) e.push("pnl");
      if (!(isNum(p.fee) && p.fee >= 0)) e.push("fee");
      break;
    case "account":
      if (!pos(p.equity)) e.push("equity");
      if (p.dayStartBalance != null && !pos(p.dayStartBalance)) e.push("dayStartBalance");
      break;
    case "fetched":
      if (!isStr(p.id)) e.push("fetch id");
      if (typeof p.ok !== "boolean") e.push("ok");
      break;
    case "error":
      if (!isStr(p.message)) e.push("message");
      break;
  }
  return e;
}

// ---- the ledger: built ONLY from ext fill / closed messages. Zeros until real ones arrive. ----
export function newLedger() { return { positions: {}, wins: 0, losses: 0, gross: 0, fees: 0, net: 0, fills: 0, seen: [] }; }

export function applyExt(ledger, msg) {
  if (!msg || (msg.type !== "fill" && msg.type !== "closed")) return ledger;
  if (ledger.seen.includes(msg.id)) return ledger; // the same envelope twice is counted once
  const L = { ...ledger, positions: { ...ledger.positions }, seen: ledger.seen.concat(msg.id).slice(-500) };
  const p = msg.payload;
  if (msg.type === "fill") {
    const pos0 = L.positions[p.decisionId] || { market: p.market, side: p.side, size: 0, fees: 0, open: true };
    L.positions[p.decisionId] = { ...pos0, size: pos0.size + p.size, price: p.price, fees: pos0.fees + p.fee, open: true };
    L.fees += p.fee; L.fills++;
  } else {
    const pos0 = L.positions[p.decisionId] || { market: p.market, fees: 0 };
    const posNet = p.pnl - pos0.fees - p.fee;
    L.positions[p.decisionId] = { ...pos0, open: false, pnl: p.pnl, net: posNet };
    L.gross += p.pnl; L.fees += p.fee;
    if (posNet > 0) L.wins++; else L.losses++;
  }
  L.net = L.gross - L.fees;
  return L;
}
export const openCount = (L) => Object.values(L.positions).filter((p) => p.open).length;
