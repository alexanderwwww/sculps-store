// What each desk says, and what the CHIEF decides. Pure functions over real inputs; nothing here invents a number.
import { fmtPrice, fmtUsd } from "./data.js";
import { fmt } from "../../supercomputer/engine/src/events.js";

// Alex's limits (settings, rule 36): defaults from the supercomputer skill (his Kraken Prop $5K Advanced:
// stop costs at most $10, daily loss $150, fees 0.04% per side). Changed in the Limits dialog.
export const DEFAULT_LIMITS = { stopUsd: 10, dailyLossUsd: 150, feePerSide: 0.0004, stopAtr: 1.5, rewardRisk: 2, maxOpen: 1 };

// CHART: predictPath result + the build-1 model's band for this read.
export function chartFact(market, pred, band) {
  if (!pred) return { key: `chart-wait-${market}`, text: `${market}: loading candles…` };
  const lv = pred.target;
  const fib = lv ? `${lv.kind === "extend" ? "ext" : "fib"} ${lv.r} at ${fmtPrice(lv.price)}` : "no fib level in reach";
  const end = pred.points[pred.points.length - 1].price, chg = ((end - pred.from.price) / pred.from.price) * 100;
  const line = pred.direction === 0 || Math.abs(chg) < 0.005 ? "line flat" : `line ${chg > 0 ? "up" : "down"} ${Math.abs(chg).toFixed(2)}%`;
  const sure = band ? `${Math.round((band.valid?.hit ?? 0.5) * 100)}% sure, ${band.edge ? "EDGE" : "no edge after fees"}` : "model warming";
  return { key: `chart-${market}-${pred.direction}-${lv ? lv.r : "x"}-${band?.edge}`, text: `${market} ${pred.timeframe}: ${line} to ${fib} · ${sure}`, edge: !!band?.edge, dir: pred.direction };
}

export function newsFact(news, nowMs) {
  const it = news && news.items && news.items[0];
  if (!it) return { key: "news-none", text: news && news.error ? `news: ${news.error}` : "reading feeds…" };
  const m = Math.max(0, Math.round((nowMs - it.t) / 60000));
  return { key: `news-${it.title.slice(0, 40)}`, text: `“${it.title}” · ${it.source}, ${m < 60 ? `${m}m` : `${Math.round(m / 60)}h`} ago`, lean: news.lean };
}

export function riskFact(limits, ledger, openN) {
  const lossToday = Math.max(0, -ledger.net);
  const ok = lossToday < limits.dailyLossUsd && openN < limits.maxOpen;
  return { key: `risk-${ok}-${openN}-${Math.round(lossToday)}`, ok,
    text: `stop max ${fmtUsd(limits.stopUsd)} · today ${fmtUsd(-lossToday)} of ${fmtUsd(-limits.dailyLossUsd)} · ${openN}/${limits.maxOpen} open · ${ok ? "OK" : "BLOCKED"}` };
}

// SIZE: a stop stopAtr x ATR away; size so that stop + both fees cost at most stopUsd.
export function sizeFor(price, atr, limits) {
  if (!(price > 0) || !(atr > 0)) return null;
  const dist = limits.stopAtr * atr, perUnit = dist + price * limits.feePerSide * 2;
  const size = limits.stopUsd / perUnit;
  return { dist, size, notional: size * price };
}
export function sizeFact(market, price, atr, limits) {
  const s = sizeFor(price, atr, limits);
  if (!s) return { key: `size-wait-${market}`, text: `${market}: waiting for price` };
  const base = market.split(/[\s/]/)[0];
  return { key: `size-${market}-${s.size.toPrecision(2)}`, text: `stop ${fmtPrice(s.dist)} away (${limits.stopAtr}×ATR) → ${+s.size.toPrecision(3)} ${base} ≈ ${fmtUsd(s.notional)}`, ...s };
}

export function whaleFact(desk, nowMs, line) {
  const e = desk.events[0];
  if (e) return { key: `whale-${e.source}-${e.ts}-${e.side}`, text: line(e, nowMs) };
  const warm = desk.prints ? `read ${desk.prints.toLocaleString("en-US")} prints, none in the top 0.1% yet` : "connecting to the tape…";
  return { key: "whale-none", text: desk.biggest ? `${warm} · biggest $${fmt(desk.biggest.sizeUsd)}` : warm };
}

// The CHIEF. Trades only when every desk agrees AND the model has a measured edge after fees. Otherwise stands aside.
// Returns the decision envelope payload for the extension: { id, market, side, size, stop, target, refPrice, why, ts }.
export function chiefDecide({ office, market, price, pred, band, flow, news, risk, limits, nowMs }) {
  const base = { id: `d${nowMs.toString(36)}`, market, side: "none", size: 0, stop: 0, target: 0, refPrice: price || 0, ts: nowMs };
  const stand = (why) => ({ ...base, why });
  if (office === "STOPPED") return stand("office stopped");
  if (office === "PAUSED") return stand("paused · Alex trades by hand");
  if (!(price > 0) || !pred) return stand("waiting for the chart");
  if (!band || !band.edge) return stand("stand aside · no measured edge after fees");
  if (!pred.direction) return stand("stand aside · the line is flat");
  if (!risk.ok) return stand("stand aside · risk says no");
  if (!flow || !flow.n) return stand("stand aside · no whale moved on this market");
  if (Math.sign(flow.net) !== pred.direction) return stand("stand aside · whales disagree with the chart");
  if (news && news.lean && Math.sign(news.lean) === -pred.direction) return stand("stand aside · news leans the other way");
  const s = sizeFor(price, pred.atr, limits); if (!s) return stand("stand aside · no size");
  const side = pred.direction > 0 ? "buy" : "sell", d = pred.direction;
  const stop = price - d * s.dist;
  const tFib = pred.target && (pred.target.price - price) * d >= s.dist * limits.rewardRisk ? pred.target.price : null;
  const target = tFib ?? price + d * s.dist * limits.rewardRisk;
  return { ...base, side, size: +s.size.toPrecision(4), stop, target,
    why: `${side === "buy" ? "long" : "short"}: model edge ${Math.round(band.valid.hit * 100)}%, whales net $${fmt(Math.abs(flow.net))} ${d > 0 ? "buying" : "selling"}, stop ${fmtUsd(limits.stopUsd)}` };
}

export function decisionText(d) {
  if (d.side === "none") return d.why;
  return `${d.side === "buy" ? "LONG" : "SHORT"} ${d.market} ${d.size} · stop ${fmtPrice(d.stop)} · target ${fmtPrice(d.target)}`;
}
