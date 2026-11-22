// Parsers for the public market data the office reads. Pure. Shapes read live on 2026-11-21 (see STATUS.md):
//   REST  api.kraken.com/0/public/Ticker?pair=XBTUSD   {error:[], result:{XXBTZUSD:{c:[last,vol], o:open, ...}}}
//   WS v2 wss://ws.kraken.com/v2 ticker                 {channel:"ticker", type:"snapshot"|"update", data:[{symbol, last, change_pct, ...}]}
//   WS    wss://futures.kraken.com/ws/v1 ticker         {feed:"ticker", product_id:"PF_XAUUSD", last, open, change (percent), ...}
//   REST  api.kraken.com/0/public/OHLC?pair=..&interval {result:{<key>:[[time, o, h, l, c, vwap, volume, count]], last}}
//   REST  futures.kraken.com/api/charts/v1/trade/<sym>/<tf>?from&to   {candles:[{time(ms), open, high, low, close, volume}]}

// The markets on the ticker strip. `ws` = Kraken WS v2 symbol, `rest` = REST pair, `fut` = Kraken Futures product.
export const MARKETS = [
  { key: "BTC", label: "BTC", name: "BTC/USD", ws: "BTC/USD", rest: "XBTUSD", fut: "PF_XBTUSD", hl: "BTC" },
  { key: "ETH", label: "ETH", name: "ETH/USD", ws: "ETH/USD", rest: "ETHUSD", fut: "PF_ETHUSD", hl: "ETH" },
  { key: "SOL", label: "SOL", name: "SOL/USD", ws: "SOL/USD", rest: "SOLUSD", fut: "PF_SOLUSD", hl: "SOL" },
  { key: "XRP", label: "XRP", name: "XRP/USD", ws: "XRP/USD", rest: "XRPUSD", fut: "PF_XRPUSD", hl: "XRP" },
  { key: "GOLD", label: "GOLD", name: "GOLD (PF_XAUUSD)", ws: null, rest: null, fut: "PF_XAUUSD", hl: null },
  // Alex 2026-11-22 "all markets": every other coin the 5-minute model was tested on. Names read live from Kraken
  // AssetPairs (XDG = DOGE, XLTCZUSD = LTCUSD), Kraken futures instruments and Hyperliquid meta the same night.
  { key: "ADA", label: "ADA", name: "ADA/USD", ws: "ADA/USD", rest: "ADAUSD", fut: "PF_ADAUSD", hl: "ADA" },
  { key: "AVAX", label: "AVAX", name: "AVAX/USD", ws: "AVAX/USD", rest: "AVAXUSD", fut: "PF_AVAXUSD", hl: "AVAX" },
  { key: "DOGE", label: "DOGE", name: "DOGE/USD", ws: "DOGE/USD", rest: "XDGUSD", fut: "PF_DOGEUSD", hl: "DOGE" },
  { key: "LINK", label: "LINK", name: "LINK/USD", ws: "LINK/USD", rest: "LINKUSD", fut: "PF_LINKUSD", hl: "LINK" },
  { key: "LTC", label: "LTC", name: "LTC/USD", ws: "LTC/USD", rest: "LTCUSD", fut: "PF_LTCUSD", hl: "LTC" },
  { key: "SUI", label: "SUI", name: "SUI/USD", ws: "SUI/USD", rest: "SUIUSD", fut: "PF_SUIUSD", hl: "SUI" },
];
export const byKey = (k) => MARKETS.find((m) => m.key === k);
export const byWs = (s) => MARKETS.find((m) => m.ws === s);
export const byFut = (s) => MARKETS.find((m) => m.fut === s);

export function parseRestTicker(j) {
  if (!j || (j.error && j.error.length) || !j.result) return [];
  return Object.entries(j.result).map(([k, v]) => {
    const last = +v.c[0], open = +v.o;
    return { restKey: k, last, changePct: open > 0 ? ((last - open) / open) * 100 : null };
  }).filter((r) => r.last > 0);
}
// REST result keys are Kraken's own (XXBTZUSD, XETHZUSD, SOLUSD, XXRPZUSD): match by the pair's base/quote letters.
export function restKeyToMarket(k) {
  const s = /^X(.{3})Z(USD)$/.test(k) ? k.replace(/^X(.{3})Z(USD)$/, "$1$2") : k; // XXBTZUSD -> XBTUSD, XETHZUSD -> ETHUSD
  return MARKETS.find((m) => m.rest === s) || null;
}

export function parseWsTicker(msg) {
  if (!msg || msg.channel !== "ticker" || !Array.isArray(msg.data)) return [];
  return msg.data.filter((d) => +d.last > 0).map((d) => ({ ws: d.symbol, last: +d.last, changePct: Number.isFinite(+d.change_pct) ? +d.change_pct : null }));
}

export function parseFutTicker(msg) {
  if (!msg || msg.feed !== "ticker" || !(+msg.last > 0)) return null;
  const open = +msg.open, last = +msg.last;
  return { fut: msg.product_id, last, changePct: open > 0 ? ((last - open) / open) * 100 : Number.isFinite(+msg.change) ? +msg.change : null };
}

// OHLC rows -> closed candles {t(sec), o, h, l, c, v}. The last row is the bar still open: dropped.
export function parseOhlc(j) {
  if (!j || (j.error && j.error.length) || !j.result) return [];
  const rows = Object.entries(j.result).find(([k]) => k !== "last");
  if (!rows) return [];
  return rows[1].slice(0, -1).map((r) => ({ t: +r[0], o: +r[1], h: +r[2], l: +r[3], c: +r[4], v: +r[6] })).filter((b) => b.c > 0);
}
export function parseFutCandles(j, nowSec, tfSec) {
  return ((j && j.candles) || []).map((c) => ({ t: c.time / 1000, o: +c.open, h: +c.high, l: +c.low, c: +c.close, v: +c.volume }))
    .filter((b) => b.c > 0 && b.t + tfSec <= nowSec);
}

// 1m bars -> N-minute bars (aligned to N-minute boundaries; a bucket missing any minute, e.g. the first or last, is dropped).
export function resample(bars, n) {
  const out = []; let cur = null;
  for (const b of bars) {
    const k = Math.floor(b.t / (60 * n)) * 60 * n;
    if (!cur || cur.t !== k) { if (cur && cur.k === n) out.push(cur); cur = { t: k, o: b.o, h: b.h, l: b.l, c: b.c, v: b.v, k: 1 }; }
    else { cur.h = Math.max(cur.h, b.h); cur.l = Math.min(cur.l, b.l); cur.c = b.c; cur.v += b.v; cur.k++; }
  }
  if (cur && cur.k === n) out.push(cur);
  return out.map(({ k, ...b }) => b);
}

export function fmtPrice(p) {
  if (!(p > 0)) return "—";
  const d = p >= 1000 ? 1 : p >= 10 ? 2 : 4;
  return p.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
}
export function fmtUsd(x, sign = false) {
  const s = sign ? (x > 0 ? "+" : x < 0 ? "−" : "") : x < 0 ? "−" : "";
  return `${s}$${Math.abs(x).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}
export function ago(ms) {
  const s = Math.max(0, Math.round(ms / 1000));
  return s < 60 ? `${s}s ago` : s < 3600 ? `${Math.round(s / 60)}m ago` : `${Math.round(s / 3600)}h ago`;
}
// Athens time, always (AGENTS.md section 1)
export function athens(ms) {
  return new Date(ms).toLocaleTimeString("en-GB", { timeZone: "Europe/Athens", hour: "2-digit", minute: "2-digit" });
}

// ---- hot movers, found live (rule 36): every Kraken USD spot pair, liquid only, ranked by today's move ----
// AssetPairs {result:{<key>:{altname, wsname:"XBT/USD", quote:"ZUSD", base}}}; WS v2 uses "BTC/USD" (XBT->BTC, XDG->DOGE).
export const v2Name = (ws) => String(ws || "").replace(/^XBT\//, "BTC/").replace(/^XDG\//, "DOGE/");
export function parseAssetPairs(j) {
  const out = [];
  for (const [key, p] of Object.entries((j && j.result) || {})) {
    if (!p.wsname || !/\/USD$/.test(p.wsname) || /\.d$/.test(key)) continue;
    const ws = v2Name(p.wsname);
    out.push({ key: ws.split("/")[0], label: ws.split("/")[0], name: ws, ws, rest: p.altname, restKey: key, fut: null, hl: null, hot: true });
  }
  return out;
}
// Ticker (all pairs) -> per REST key {last, open, volUsd, rangePct, changePct}
export function parseAllTickers(j) {
  const out = {};
  for (const [k, v] of Object.entries((j && j.result) || {})) {
    const last = +v.c[0], open = +v.o, lo = +v.l[1], hi = +v.h[1], volUsd = +v.v[1] * +v.p[1];
    if (!(last > 0) || !(open > 0)) continue;
    out[k] = { last, open, volUsd, rangePct: lo > 0 ? ((hi - lo) / lo) * 100 : 0, changePct: ((last - open) / open) * 100 };
  }
  return out;
}
// Liquid (24h volume >= minVolUsd) and alive (24h range >= minRangePct: drops stablecoins and pegged pairs without a list),
// ranked by absolute move since today's open. The fixed daily markets are excluded.
export function hotMovers(pairs, tickers, { minVolUsd = 5e6, minRangePct = 1, n = 3, exclude = [] } = {}) {
  return pairs.filter((p) => !exclude.includes(p.key) && tickers[p.restKey])
    .map((p) => ({ ...p, t: tickers[p.restKey] }))
    .filter((p) => p.t.volUsd >= minVolUsd && p.t.rangePct >= minRangePct)
    .sort((a, b) => Math.abs(b.t.changePct) - Math.abs(a.t.changePct))
    .slice(0, n)
    .map(({ t, ...p }) => ({ ...p, last: t.last, changePct: t.changePct, volUsd: t.volUsd }));
}
