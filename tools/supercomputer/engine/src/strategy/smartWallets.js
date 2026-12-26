// Smart-wallet following on Hyperliquid (Alex 2026-11-22: "find the smartest money and lock onto it").
// One extractor for the backtest (bin/backtest-smart-wallets.mjs) and the live call (decide), so both read fills the same way.
// Fill fields, from real userFillsByTime responses (2026-11-22): coin, px, sz, side "B"|"A", time (ms), startPosition (signed
// size BEFORE the fill), dir ("Open Long", "Close Short", "Long > Short", ...), closedPnl, fee, oid, crossed. Spot coins are "@n".
// A POSITION OPEN = a fill that takes the wallet's position on a coin from 0 to non-zero, or flips its sign. Its exit = the first
// later fill that brings it back to 0 or flips it. Entry size = USD of the fills in the open direction from the open until
// the copy fills (time + delay), so it is known when we act.
export const COIN_MARKET = { BTC: "BTC", ETH: "ETH", SOL: "SOL", XRP: "XRP", ADA: "ADA", AVAX: "AVAX", DOGE: "DOGE", LINK: "LINK", LTC: "LTC", SUI: "SUI", "xyz:GOLD": "GOLD", PAXG: "GOLD" };
const EPS = 1e-9;

// fills: one wallet's fills (any coins, any order). Normalized input: {coin, px, sz, side, t (ms) | time, sp | startPosition, pnl | closedPnl, fee}
export function positionEvents(fills, delaySec = 60) {
  const norm = fills.map((f) => ({ coin: f.coin, px: +f.px, sz: +f.sz, buy: f.side === "B", t: +(f.t ?? f.time), sp: +(f.sp ?? f.startPosition), pnl: +(f.pnl ?? f.closedPnl ?? 0), fee: +(f.fee ?? 0) }))
    .filter((f) => COIN_MARKET[f.coin]).sort((a, b) => a.t - b.t);
  const by = new Map(); for (const f of norm) { if (!by.has(f.coin)) by.set(f.coin, []); by.get(f.coin).push(f); }
  const out = [];
  for (const [coin, fs] of by) {
    let open = null;
    for (let i = 0; i < fs.length; i++) {
      const f = fs[i], after = f.sp + (f.buy ? f.sz : -f.sz), tol = Math.max(EPS, 1e-6 * f.sz);
      const s0 = Math.abs(f.sp) <= tol ? 0 : Math.sign(f.sp), s1 = Math.abs(after) <= tol ? 0 : Math.sign(after);
      if (open) { open.ownPnl += f.pnl - f.fee; if (s1 !== open.dir) { open.exitT = f.t / 1000; out.push(open); open = null; } }
      if (s1 !== 0 && s1 !== s0) {
        const t = f.t / 1000; let usd = 0;
        for (let k = i; k < fs.length && fs[k].t / 1000 <= t + delaySec; k++) if ((fs[k].buy ? 1 : -1) === s1) usd += fs[k].px * fs[k].sz;
        open = { coin, market: COIN_MARKET[coin], t, dir: s1, px: f.px, kind: s0 === 0 ? "open" : "flip", usdIn: usd, ownPnl: s0 === 0 ? -f.fee : 0, exitT: null }; // a flip's fee was booked on the closed side
      }
    }
    if (open) out.push(open); // still open at the end of the data: exitT null
  }
  return out.sort((a, b) => a.t - b.t);
}

// Consensus: events (with .wallet) -> the events where at least k-1 OTHER wallets opened the same side on the same market
// within the previous windowMin minutes. One signal per market+side per window.
export function consensus(events, k = 2, windowMin = 60) {
  if (k <= 1) return events;
  const s = [...events].sort((a, b) => a.t - b.t), out = [], last = new Map();
  for (let i = 0; i < s.length; i++) {
    const e = s[i], w = new Set([e.wallet]);
    for (let j = i - 1; j >= 0 && s[j].t >= e.t - windowMin * 60; j--) if (s[j].market === e.market && s[j].dir === e.dir) w.add(s[j].wallet);
    const key = `${e.market}|${e.dir}`;
    if (w.size >= k && !(last.get(key) > e.t - windowMin * 60)) { last.set(key, e.t); out.push({ ...e, wallets: [...w] }); }
  }
  return out;
}

// ---------- the CHIEF's call ----------
// choice = state/smart-wallets.json {variant:{delaySec, exit:{stopAtr, rr, maxHoldMin}|"mirror", minUsd, k, windowMin, dir:+1|-1},
//   wallets:[{address, oos:{trades, winRate}}], pooledOutOfSample:{winRate}} or {variant:null, reason}.
// state = {fills: {address: [recent fills of that wallet, raw API shape]}, nowSec, markets?: [markets allowed]}.
// Returns {action:"enter", side, market, confidence, wallets, reason, delaySec, exit} | {action:"wait"|"stand-aside", reason}.
export function decide(state, choice = { variant: null }) {
  if (!choice || !choice.variant) return { action: "stand-aside", reason: choice?.reason || "no smart-wallet rule survived out of sample after fees" };
  const v = choice.variant, now = state.nowSec ?? Date.now() / 1000, info = new Map((choice.wallets || []).map((w) => [w.address.toLowerCase(), w]));
  const ev = [];
  for (const [a, fills] of Object.entries(state.fills || {})) {
    if (!info.has(a.toLowerCase())) continue;
    for (const e of positionEvents(fills, v.delaySec)) ev.push({ ...e, wallet: a.toLowerCase() });
  }
  const live = consensus(ev.filter((e) => e.usdIn >= (v.minUsd || 0)), v.k || 1, v.windowMin || 60)
    .filter((e) => e.t + v.delaySec <= now && now - (e.t + v.delaySec) < 120 && (!state.markets || state.markets.includes(e.market)) && e.exitT == null);
  if (!live.length) return { action: "wait", reason: `no tracked wallet opened in the last ${Math.round((v.delaySec + 120) / 60)} min` };
  const e = live[live.length - 1], dir = e.dir * (v.dir || 1), ws = e.wallets || [e.wallet];
  const wr = ws.map((a) => info.get(a)?.oos).filter((o) => o && o.trades >= 5).map((o) => o.winRate);
  const confidence = +(wr.length ? wr.reduce((x, y) => x + y, 0) / wr.length : choice.pooledOutOfSample?.winRate ?? 0.5).toFixed(3);
  return { action: "enter", side: dir > 0 ? "buy" : "sell", market: e.market, confidence, wallets: ws, delaySec: v.delaySec, exit: v.exit, openedAt: e.t,
    reason: `${ws.length > 1 ? `${ws.length} smart wallets` : "smart wallet " + ws[0].slice(0, 8)} opened ${e.dir > 0 ? "long" : "short"} ${e.market} ($${Math.round(e.usdIn / 1e3)}K)${v.dir < 0 ? " · we fade it" : ""}` };
}
