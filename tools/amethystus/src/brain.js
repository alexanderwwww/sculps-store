// What each desk says, and what the CHIEF decides. Pure functions over real inputs; nothing here invents a number.
import { fmtPrice, fmtUsd } from "./data.js";
import { fmt } from "../../supercomputer/engine/src/events.js";

// Alex's hard limits (amethystus SKILL.md, 2026-11-21). Kraken Prop $5K Advanced: daily loss $150 from the balance at
// 00:30 UTC, static max drawdown $150 (equity never touches $4,850), fees 0.04% a side. Office buffer: risk per trade
// $10-15 incl. fees, stop for the day at -$50, never open a trade whose stop could push equity below $4,880.
// All are settings (rule 36); the Limits dialog clamps riskUsd to 10..25 and never lets a floor go under Kraken's.
export const DEFAULT_LIMITS = {
  startBalance: 5000, dayStartBalance: 5000,
  propDailyLossUsd: 150, propFloor: 4850,
  // Alex 2026-11-22: "risk max 25 dollars, positions max out leverage or 80 percent, 2-3 trades per day, btc sol gold"
  riskUsd: 25, riskMinUsd: 10, riskMaxUsd: 25, dayStopUsd: 75, officeFloor: 4880, maxTradesDay: 3, posPct: 80, trade: "all", // Alex 2026-11-22 later: "all market can be traded"
  feePerSide: 0.0004, stopAtr: 1.5, rewardRisk: 2, maxOpen: 5, // Alex 2026-11-22: "you can open many positions at once"; 5 x $25 stays under Kraken's $150 daily loss
  lev: { BTC: 10, ETH: 5, GOLD: 5, other: 2 },
};
export function clampLimits(l) {
  // v2 = Alex's 2026-11-22 numbers: limits saved before them take the new risk, day stop, trades/day, size and markets
  const old = !(l && l.v === 2) ? { riskUsd: DEFAULT_LIMITS.riskUsd, dayStopUsd: DEFAULT_LIMITS.dayStopUsd, maxTradesDay: DEFAULT_LIMITS.maxTradesDay, posPct: DEFAULT_LIMITS.posPct, trade: DEFAULT_LIMITS.trade, maxOpen: DEFAULT_LIMITS.maxOpen } : {};
  const L = { ...DEFAULT_LIMITS, ...l, ...old, v: 2, riskMaxUsd: DEFAULT_LIMITS.riskMaxUsd, riskMinUsd: DEFAULT_LIMITS.riskMinUsd, lev: { ...DEFAULT_LIMITS.lev, ...(l && l.lev) } };
  if (Array.isArray(L.trade) && L.trade.join() === "BTC,SOL,GOLD") L.trade = "all";
  if (!(L.maxOpen > 1)) L.maxOpen = DEFAULT_LIMITS.maxOpen; // limits saved with one-at-a-time // that list lived one hour; Alex then said all markets
  L.riskUsd = Math.min(L.riskMaxUsd, Math.max(L.riskMinUsd, +L.riskUsd || L.riskMinUsd));
  L.officeFloor = Math.max(L.propFloor, +L.officeFloor || DEFAULT_LIMITS.officeFloor);
  L.dayStopUsd = Math.min(L.propDailyLossUsd, Math.max(1, +L.dayStopUsd || DEFAULT_LIMITS.dayStopUsd));
  return L;
}

// Equity: the cursor's reading of the Kraken page when the extension sends one, else start balance + real net.
export function accountView(limits, ledger, account) {
  const equity = account && account.equity > 0 ? account.equity : limits.startBalance + ledger.net;
  const dayStart = account && account.dayStartBalance > 0 ? account.dayStartBalance : limits.dayStartBalance;
  return { equity, dayStart, today: equity - dayStart, estimated: !(account && account.equity > 0) };
}

// RISK: how much the next trade may lose (fees included), or why none.
export function riskCheck(limits, view, openN) {
  const roomFloor = view.equity - limits.officeFloor;                       // to the office floor $4,880
  const roomDay = limits.dayStopUsd + view.today;                           // to the office day stop -$50
  const roomProp = view.equity - (view.dayStart - limits.propDailyLossUsd); // to Kraken's daily limit
  const budget = Math.min(limits.riskUsd, roomFloor, roomProp);
  let block = null;
  if (view.today <= -limits.dayStopUsd) block = `day stop hit (${fmtUsd(view.today, true)})`;
  else if (openN >= limits.maxOpen) block = `${openN} open, max ${limits.maxOpen}`;
  else if ((openN + 1) * limits.riskUsd > roomProp) block = `${openN} open: one more stop-out could break Kraken's daily loss`;
  else if (budget < limits.riskMinUsd) block = `only ${fmtUsd(Math.max(0, budget))} left above ${fmtUsd(limits.officeFloor)}`;
  return { ok: !block, block, budget: Math.max(0, budget), roomFloor, roomDay, roomProp };
}
export function riskFact(limits, view, openN) {
  const r = riskCheck(limits, view, openN);
  const est = view.estimated ? " (est.)" : "";
  return { key: `risk-${r.ok}-${openN}-${Math.round(view.today)}`, ...r,
    text: `${r.ok ? "OK" : "BLOCKED: " + r.block} · today ${fmtUsd(view.today, true)}${est} · day stop ${fmtUsd(-limits.dayStopUsd)} · ${fmtUsd(r.roomFloor)} to the ${fmtUsd(limits.officeFloor)} floor · risk ${fmtUsd(limits.riskUsd)}` };
}

// SIZE: stop stopAtr x ATR away; size so that stop + both fees cost at most the budget; capped by the market's leverage.
// Alex 2026-11-21: big leverage is fine, the stop caps the loss at $25 (fees in, raised 2026-11-22): size = risk / stop distance, capped by
// the market's max leverage and by Kraken's shown "Available to trade" (margin = notional / leverage), when the cursor reads it.
export function sizeFor(price, atr, limits, budget = limits.riskUsd, equity = limits.startBalance, base = "", available = null) {
  if (!(price > 0) || !(atr > 0) || !(budget > 0)) return null;
  const dist = limits.stopAtr * atr, perUnit = dist + price * limits.feePerSide * 2;
  const lev = limits.lev[base] ?? limits.lev.other;
  const size = Math.min(budget / perUnit, (equity * lev) / price, available > 0 ? (available * (limits.posPct ?? 80) / 100) / price : Infinity); // "Available to trade" already includes the leverage
  return { dist, size, notional: size * price, lev, risk: size * perUnit };
}
export function sizeFact(market, base, price, atr, limits, budget, equity) {
  const s = sizeFor(price, atr, limits, budget, equity, base);
  if (!s) return { key: `size-wait-${market}`, text: `${market}: waiting for price` };
  return { key: `size-${market}-${s.size.toPrecision(2)}`, ...s,
    text: `${base}: ${+s.size.toPrecision(3)} ${base} ≈ ${fmtUsd(s.notional)} · stop ${fmtPrice(s.dist)} away loses ${fmtUsd(s.risk)} with fees` };
}

// CHART: predictPath result + the build-1 model's band for this read (null on markets the model never saw).
export function chartFact(market, pred, band) {
  if (!pred) return { key: `chart-wait-${market}`, text: `${market}: loading candles…` };
  const lv = pred.target;
  const fib = lv ? `${lv.kind === "extend" ? "ext" : "fib"} ${lv.r} ${fmtPrice(lv.price)}` : "no fib level in reach";
  const end = pred.points[pred.points.length - 1].price, chg = ((end - pred.from.price) / pred.from.price) * 100;
  const line = pred.direction === 0 || Math.abs(chg) < 0.005 ? "line flat" : `line ${chg > 0 ? "up" : "down"} ${Math.abs(chg).toFixed(2)}% in 1h`;
  const sure = band ? `${Math.round((band.valid?.hit ?? 0.5) * 100)}% sure, ${band.edge ? "EDGE" : "no edge after fees"}` : "model never tested here";
  return { key: `chart-${market}-${pred.direction}-${lv ? lv.r : "x"}-${band?.edge}`, text: `${market.split(/[ /]/)[0]} ${pred.timeframe}: ${line} → ${fib} · ${sure}`, edge: !!band?.edge, dir: pred.direction };
}

export function newsFact(news, nowMs) {
  const it = news && news.items && news.items[0];
  if (!it) return { key: "news-none", text: news && news.error ? `news: ${news.error}` : "reading the feeds…" };
  const m = Math.max(0, Math.round((nowMs - it.t) / 60000));
  return { key: `news-${it.title.slice(0, 40)}`, text: `“${it.title}” · ${it.source}, ${m < 60 ? `${m}m` : `${Math.round(m / 60)}h`} ago · ${news.label}`, lean: news.lean };
}

export function whaleFact(desk, nowMs, line, onchain, board = null) {
  const e = desk.events[0];
  // board = the online watcher's /whales answer: how many wallets it knows and how many are proven (enough moves, Wilson bound > 50%)
  const tail = board ? ` · online watcher: ${board.total} wallets, ${board.good?.length || 0} proven` : onchain ? "" : " · on-chain: engine not connected";
  if (e) return { key: `whale-${e.source}-${e.ts}-${e.side}`, text: line(e, nowMs) + tail };
  const warm = desk.prints ? `read ${desk.prints.toLocaleString("en-US")} prints, none in the top 0.1% yet` : "connecting to the tape…";
  return { key: "whale-none", text: (desk.biggest ? `${warm} · biggest $${fmt(desk.biggest.sizeUsd)}` : warm) + tail };
}

// GROK: the parsed "GROK {...}" call Alex pasted (supercomputer/src/lib/grok.js parse()). One vote, only while fresh.
export const GROK_FRESH_MS = 15 * 60e3;
export function grokVote(call, market, nowMs) {
  if (!call || !call.at || nowMs - call.at > GROK_FRESH_MS) return 0;
  if (call.coin && market && !market.toUpperCase().startsWith(String(call.coin).toUpperCase())) return 0;
  const h = call.h5 || call.h15; return h === "up" ? 1 : h === "down" ? -1 : 0;
}
export function grokFact(call, nowMs) {
  if (!call) return { key: "grok-none", text: "no xAI key · tap to copy my prompt, paste Grok's answer" };
  const m = Math.round((nowMs - call.at) / 60000), stale = nowMs - call.at > GROK_FRESH_MS;
  const p = call.p5 ?? call.p15; const h = call.h5 || call.h15;
  return { key: `grok-${call.at}`, text: `GROK (pasted ${m}m ago${stale ? ", stale" : ""}): ${call.coin || ""} ${String(h).toUpperCase()}${p ? ` ${Math.round(p * 100)}%` : ""}${call.note ? ` · ${call.note}` : ""}` };
}

// The CHIEF. Trades only with a measured model edge after fees, risk OK, whales on the same side, and no opposing
// majority among the other votes (news, GROK). Otherwise stands aside. Never breaks the limits above.
// Returns the decision payload for the extension: { id, market, side, size, stop, target, refPrice, why, ts }.
export function chiefDecide({ office, market, base, price, pred, band, flow, news, grok = 0, risk, limits, equity, available = null, nowMs }) {
  const out = { id: `d${nowMs.toString(36)}`, market, side: "none", size: 0, stop: 0, target: 0, refPrice: price || 0, ts: nowMs };
  const stand = (why) => ({ ...out, why });
  if (office === "STOPPED") return stand("office stopped");
  if (office === "PAUSED") return stand("paused · Alex trades by hand");
  if (!(price > 0) || !pred) return stand("waiting for the chart");
  if (!risk || !risk.ok) return stand(`stand aside · risk: ${risk ? risk.block : "not ready"}`);
  if (!band) return stand("stand aside · model never tested on this market");
  if (!band.edge) return stand("stand aside · no measured edge after fees");
  const d = pred.direction;
  if (!d) return stand("stand aside · the line is flat");
  if (!flow || !flow.n) return stand("stand aside · no whale moved on this market");
  if (Math.sign(flow.net) !== d) return stand("stand aside · whales disagree with the chart");
  const others = [Math.sign((news && news.lean) || 0), Math.sign(grok)].filter(Boolean);
  if (others.filter((v) => v === -d).length > others.filter((v) => v === d).length) return stand("stand aside · news/GROK lean the other way");
  const s = sizeFor(price, pred.atr, limits, risk.budget, equity, base, available); if (!s) return stand("stand aside · no size");
  if (s.risk > risk.budget + 1e-9) return stand("stand aside · size breaks the risk budget");
  const side = d > 0 ? "buy" : "sell", stop = price - d * s.dist;
  const tFib = pred.target && (pred.target.price - price) * d >= s.dist * limits.rewardRisk ? pred.target.price : null;
  const target = tFib ?? price + d * s.dist * limits.rewardRisk;
  const votes = `whales $${fmt(Math.abs(flow.net))}${grok ? `, GROK ${grok === d ? "agrees" : "disagrees"}` : ""}`;
  return { ...out, side, size: +s.size.toPrecision(4), stop, target,
    why: `${side === "buy" ? "long" : "short"} · model edge ${Math.round(band.valid.hit * 100)}% · ${votes} · risk ${fmtUsd(s.risk)}` };
}

export function decisionText(d) {
  if (d.side === "none") return d.why;
  return `${d.side === "buy" ? "LONG" : "SHORT"} ${d.market} ${d.size} · stop ${fmtPrice(d.stop)} · target ${fmtPrice(d.target)}`;
}

// SCAN: the hottest liquid movers found live on Kraken (data.js hotMovers: 24h volume >= $5M, alive, biggest move today).
export function scanFact(hot, nowMs, at) {
  if (!hot || !hot.length) return { key: "scan-none", text: at ? "no liquid mover today beyond the daily markets" : "scanning every Kraken USD pair…" };
  const m = Math.round((nowMs - (at || nowMs)) / 60000);
  const list = hot.map((h) => `${h.key} ${h.changePct >= 0 ? "+" : "−"}${Math.abs(h.changePct).toFixed(1)}%`).join(", ");
  return { key: `scan-${hot.map((h) => h.key).join("-")}`, text: `hottest liquid movers: ${list} · $${fmt(hot[0].volUsd)} traded on ${hot[0].key} · ${m}m ago` };
}
