// ΑΠΟΛΛΩΝ
// Pure text parsers for what Kraken Pro shows. No DOM here, so every one is unit-tested.
// Shapes come from the REAL pro.kraken.com order form (opened signed out, 2026-11-21, see STATUS.md and proof/):
//   tabs   [data-testid=buy-tab] "Buy" | "Long", [data-testid=sell-tab] "Sell" | "Short" (aria-selected="true" = active)
//   type   [data-testid=market-order-tab] / [data-testid=limit-order-tab]
//   qty    label[data-testid=quantity-label] "Quantity BTC" | "Quantity CONT." , input[data-testid=quantity-input] name=volume
//   TP/SL  label[aria-label="TP/SL"] > input[type=checkbox]; inputs name=attachedOrders.0.price "Take profit at",
//          attachedOrders.1.price "Stop loss at"; "Estimated P&L:" <span>+$a</span>/<span>-$b</span>
//   submit signed out: <a> "Sign up to trade". Signed in on Prop (Alex's screen): "Long (buy) GOLD" / "Short (sell) GOLD".

// "1,200" "$1,200.50" "-$14.80" "−$14.80" "≈ 0.0198 BTC" "+$1.03" "(5.20)" -> number | null
export function num(s) {
  if (s == null) return null;
  if (typeof s === "number") return Number.isFinite(s) ? s : null;
  let t = String(s).replace(/[−‒–—]/g, "-").replace(/\s+/g, " ").trim();
  if (!t || t === "-" || /^n\/?a$/i.test(t)) return null;
  const paren = /^\(.*\)$/.test(t);
  const m = t.match(/([+-])?\s*\$?\s*([+-])?\s*(\d[\d,]*(?:\.\d+)?|\.\d+)\s*([kKmM])?/);
  if (!m) return null;
  let v = parseFloat(m[3].replace(/,/g, ""));
  if (m[4]) v *= /k/i.test(m[4]) ? 1e3 : 1e6;
  if (m[1] === "-" || m[2] === "-" || paren) v = -v;
  return Number.isFinite(v) ? v : null;
}

// "Quantity BTC" -> "BTC", "Quantity CONT." -> "CONT", "Quantity USD" -> "USD", "Quantity" -> null
export function qtyUnit(label) {
  const m = String(label || "").match(/quantity\s*\(?\s*([A-Za-z]{2,6})\.?\)?/i);
  return m ? m[1].toUpperCase() : null;
}

// Tab or button text -> "buy" | "sell" | null.   Buy / Long / "Long (buy) GOLD" -> buy.
export function sideOf(text) {
  const t = String(text || "").toLowerCase();
  if (/\b(long|buy)\b/.test(t) && !/\b(short|sell)\b/.test(t.replace(/\(buy\)/, ""))) return "buy";
  if (/\b(short|sell)\b/.test(t)) return "sell";
  return null;
}

// The submit button: "Long (buy) GOLD" | "Short (sell) GOLD" | "Buy BTC" | "Sell BTC" | "Sign up to trade" | "Log in"
export function parseSubmit(text) {
  const t = String(text || "").replace(/\s+/g, " ").trim();
  if (!t || /sign ?up|log ?in|sign ?in|deposit|withdraw|transfer|verify/i.test(t)) return { side: null, base: null, text: t, trade: false };
  let m = t.match(/^(long|short)\s*\((buy|sell)\)\s*([A-Za-z0-9]{2,12})?/i);
  if (m) return { side: m[2].toLowerCase(), base: m[3] ? m[3].toUpperCase() : null, text: t, trade: true };
  m = t.match(/^(buy|sell|long|short)\s+([A-Za-z0-9]{2,12})\b/i);
  if (m) return { side: sideOf(m[1]), base: m[2].toUpperCase(), text: t, trade: true };
  m = t.match(/^(buy|sell|long|short)$/i);
  if (m) return { side: sideOf(m[1]), base: null, text: t, trade: true };
  return { side: null, base: null, text: t, trade: false };
}

// "Estimated P&L: +$1.03 / -$0.97", or spans ["+$1.03","/","-$0.97"], or a Prop "Loss $14.20" line.
// Returns { profit, loss } where loss is a positive USD amount (what the stop costs), or nulls.
export function parsePnl(x) {
  const parts = Array.isArray(x) ? x.map(String) : String(x || "").split("/");
  const vals = parts.map((p) => p.trim()).filter((p) => p && p !== "/").map(num).filter((v) => v != null);
  if (vals.length >= 2) return { profit: Math.abs(vals[0]), loss: Math.abs(vals[1]) };
  return { profit: null, loss: null };
}
export function parseLossLine(text) {
  const m = String(text || "").replace(/[−]/g, "-").match(/(?<!stop\s?)\b(?:est\.?\s*)?loss\b:?\s*(-?\s*\$\s*-?[\d,]+(?:\.\d+)?)/i);
  if (m) return Math.abs(num(m[1]));
  // Prop: "Loss -0.01 % -0.70 USD"
  const p = String(text || "").replace(/[−]/g, "-").match(/\bloss\b\s*-?\s*[\d.]+\s*%\s*(-?\s*[\d,]+(?:\.\d+)?)\s*usd/i);
  return p ? Math.abs(num(p[1])) : null;
}

// "GOLD 5x" | "10x" -> 5 | 10
export function parseLeverage(text) {
  const m = String(text || "").match(/(\d+(?:\.\d+)?)\s*x\b/i);
  const v = m ? parseFloat(m[1]) : null;
  return v && v >= 1 && v <= 100 ? v : null;
}

// Page URL -> where we are. Only these two trade pages are ever acted on; everything else is "other".
//   /app/trade/btc-usd                    spot (Kraken Pro)
//   /prop/account/<id>/trade/gold-usd     Kraken Prop (Alex's eval account)
export function pageOf(pathname) {
  const p = String(pathname || "");
  let m = p.match(/^\/prop\/account\/([^/]+)\/trade\/([a-z0-9]+)-([a-z0-9]+)\/?$/i);
  if (m) return { kind: "prop", account: m[1], slug: `${m[2]}-${m[3]}`.toLowerCase(), base: m[2].toUpperCase(), quote: m[3].toUpperCase() };
  m = p.match(/^\/app\/trade\/([a-z0-9]+)-([a-z0-9]+)\/?$/i);
  if (m) return { kind: "spot", account: null, slug: `${m[1]}-${m[2]}`.toLowerCase(), base: m[1].toUpperCase(), quote: m[2].toUpperCase() };
  return { kind: "other", account: null, slug: null, base: null, quote: null };
}
// Same kind of page, other market (the cursor never leaves the trade pages).
export function pathFor(page, slug) {
  if (page.kind === "prop") return `/prop/account/${page.account}/trade/${slug}`;
  if (page.kind === "spot") return `/app/trade/${slug}`;
  return null;
}

// The office's market names ("BTC/USD", "GOLD (PF_XAUUSD)", "SOL/USD") -> the base Kraken's page uses.
const ALIAS = { XBT: "BTC", XAU: "GOLD", PAXG: "PAXG" };
export function baseOfMarket(market) {
  const s = String(market || "").toUpperCase().trim();
  if (/^GOLD\b/.test(s) || /XAU/.test(s)) return "GOLD";
  const m = s.match(/^([A-Z0-9]{2,12})\s*[/-]\s*([A-Z]{3,4})/) || s.match(/^([A-Z0-9]{2,12})\b/);
  if (!m) return null;
  return ALIAS[m[1]] || m[1];
}
export const slugForMarket = (market) => { const b = baseOfMarket(market); return b ? `${b.toLowerCase()}-usd` : null; };

// Positions table: rows of cell texts, first row = headers. Header names are matched loosely so a renamed column
// ("Unrealized P&L", "UP&L", "uPnL") still reads; a table without a market and size column returns [].
export function parsePositions(rows) {
  if (!Array.isArray(rows) || rows.length < 1) return [];
  const H = rows[0].map((h) => String(h || "").toLowerCase().replace(/\s+/g, " ").trim());
  const col = (...res) => H.findIndex((h) => res.some((re) => re.test(h)));
  const iMkt = col(/^(market|symbol|contract|pair|instrument)/);
  const iSide = col(/^side|direction/);
  const iSize = col(/^(size|quantity|qty|amount|position)/);
  const iEntry = col(/entry|avg|average|open price/);
  const iUpnl = col(/^up&?l|unreali[sz]ed|upnl|^p&l|^pnl/);
  if (iMkt < 0 || iSize < 0) return [];
  const out = [];
  for (const r of rows.slice(1)) {
    const mk = String(r[iMkt] || "").trim(); if (!mk) continue;
    const sizeRaw = num(r[iSize]); if (sizeRaw == null || sizeRaw === 0) continue;
    let side = iSide >= 0 ? sideOf(r[iSide]) : null;
    if (!side) side = sizeRaw < 0 ? "sell" : "buy";
    out.push({ symbol: mk, base: baseOfMarket(mk.replace(/\s*perp(etual)?\b/i, "")), side: side === "buy" ? "long" : "short",
      size: Math.abs(sizeRaw), entry: iEntry >= 0 ? num(r[iEntry]) : null, upnl: iUpnl >= 0 ? num(r[iUpnl]) : null });
  }
  return out;
}

// Anything the cursor must never press, whatever the order says.
export const FORBIDDEN = /withdraw|transfer|deposit|settings|security|api key|password|log ?out|sign ?out|funding|earn|stake|convert/i;
export const isForbidden = (text, href = "") => FORBIDDEN.test(String(text || "")) || /withdraw|transfer|deposit|settings|security|funding/i.test(String(href || ""));

export const fmtUsd = (v, sign = false) => (v == null || !Number.isFinite(v) ? "—" : `${sign ? (v >= 0 ? "+" : "−") : v < 0 ? "−" : ""}$${Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`);
export const fmtNum = (v, d = 4) => (v == null ? "—" : (+v).toLocaleString("en-US", { maximumFractionDigits: d }));
