// Whale eyes: pure parsers and aggregation for where big money sits and moves. No network here: the
// extension and the tests pass the JSON in. Every response shape was read live on 2026-11-21 (SOURCES.md).

// ---------- order books ----------
// Kraken spot /0/public/Depth: {error:[], result:{XXBTZUSD:{bids:[["price","vol",ts]], asks:[...]}}}
export function parseSpotDepth(j) {
  if (j.error && j.error.length) throw new Error(j.error.join(", "));
  const r = Object.values(j.result || {})[0]; if (!r) return { bids: [], asks: [] };
  const m = (a) => a.map((x) => [+x[0], +x[1]]);
  return sortBook({ bids: m(r.bids || []), asks: m(r.asks || []) });
}
// Kraken futures /derivatives/api/v3/orderbook: {result:"success", orderBook:{bids:[[price, qty]], asks:[...]}}
// The bids came back lowest first with junk at 0.01, so the book is sorted here, never trusted to be in order.
export function parseFutBook(j) {
  if (j.result && j.result !== "success") throw new Error(j.error || "futures book");
  const ob = j.orderBook || {};
  return sortBook({ bids: (ob.bids || []).map((x) => [+x[0], +x[1]]), asks: (ob.asks || []).map((x) => [+x[0], +x[1]]) });
}
function sortBook(b) {
  b.bids = b.bids.filter(([p, q]) => p > 0 && q > 0).sort((x, y) => y[0] - x[0]);
  b.asks = b.asks.filter(([p, q]) => p > 0 && q > 0).sort((x, y) => x[0] - y[0]);
  return b;
}
export const midOf = (b) => (b.bids.length && b.asks.length ? (b.bids[0][0] + b.asks[0][0]) / 2 : null);

// Walls: the book within ±rangePct of mid is grouped into buckets of bucketPct, sized in USD, and a bucket is a
// wall when it is at least minMult times the median bucket on the book. The biggest `top` per side survive.
// Several books (spot + perp) can be merged: sizes add up in the same price bucket.
export function walls(books, { mid, rangePct = 1.5, bucketPct = 0.05, top = 3, minMult = 3 } = {}) {
  books = [].concat(books);
  mid = mid || midOf(books[0]); if (!mid) return [];
  const step = mid * bucketPct / 100, lo = mid * (1 - rangePct / 100), hi = mid * (1 + rangePct / 100);
  const bins = { bid: new Map(), ask: new Map() };
  for (const b of books) for (const side of ["bid", "ask"]) for (const [p, q] of b[side + "s"]) {
    if (p < lo || p > hi) continue;
    if ((side === "bid" && p > mid) || (side === "ask" && p < mid)) continue;
    const k = Math.round(p / step); const x = bins[side].get(k) || { usd: 0, pq: 0, q: 0 };
    x.usd += p * q; x.pq += p * q; x.q += q; bins[side].set(k, x);
  }
  const all = [...bins.bid.values(), ...bins.ask.values()].map((x) => x.usd).sort((a, b) => a - b);
  if (!all.length) return [];
  const med = all[Math.floor(all.length / 2)] || 1, out = [];
  for (const side of ["bid", "ask"]) {
    const cand = [...bins[side].values()].map((x) => ({ side, price: x.pq / x.q, usd: x.usd, mult: x.usd / med }))
      .filter((w) => w.mult >= minMult).sort((a, b) => b.usd - a.usd).slice(0, top);
    out.push(...cand.map((w) => ({ ...w, distPct: (w.price / mid - 1) * 100 })));
  }
  return out.sort((a, b) => b.price - a.price);
}
// Nearest support (biggest bid wall below) and resistance (ask wall above) by distance.
export function nearest(ws, mid) {
  const bids = ws.filter((w) => w.side === "bid" && w.price < mid).sort((a, b) => b.price - a.price);
  const asks = ws.filter((w) => w.side === "ask" && w.price > mid).sort((a, b) => a.price - b.price);
  return { support: bids[0] || null, resistance: asks[0] || null };
}

// ---------- trades (taker side = who hit the book) ----------
// Kraken spot /0/public/Trades: result.<pair> = [["price","volume",time,"b|s","m|l","",id]]   b/s = taker buy/sell
export function parseSpotTrades(j, src = "Kraken spot") {
  if (j.error && j.error.length) throw new Error(j.error.join(", "));
  const rows = Object.entries(j.result || {}).find(([k]) => k !== "last"); if (!rows) return [];
  return rows[1].map((r) => ({ t: +r[2], px: +r[0], sz: +r[1], usd: +r[0] * +r[1], side: r[3] === "b" ? "buy" : "sell", src }));
}
// Kraken futures /derivatives/api/v3/history?symbol=PF_..: {history:[{time:"ISO", price, size, side:"buy|sell", type}]}
// side is the taker's side (docs.kraken.com/api-reference/market-data/get-trade-history).
export function parseFutTrades(j, src = "Kraken perp") {
  return (j.history || []).filter((h) => !h.type || h.type === "fill").map((h) => ({ t: Date.parse(h.time) / 1000, px: +h.price, sz: +h.size, usd: +h.price * +h.size, side: h.side === "buy" ? "buy" : "sell", src }));
}
// Hyperliquid info {type:"recentTrades", coin}: [{coin, side:"B"|"A", px, sz, time(ms), users:[buyer, seller]}]
// B = the taker bought (hit the ask), A = the taker sold.
export function parseHLTrades(rows, src = "Hyperliquid") {
  return (rows || []).map((r) => ({ t: r.time / 1000, px: +r.px, sz: +r.sz, usd: +r.px * +r.sz, side: r.side === "B" ? "buy" : "sell", src, users: r.users || [] }));
}
// Big prints: at least minUsd, newest first. When no fixed floor is given, the floor is found from the tape itself:
// the 99th percentile of trade size (never below floorUsd), so it adapts to each market.
export function bigTrades(trades, { minUsd, floorUsd = 50000, pct = 0.99, limit = 12 } = {}) {
  if (!trades.length) return [];
  const sizes = trades.map((x) => x.usd).sort((a, b) => a - b);
  const cut = minUsd || Math.max(floorUsd, sizes[Math.min(sizes.length - 1, Math.floor(sizes.length * pct))]);
  return trades.filter((x) => x.usd >= cut).sort((a, b) => b.t - a.t).slice(0, limit).map((x) => ({ ...x, cut }));
}
// Net taker flow (buy USD - sell USD) over the tape.
export function flow(trades, sinceSec = 0) {
  let buy = 0, sell = 0;
  for (const x of trades) if (x.t >= sinceSec) { if (x.side === "buy") buy += x.usd; else sell += x.usd; }
  return { buy, sell, net: buy - sell };
}

// ---------- Hyperliquid whales ----------
// stats-data.hyperliquid.xyz/Mainnet/leaderboard: {leaderboardRows:[{ethAddress, accountValue, windowPerformances:[["day",{pnl,roi,vlm}],...]}]}
// Candidates = biggest accounts plus the biggest monthly volume (the system/vault rows with huge values and no
// positions drop out later, when their live clearinghouse state shows nothing open).
export function whaleCandidates(lb, { byValue = 120, byVolume = 80 } = {}) {
  const rows = lb.leaderboardRows || [];
  const w = (r, k) => { const x = (r.windowPerformances || []).find((p) => p[0] === k); return x ? x[1] : {}; };
  const a = [...rows].sort((x, y) => +y.accountValue - +x.accountValue).slice(0, byValue);
  const b = [...rows].sort((x, y) => +(w(y, "month").vlm || 0) - +(w(x, "month").vlm || 0)).slice(0, byVolume);
  return [...new Set([...a, ...b].map((r) => String(r.ethAddress).toLowerCase()))];
}
// clearinghouseState: {marginSummary:{accountValue,totalNtlPos}, assetPositions:[{position:{coin, szi, entryPx, positionValue, liquidationPx, leverage:{value}}}]}
export function positionsOf(addr, st) {
  return ((st && st.assetPositions) || []).map((p) => p.position).filter(Boolean).map((p) => ({
    addr, coin: p.coin, side: +p.szi > 0 ? "long" : "short", szi: +p.szi, entry: +p.entryPx, usd: Math.abs(+p.positionValue),
    liq: p.liquidationPx != null ? +p.liquidationPx : null, lev: p.leverage ? +p.leverage.value : null, upnl: +p.unrealizedPnl || 0 }));
}
// Per coin: long vs short USD, size-weighted average entry of each side, and liquidation clusters near the price.
export function aggregate(positions, coin, price, { rangePct = 12, binPct = 0.5, top = 4 } = {}) {
  const ps = positions.filter((p) => p.coin === coin && p.usd > 0);
  const side = (s) => { const x = ps.filter((p) => p.side === s), usd = x.reduce((a, p) => a + p.usd, 0);
    return { usd, n: x.length, entry: usd ? x.reduce((a, p) => a + p.entry * p.usd, 0) / usd : null }; };
  const L = side("long"), S = side("short");
  return { coin, long: L, short: S, total: L.usd + S.usd, longShare: L.usd + S.usd ? L.usd / (L.usd + S.usd) : null,
    clusters: price ? liqClusters(ps, price, { rangePct, binPct, top }) : [], whales: new Set(ps.map((p) => p.addr)).size,
    biggest: [...ps].sort((a, b) => b.usd - a.usd).slice(0, 5) };
}
// Liquidation magnets: liquidation prices within ±rangePct of now, grouped in bins of binPct; the heaviest bins win.
// Absurd prices (cross accounts with deep collateral can show 20,000,000 for a BTC short) fall outside the range.
export function liqClusters(ps, price, { rangePct = 12, binPct = 0.5, top = 4 } = {}) {
  const step = price * binPct / 100, bins = new Map();
  for (const p of ps) {
    if (!(p.liq > 0) || Math.abs(p.liq / price - 1) * 100 > rangePct) continue;
    const k = Math.round(p.liq / step), x = bins.get(k) || { usd: 0, pu: 0, long: 0, short: 0, n: 0 };
    x.usd += p.usd; x.pu += p.liq * p.usd; x[p.side] += p.usd; x.n++; bins.set(k, x);
  }
  return [...bins.values()].map((x) => ({ price: x.pu / x.usd, usd: x.usd, n: x.n, side: x.long >= x.short ? "long" : "short", distPct: (x.pu / x.usd / price - 1) * 100 }))
    .sort((a, b) => b.usd - a.usd).slice(0, top);
}
// Which Hyperliquid coin tracks a Kraken base: the main perp list, else a HIP-3 dex market (gold = xyz:GOLD,
// 3,562.6 vs Kraken PF_XAUUSD 3,563 read 2026-11-21). Both lists are passed in live.
export function hlCoinFor(base, mainNames, dexNames = []) {
  const b = String(base).toUpperCase(), alt = b === "XAU" ? "GOLD" : b;
  if (mainNames.includes(b)) return { coin: b, dex: "" };
  const d = dexNames.find((n) => n.split(":")[1] === alt); if (d) return { coin: d, dex: d.split(":")[0] };
  return null;
}

// ---------- on-chain ----------
// mempool.space /api/v1/block/<hash>/summary: [{txid, fee, vsize, value(sats out), rate, flags}]  (value includes change)
export function bigBtcTx(summary, { minBtc = 100, time, height } = {}) {
  return (summary || []).filter((x) => x.value / 1e8 >= minBtc).map((x) => ({ chain: "BTC", id: x.txid, amount: x.value / 1e8, t: time, height, src: "mempool.space" }))
    .sort((a, b) => b.amount - a.amount);
}
// XRPL `ledger` with transactions+expand: ledger.transactions[] = Payment {Account, Destination, Amount: "drops" | {currency,...}, metaData:{delivered_amount, TransactionResult}}
export function bigXrpPayments(ledger, { minXrp = 1e6, names = {} } = {}) {
  const L = ledger && (ledger.ledger || ledger), t = L && L.close_time_iso ? Date.parse(L.close_time_iso) / 1000 : null, out = [];
  for (const tx0 of (L && L.transactions) || []) {
    const tx = tx0.tx_json || tx0, meta = tx0.metaData || tx0.meta || {};
    if (tx.TransactionType !== "Payment" || meta.TransactionResult !== "tesSUCCESS") continue;
    const amt = meta.delivered_amount ?? tx.DeliverMax ?? tx.Amount; if (typeof amt !== "string") continue; // XRP only, drops
    const xrp = +amt / 1e6; if (xrp < minXrp || tx.Account === tx.Destination) continue;
    out.push({ chain: "XRP", id: tx0.hash || tx.hash, amount: xrp, from: tx.Account, to: tx.Destination, fromName: names[tx.Account] || null, toName: names[tx.Destination] || null, t, src: "XRPL" });
  }
  return out;
}
// xrpscan /api/v1/names/well-known: [{name, desc, account, domain, verified}] -> {account: name}
export const xrpNames = (rows) => Object.fromEntries((rows || []).filter((r) => r.account && r.name).map((r) => [r.account, r.name]));
// eth_getBlockByNumber(n, true): {timestamp:"0x..", number, transactions:[{hash, from, to, value:"0x wei"}]}
export function bigEthTx(block, { minEth = 500, names = {} } = {}) {
  if (!block) return [];
  const t = parseInt(block.timestamp, 16), out = [];
  for (const x of block.transactions || []) {
    const eth = Number(BigInt(x.value || "0x0") / 10n ** 14n) / 1e4; if (eth < minEth) continue;
    const f = (x.from || "").toLowerCase(), to = (x.to || "").toLowerCase();
    out.push({ chain: "ETH", id: x.hash, amount: eth, from: f, to, fromName: names[f] || null, toName: names[to] || null, t, src: "Ethereum RPC" });
  }
  return out;
}
// brianleect/etherscan-labels combinedAllLabels.json: {addr:{name, labels:[...]}} -> exchanges only
const EXCH = /^(binance|coinbase|kraken|okx|okex|bitfinex|huobi|htx|kucoin|gemini|bybit|crypto-com|bitstamp|upbit|gate-io|bithumb|bitget|mexc|poloniex|bittrex)/;
export function ethExchangeNames(all) {
  const out = {};
  for (const [a, v] of Object.entries(all || {})) if ((v.labels || []).some((l) => EXCH.test(l)) && v.name) out[a.toLowerCase()] = v.name;
  return out;
}
// What a transfer means for the price, as information only: coins into an exchange can be sold there,
// coins out of an exchange are usually going to storage.
export function flowKind(m) {
  if (m.toName && !m.fromName) return "to exchange";
  if (m.fromName && !m.toName) return "from exchange";
  if (m.fromName && m.toName) return m.fromName === m.toName ? "internal" : "exchange to exchange";
  return "wallet to wallet";
}

// ---------- reaction test (used by the measuring script and the tests) ----------
// For each wall seen at time t, did price come within touchPct of it later, and after touching, did it bounce away by
// movePct (held) before breaking through by movePct (broke)? Control: the same test on a level at the same distance
// on the other side of mid, which no wall marks.
export function reactions(snaps, { touchPct = 0.03, movePct = 0.15, horizonSec = 1800 } = {}) {
  const res = { wall: { held: 0, broke: 0, open: 0, touched: 0, n: 0 }, ctrl: { held: 0, broke: 0, open: 0, touched: 0, n: 0 } };
  for (let i = 0; i < snaps.length; i++) {
    const s = snaps[i];
    for (const w of s.walls) {
      for (const [kind, level, sideUp] of [["wall", w.price, w.side === "bid"], ["ctrl", 2 * s.mid - w.price, w.side !== "bid"]]) {
        const r = res[kind]; r.n++;
        let touched = false, outcome = null;
        for (let j = i + 1; j < snaps.length && snaps[j].t - s.t <= horizonSec; j++) {
          const p = snaps[j].mid, d = (p / level - 1) * 100;
          if (!touched) { if (Math.abs(d) <= touchPct || (sideUp ? d < 0 : d > 0)) touched = true; else continue; }
          // support (sideUp): held when price is back above by movePct, broke when below by movePct
          if (sideUp ? d >= movePct : d <= -movePct) { outcome = "held"; break; }
          if (sideUp ? d <= -movePct : d >= movePct) { outcome = "broke"; break; }
        }
        if (touched) { r.touched++; if (outcome) r[outcome]++; else r.open++; }
      }
    }
  }
  return res;
}
