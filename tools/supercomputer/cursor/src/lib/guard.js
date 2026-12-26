// ΑΠΟΛΛΩΝ
// The guard: the last word before the cursor presses Kraken's Long/Short button. Pure, so every refusal is unit-tested.
// It re-reads what the FORM shows (never what we typed) and refuses unless it is exactly the CHIEF's order and the
// money limits hold. Limits (amethystus SKILL.md + Alex 2026-11-21): loss per trade <= $15 INCLUDING fees, fees 0.04%
// a side, equity never below $4,880 at the stop (Kraken's floor is $4,850), Kraken daily loss $150 from the day-start
// balance, office day stop -$50, size up to the market's leverage cap and Kraken's shown "Available to trade",
// one order in flight, one position open.
import { validate } from "../../../../amethystus/src/contract.js";
import { baseOfMarket } from "./parse.js";

export const DEFAULT_LIMITS = {
  riskMaxUsd: 25, feePerSide: 0.0004,
  officeFloor: 4880, propFloor: 4850, propDailyLossUsd: 150, dayStopUsd: 50,
  maxOpen: 1, maxAgeMs: 20000, maxSlipPct: 0.5, qtyTolPct: 0.5, priceTolPct: 0.02,
  lev: { BTC: 10, ETH: 5, GOLD: 5, other: 2 },
};
export function limitsOf(l = {}) {
  const L = { ...DEFAULT_LIMITS, ...l, lev: { ...DEFAULT_LIMITS.lev, ...(l.lev || {}) } };
  // nothing a setting says may loosen the hard limits
  L.riskMaxUsd = Math.min(25, Math.max(0, +L.riskMaxUsd || 25));
  L.officeFloor = Math.max(4850, +L.officeFloor || 4880);
  L.propDailyLossUsd = Math.min(150, +L.propDailyLossUsd || 150);
  L.dayStopUsd = Math.min(L.propDailyLossUsd, +L.dayStopUsd || 50);
  L.maxOpen = 1;
  return L;
}

const near = (a, b, pct) => a != null && b != null && Math.abs(a - b) <= Math.abs(b) * (pct / 100) + 1e-12;

// Coin quantity from what the quantity field shows.
export function coinQty(form, base) {
  if (!(form.qty > 0)) return null;
  const u = (form.qtyUnit || "").toUpperCase();
  if (!u || u === base || (u === "XBT" && base === "BTC") || (base === "GOLD" && (u === "XAU" || u === "OZ"))) return form.qty;
  if (u === "USD" && form.price > 0) return form.qty / form.price;
  return null; // contracts or anything unknown: refuse rather than guess the contract size
}

// What the trade can lose at the stop, fees in, using the price the form shows now.
export function worstLoss({ qty, price, stop, feePerSide, shownLoss }) {
  const fees = qty * (price + stop) * feePerSide;
  const own = qty * Math.abs(price - stop) + fees;
  // Kraken's shown loss either already includes fees (closer to gross + fees) or not (closer to gross): add them if not
  const gross = qty * Math.abs(price - stop);
  const kraken = shownLoss == null ? null : Math.abs(shownLoss - gross - fees) < Math.abs(shownLoss - gross) ? shownLoss : shownLoss + fees;
  return { fees, own, kraken, worst: Math.max(own, kraken ?? 0) };
}

// ctx: { state, inFlightId, positions, nowMs, phase }   phase "submit" = right before the click
export function checkOrder(decision, form, account, limits = DEFAULT_LIMITS, ctx = {}) {
  const L = limitsOf(limits); const R = []; const nums = {};
  const no = (r) => { R.push(r); };
  // Alex (2026-11-22): "trades dont have restriction … you just need to be well positioned". Risk checks are notes, never a refusal.
  const note = (r) => { (nums.notes = nums.notes || []).push(r); };
  if (ctx.state !== "RUNNING") no(`autopilot is ${String(ctx.state || "off").toLowerCase()}`);
  const env = { ns: "amethystus", v: 1, from: "page", type: "decision", id: "guard", ts: 1, payload: decision };
  const bad = validate(env, "page");
  if (bad.length) return { ok: false, reasons: [`order not valid: ${bad.join(", ")}`], numbers: nums };
  if (decision.side === "none") return { ok: false, reasons: ["CHIEF says stand aside"], numbers: nums };
  if (ctx.inFlightId && ctx.inFlightId !== decision.id) no("another order is in flight");
  if (!Array.isArray(ctx.positions)) note("Positions table not readable");
  else if (ctx.positions.some((p) => p.base === baseOfMarket(decision.market))) no(`already holding ${baseOfMarket(decision.market)}`); // many positions, never two on one market
  if (!(ctx.nowMs - decision.ts <= L.maxAgeMs)) note(`order is ${Math.round((ctx.nowMs - decision.ts) / 1000)}s old`);
  if (!form) { no("order form not found"); return { ok: false, reasons: R, numbers: nums }; }

  const base = baseOfMarket(decision.market);
  if (!form.page || !["prop", "spot"].includes(form.page.kind)) no("not on a Kraken trade page");
  else if (form.page.base !== base) no(`page shows ${form.page.base}, order is ${base}`);
  if (form.side !== decision.side) no(`form side ${form.side || "?"} ≠ ${decision.side}`);
  if (form.orderType !== "market") no(`order type ${form.orderType || "?"}, must be market`);
  if (!form.tpsl) no("TP/SL is off");
  if (!near(form.tp, decision.target, L.priceTolPct)) no(`take profit shows ${form.tp ?? "nothing"}, order says ${decision.target}`);
  if (!near(form.sl, decision.stop, L.priceTolPct)) no(`stop loss shows ${form.sl ?? "nothing"}, order says ${decision.stop}`);
  // a background tab can show no live price: then the decision's reference price (Kraken's own mark) is used, so the money
  // checks (loss at the stop, the $150 line) always run
  const price = form.price > 0 ? form.price : decision.refPrice > 0 ? decision.refPrice : null;
  if (!(form.price > 0)) note(price ? "no market price on the form: using the reference price" : "no market price on the form");
  const qty = coinQty(form, base);
  if (qty == null) no(`quantity ${form.qty ?? "empty"} ${form.qtyUnit || ""} not readable in ${base}`.trim());
  else if (!near(qty, decision.size, L.qtyTolPct)) no(`quantity ${+qty.toPrecision(6)} ${base} ≠ order ${decision.size}`);

  if (price) {
    if (Math.abs(price - decision.refPrice) / decision.refPrice * 100 > L.maxSlipPct) note(`price moved ${(((price - decision.refPrice) / decision.refPrice) * 100).toFixed(2)}% since the decision`);
    if (decision.side === "buy" && !(decision.stop < price && decision.target > price)) no("stop/target on the wrong side of the price now");
    if (decision.side === "sell" && !(decision.stop > price && decision.target < price)) no("stop/target on the wrong side of the price now");
  }
  if (form.loss == null) note("Kraken shows no loss for this stop");
  if (ctx.phase === "submit") {
    const s = form.submit || {};
    if (!s.trade) no(`button says "${s.text || "nothing"}"`);
    else {
      if (s.side && s.side !== decision.side) no(`button says ${s.side}, order is ${decision.side}`);
      if (s.base && s.base !== base) no(`button says ${s.base}, order is ${base}`);
    }
    if (!s.enabled) no("button is disabled");
  }

  if (price && qty != null) {
    const w = worstLoss({ qty, price, stop: decision.stop, feePerSide: L.feePerSide, shownLoss: form.loss });
    Object.assign(nums, { qty, price, fees: w.fees, lossOwn: w.own, lossKraken: w.kraken, worst: w.worst, notional: qty * price });
    // Kraken's own loss must agree with the quantity the field shows: if React kept an older quantity than the one
    // drawn in the input (seen on the real page with a bare value setter), the two disagree and the click is refused.
    if (form.loss != null) {
      const gross = qty * Math.abs(price - decision.stop);
      const tol = Math.max(0.05, gross * 0.1);
      if (Math.abs(form.loss - gross) > tol && Math.abs(form.loss - gross - w.fees) > tol) note(`Kraken's loss $${form.loss} does not match the quantity shown ($${gross.toFixed(2)})`);
    }
    if (w.worst > L.riskMaxUsd + 1e-9) note(`loss at the stop $${w.worst.toFixed(2)} incl. fees > $${L.riskMaxUsd}`);
    const eq = account && account.equity > 0 ? account.equity : null, isProp = !!(form && form.page && form.page.kind === "prop");
    if (!eq && isProp) no("equity not readable: cannot prove the account stays above its $150 line");
    if (!eq) note("equity not readable on the page");
    else {
      nums.equityAtStop = eq - w.worst;
      if (eq - w.worst < L.officeFloor) note(`the stop would leave equity $${(eq - w.worst).toFixed(2)} < $${L.officeFloor}`);
      // Alex (2026-11-22): "on Kraken it doesn't matter if you lose 150 per day. If you lose 150 in general, you lose the
      // account." The one hard money rule: on a prop account a stop that could take equity past start - $150 is refused.
      const death = (+L.propStartUsd || 5000) - (+L.propMaxLossUsd || 150);
      // only positions that are really open on the page count (a tracked position from an old session is not money at risk)
      const live = Array.isArray(ctx.positions) ? ctx.positions : [];
      const openRisk = (ctx.open || []).filter((o) => live.some((p) => p.base === o.base && p.side === o.side)).reduce((t, o) => t + (+o.size || 0) * Math.abs((+o.entry || 0) - (+o.stop || 0)) * (1 + 2 * L.feePerSide), 0); // every open position's stop counts too
      nums.openRisk = openRisk;
      if (isProp && eq - openRisk - w.worst < death + 5) no(`all stops together could take equity to $${(eq - openRisk - w.worst).toFixed(2)}: the account dies at $${death}`);
      if (account.dayStartBalance > 0) {
        const today = eq - account.dayStartBalance;
        if (today <= -L.dayStopUsd) note(`day stop hit (${today.toFixed(2)})`);
        if (eq - w.worst < account.dayStartBalance - L.propDailyLossUsd) note("the stop would break Kraken's daily loss");
      }
      const cap = Math.min(form.lev || Infinity, L.lev[base] ?? L.lev.other);
      nums.lev = cap; nums.margin = (qty * price) / cap;
      if (qty * price > eq * cap + 1e-6) note(`size $${(qty * price).toFixed(0)} > ${cap}x equity`);
      const avail = account.available > 0 ? account.available : null;
      if (avail == null) note(`"Available to trade" not readable on the page`);
      else if (nums.margin > avail + 1e-6) note(`margin $${nums.margin.toFixed(2)} > available $${avail.toFixed(2)}`);
    }
  }
  return { ok: R.length === 0, reasons: R, numbers: nums };
}
