// ΑΠΟΛΛΩΝ
// The in-page cursor executor (engine/src/executor/executor.js interface) and the pilot that runs one CHIEF order
// through Kraken's own form: side tab -> Market -> quantity -> TP/SL -> re-read -> guard -> Long/Short -> fill.
// Every step checks the halt flag; Esc / Pause / Stop set it and the next frame stops. Nothing here clicks anything
// but the elements read.js names, and press() refuses withdraw / transfer / deposit / settings outright.
import { checkOrder, limitsOf } from "../lib/guard.js";
import { baseOfMarket, slugForMarket, pathFor, pageOf, fmtNum, isForbidden, num } from "../lib/parse.js";
import { els, readForm, outline, isOn, readAccount, positionsState, positionsTab, listOptions, openDialog, closeButtonFor, textOf } from "./read.js";
import { setValue, press, pressTab, center, wait, until, Halted } from "./hands.js";

const decimalsOf = (step) => { const s = String(step || ""); if (/e-(\d+)/i.test(s)) return +s.match(/e-(\d+)/i)[1]; const i = s.indexOf("."); return i < 0 ? 0 : s.length - i - 1; };
const roundDown = (v, d) => Math.floor(v * 10 ** d + 1e-9) / 10 ** d;
// sizes round DOWN, leaving room for fees and the price moving, so 100% of Available never exceeds it
const ROOM = 1 - 2 * 0.0004 - 0.001;
const sig4down = (x) => { if (!(x > 0)) return 0; const e = Math.floor(Math.log10(x)) - 3; return +(Math.floor(x / 10 ** e + 1e-9) * 10 ** e).toPrecision(12); };
// A box with no "step" (Kraken Prop's quantity and price boxes, 22 Nov 2026) is NOT whole numbers: treating it as 0 decimals
// rounded 0.147 BTC to 0 and every order went out empty ("Quantity exceeds available to trade"). No step: quantities
// round DOWN to 4 decimals (Kraken's 0.0001 lot), prices keep up to 8 decimals.
// Kraken's own rules per market (read from futures.kraken.com/derivatives/api/v3/instruments, 22 Nov 2026): quantity
// decimals and price tick. Used when the box itself has no "step" (the real Prop page has none).
const KRAKEN_RULES = { BTC: { q: 4, p: 0 }, XBT: { q: 4, p: 0 }, ETH: { q: 3, p: 1 }, SOL: { q: 2, p: 2 }, GOLD: { q: 3, p: 2 }, XAU: { q: 3, p: 2 } };
let RULE_BASE = null; // set per order
const fmtIn = (el, v, down = false) => { const st = el && el.getAttribute("step"), R = KRAKEN_RULES[RULE_BASE] || { q: 4, p: 2 }; const d = st ? Math.min(10, decimalsOf(st)) : down ? R.q : R.p; const x = down ? roundDown(v, d) : +v.toFixed(d); const t = x.toFixed(d); return (t.includes(".") ? t.replace(/0+$/, "").replace(/\.$/, "") : t) || "0"; }; // trailing zeros only after a decimal point: 61100 stays 61100 (it became "611" on the live page)
const sideWord = (s) => (s === "buy" ? "Long" : "Short");
const opensOf = (o) => (Array.isArray(o) ? o : o ? [o] : []); // older builds stored one open position, not a list
// Where a closed position most likely went out: its TP or SL when the price is at or past it (that order filled there),
// else the price now (closed by hand or by Stop and close). An estimate until Kraken's own closed-trade row is read.
export function exitPrice(o, now) {
  const dir = o.side === "long" ? 1 : -1; const near = (x) => x > 0 && Math.abs(now - x) / x < 0.001;
  if (o.target > 0 && ((now - o.target) * dir >= 0 || near(o.target))) return o.target;
  if (o.stop > 0 && ((o.stop - now) * dir >= 0 || near(o.stop))) return o.stop;
  return now;
}

export function makePilot({ ui, send, store, limits: lim, nowMs = () => Date.now(), loc = location, doc = document }) {
  const P = {
    name: "kraken-cursor", state: "STOPPED", halted: true, inFlight: null, pending: null, open: null, refusedAt: {}, limits: limitsOf(lim),
    isHalted: () => P.halted || P.state !== "RUNNING",
  };
  const go = async (el, label, kind) => {
    if (!el) throw new Error("element not on the page");
    el.scrollIntoView({ block: "nearest", inline: "nearest" });
    const c = center(el); if (label) ui.say(label, { kind });
    await ui.moveTo(c.x, c.y, { isHalted: P.isHalted }); await wait(110, P.isHalted);
  };
  const report = (type, payload) => send(type, payload);
  const refuse = (d, reasons) => {
    P.refusedAt[`${d.market}|${d.side}`] = nowMs();
    ui.say(`<span class="r">Refused</span> <span class="m">· ${reasons[0]}</span>`, { kind: "bad" });
    if (/order form is not on the page|not found|could not be set|unknown units|quantity is in/.test(reasons.join(" "))) report("error", { message: `page outline: ${outline(document, 1900)}`.slice(0, 1990) });
    report("error", { message: `cursor refused ${d.side} ${d.market} (${d.id}): ${reasons.join("; ")}` });
    return { orderId: null, placed: false, refused: reasons };
  };

  // choose an option in one of Kraken's react-aria selects, only when it is not already chosen
  async function choose(btn, re, label) {
    if (!btn) return true;
    const list = btn.getAttribute("role") === "tablist" ? btn : btn.closest && btn.closest('[role="tablist"]');
    if (list) { // Prop page: TP/SL mode is a tab row (Simple | Risk/Reward), not a dropdown
      const tab = [...list.querySelectorAll('[role="tab"]')].find((t) => re.test(textOf(t)));
      if (!tab) return false; if (isOn(tab)) return true;
      await go(tab, label); press(tab); await wait(300, P.isHalted);
      const tabs = [...list.querySelectorAll('[role="tab"]')]; return isOn(tab) || !tabs.some(isOn); // a row that marks no tab cannot be read back
    }
    if (re.test(textOf(btn))) return true;
    await go(btn, label); press(btn);
    const opt = await until(() => listOptions(doc).find((o) => re.test(textOf(o))), 2500, P.isHalted);
    if (!opt) return false;
    await go(opt); press(opt); await wait(250, P.isHalted);
    return re.test(textOf(btn));
  }

  async function placeOrder(d) {
    const base = baseOfMarket(d.market);
    const page = pageOf(loc.pathname);
    if (page.base !== base) {
      const path = pathFor(page, slugForMarket(d.market));
      if (!path) return refuse(d, ["not on a Kraken trade page"]);
      if (store.navigatedFor === d.id) return refuse(d, [`${base} page did not open`]);
      store.setNavigated(d.id, d); ui.say(`<span class="dot"></span>opening ${base}`);
      loc.assign(path); return { orderId: null, placed: false, navigating: true };
    }
    let E = els(doc); if (!E) return refuse(d, ["Kraken's order form is not on the page"]);
    const whale = (d.why || "").split("·").map((x) => x.trim()).find((x) => /^whale/i.test(x));
    ui.say(`<span class="dot"></span><b>${sideWord(d.side)} ${base}</b>${whale ? ` <span class="p">${whale.replace(/</g, "")}</span>` : ""} <span class="b">→ following</span>`);
    await wait(350, P.isHalted);
    // the bottom panel must show Positions: the guard needs it and the fill is read there
    const pt = positionsTab(doc); if (pt && !/--selected/.test(pt.className)) { await go(pt); pressTab(pt); await wait(300, P.isHalted); }
    const tab = d.side === "buy" ? E.buy : E.sell;
    if (!isOn(tab)) { await go(tab); press(tab); await wait(250, P.isHalted); }
    E = els(doc);
    if (!isOn(E.market)) { await go(E.market); press(E.market); await wait(300, P.isHalted); }
    E = els(doc);
    let f = readForm(doc, loc);
    const unit = (f.qtyUnit || "").toUpperCase();
    // TEST orders from the office: size = pct% of Kraken's own "Available to trade" (Alex: "use 1% from the bar")
    if (d.pct > 0) { const av = readAccount(doc).available, px = f.price || d.refPrice; if (!(av > 0) || !(px > 0)) return refuse(d, ["cannot read Available to trade for the % size"]); d.size = sig4down((av * Math.min(d.pct, 100) / 100 * ROOM) / px); }
    let qtyText;
    RULE_BASE = String(base || "").toUpperCase();
    if (unit === base || (unit === "XBT" && base === "BTC") || (base === "GOLD" && /^(XAU|OZ)$/.test(unit))) { qtyText = fmtIn(E.qty, d.size, true); d.size = +qtyText; if (!(d.size > 0)) return refuse(d, ["size rounds to 0 at this market's step"]); }
    else if (unit === "USD" && (f.price > 0 || d.refPrice > 0)) { if (!(f.price > 0)) f.price = d.refPrice; qtyText = (Math.floor(d.size * f.price * 100) / 100).toFixed(2); }
    else return refuse(d, [`quantity is in ${unit || "unknown units"}`]);
    await go(E.qty, `<span class="dot"></span>${fmtNum(+qtyText, 8)} ${unit}`); setValue(E.qty, qtyText); await wait(250, P.isHalted);
    E = els(doc);
    if (!(E.tpslBox && E.tpslBox.checked)) { await go(E.tpslLabel); press(E.tpslLabel); await until(() => els(doc).tp, 2500, P.isHalted); E = els(doc); }
    if (!(await choose(E.tpslMode, /^simple$/i))) return refuse(d, [`TP/SL mode "${textOf(E.tpslMode)}" could not be set to Simple`]);
    E = els(doc);
    // only switch the deviation boxes when the price fields are missing: on the live Prop page (22 Nov 2026) switching the
    // "Entry distance %" box to price linked the two columns and cut 61100 to "611" while typing
    if (!E.tp || !E.sl) for (const b of E.form.querySelectorAll('button[aria-label="Select deviation type"]')) if (!(await choose(b, /^price\b/i))) return refuse(d, ["TP/SL fields are not in price"]);
    E = els(doc);
    if (!E.tp || !E.sl) return refuse(d, ["TP/SL price fields not found"]);
    await go(E.tp, `<span class="dot"></span>target ${fmtNum(d.target, 6)}`); setValue(E.tp, fmtIn(E.tp, d.target)); await wait(200, P.isHalted);
    await go(E.sl, `<span class="dot"></span>stop ${fmtNum(d.stop, 6)}`); setValue(E.sl, fmtIn(E.sl, d.stop)); await wait(600, P.isHalted);
    // Kraken reformats as you type; read every field back and re-type until it shows exactly what was meant (max 3)
    for (let i = 0; i < 3; i++) { E = els(doc); const want = [[E.tp, +fmtIn(E.tp, d.target)], [E.sl, +fmtIn(E.sl, d.stop)]].filter(([el, v]) => el && Math.abs(num(el.value) - v) > 1e-9);
      if (!want.length) break; for (const [el, v] of want) { setValue(el, String(v)); await wait(400, P.isHalted); } }
    E = els(doc); if (E.qty && Math.abs(num(E.qty.value) - +qtyText) > 1e-12) { setValue(E.qty, qtyText); await wait(300, P.isHalted); } // the quantity can drift while a price ticks

    // read back what KRAKEN shows, then the guard
    const ctx = () => ({ state: P.state, inFlightId: P.inFlight, positions: positionsState(doc), nowMs: nowMs(), open: opensOf(P.open) });
    f = readForm(doc, loc); let acct = readAccount(doc); let g = checkOrder(d, f, acct, P.limits, { ...ctx(), phase: "fill" });
    if (!g.ok) return refuse(d, g.reasons);
    E = els(doc);
    const r = E.submit.getBoundingClientRect();
    await go(E.submit, `<span class="${d.side === "buy" ? "g" : "r"}">${sideWord(d.side)} ${base}</span> <span class="m">·</span> stop ${fmtNum(d.stop, 6)} <span class="m">·</span> target ${fmtNum(d.target, 6)}`, d.side === "buy" ? "long" : "short");
    ui.say(ui.pill.innerHTML, { kind: d.side === "buy" ? "long" : "short", at: { x: r.left - 6, y: r.bottom + 18 } });
    // dry run: everything filled, guarded and shown on the button, nothing pressed (Alex: "go to the button and don't press it")
    if (d.dry) { P.inFlight = null; return { orderId: null, placed: false, ready: true, numbers: g.numbers, form: readForm(doc, loc) }; }
    // the last read, right before the press
    if (P.isHalted()) throw new Halted();
    f = readForm(doc, loc); acct = readAccount(doc); g = checkOrder(d, f, acct, P.limits, { ...ctx(), phase: "submit" });
    if (!g.ok) return refuse(d, g.reasons);
    if (g.numbers.notes && g.numbers.notes.length) send("error", { message: `note on ${sideWord(d.side)} ${base} (${d.id}), trading anyway: ${g.numbers.notes.join("; ")}`.slice(0, 1990) });
    ui.ripple(d.side); press(E.submit);
    P.pending = { decision: d, base, at: nowMs(), numbers: g.numbers }; store.setPending(P.pending);
    // Kraken may ask to confirm: only a dialog that names this market and side is confirmed
    const dlg = await until(() => openDialog(doc), 1500, () => false, 100);
    if (dlg) {
      const t = textOf(dlg);
      const okBtn = [...dlg.querySelectorAll("button")].find((b) => /^(confirm|place order|submit|long|short|buy|sell)\b/i.test(textOf(b)) && !isForbidden(textOf(b)));
      const names = new RegExp(`\\b(${base}|${base === "BTC" ? "XBT" : base})\\b`, "i").test(t) && (d.side === "buy" ? /\b(long|buy)\b/i : /\b(short|sell)\b/i).test(t);
      if (!okBtn || !names || P.isHalted()) {
        const cancel = [...dlg.querySelectorAll("button")].find((b) => /^(cancel|back|close)$/i.test(textOf(b))); if (cancel) press(cancel);
        P.pending = null; store.setPending(null);
        return refuse(d, [P.isHalted() ? "halted at Kraken's confirmation" : `Kraken's confirmation does not read as ${sideWord(d.side)} ${base}`]);
      }
      await go(okBtn); press(okBtn);
    }
    // Kraken answers a bad order with a message under the form (22 Nov 2026: "Quantity exceeds available to trade" was
    // reported as sent). Read it: a rejection is a refusal, never "placed".
    const rejected = () => [...doc.querySelectorAll('[role="alert"],[role="status"],[class*="toast" i],[class*="error" i]')].map(textOf).find((t) => /exceed|insufficient|reject|not enough|failed|invalid|should be (higher|lower)/i.test(t || ""));
    const why = await until(() => rejected(), 2500, () => false, 150);
    if (why) { P.pending = null; store.setPending(null); return refuse(d, [`Kraken rejected it: ${why.slice(0, 140)}`]); }
    ui.say(`<span class="dot"></span>sent · waiting for the fill`);
    return { orderId: `${d.id}-k${nowMs().toString(36)}`, placed: true, numbers: g.numbers };
  }

  // Watches the Positions table: a pending order becomes a fill; a tracked position that disappears becomes closed.
  function poll() {
    const list = positionsState(doc);
    if (P.pending) {
      const pd = P.pending; const want = pd.decision.side === "buy" ? "long" : "short";
      const p = list && list.find((x) => x.base === pd.base && x.side === want);
      if (p) {
        const price = p.entry || pd.numbers.price; const fee = p.size * price * P.limits.feePerSide;
        const fill = { decisionId: pd.decision.id, orderId: `${pd.decision.id}-fill`, market: pd.decision.market, side: pd.decision.side, size: p.size, price, fee, ts: nowMs() };
        report("fill", fill);
        // Alex 2026-11-22: "you can open many positions at once" — every filled order is tracked on its own
        P.open = opensOf(P.open).concat({ decisionId: pd.decision.id, market: pd.decision.market, base: pd.base, side: want, size: p.size, entry: price, upnl: p.upnl ?? 0, stop: pd.decision.stop, target: pd.decision.target });
        P.pending = null; P.inFlight = null; store.setPending(null); store.setOpen(P.open);
        ui.say(`<span class="ok">✓</span>Filled <span class="m">·</span> ${fmtNum(p.size, 8)} ${pd.base}`, { kind: "long" });
      } else if (list && nowMs() - pd.at > 30000) { // only time out when the Positions table was actually readable
        report("error", { message: `no ${want} ${pd.base} position seen 30s after pressing ${sideWord(pd.decision.side)} (${pd.decision.id})` });
        P.pending = null; P.inFlight = null; store.setPending(null);
        ui.say(`<span class="r">No fill seen</span> <span class="m">· check Kraken</span>`, { kind: "bad" });
      }
    }
    if (opensOf(P.open).length && list) {
      const keep = [];
      for (const o of opensOf(P.open)) {
        const p = list.find((x) => x.base === o.base && x.side === o.side);
        if (p) { o.upnl = p.upnl ?? o.upnl; o.size = p.size; keep.push(o); continue; }
        const f = readForm(doc, loc);
        const exitPx = exitPrice(o, (f && f.page && f.page.base === o.base && f.price) || o.entry);
        const pnl = (exitPx - o.entry) * o.size * (o.side === "long" ? 1 : -1);
        report("closed", { decisionId: o.decisionId, market: o.market, pnl, fee: o.size * exitPx * P.limits.feePerSide, ts: nowMs() });
      }
      P.open = keep.length ? keep : null; store.setOpen(P.open);
    }
    const a = readAccount(doc);
    if (a.equity > 0) report("account", { equity: a.equity, ...(a.dayStartBalance > 0 ? { dayStartBalance: a.dayStartBalance } : {}), ...(a.available > 0 ? { available: a.available } : {}), ts: nowMs() });
    return list;
  }

  // Kraken's own close button on each open position row, then its confirmation. Only on "Stop and close".
  async function closeAll() {
    let closed = 0; const list = positionsState(doc) || [];
    for (const p of list) {
      const b = closeButtonFor(p.row); if (!b) continue;
      const c = center(b); ui.say(`<span class="r">Closing</span> ${p.symbol}`, { kind: "short" });
      await ui.moveTo(c.x, c.y, { ms: 380 }); ui.ripple("sell"); press(b); closed++;
      const dlg = await until(() => openDialog(doc), 1500, () => false, 100);
      if (dlg) { const ok = [...dlg.querySelectorAll("button")].find((x) => /^(close|confirm|close position|market close)\b/i.test(textOf(x)) && !isForbidden(textOf(x))); if (ok) { const k = center(ok); await ui.moveTo(k.x, k.y, { ms: 300 }); press(ok); } }
      await wait(400);
    }
    return { closed };
  }

  async function run(d) {
    if (P.pending && nowMs() - P.pending.at > 30000) { P.pending = null; store.setPending(null); } // never stuck on an order that never filled
    if (P.state !== "RUNNING") return null;
    if (P.inFlight || P.pending) return { orderId: null, placed: false, busy: P.pending ? `waiting for the fill of ${P.pending.decision.id}` : `order ${P.inFlight} in flight` };
    if (d.side === "none") { ui.say(`<span class="dot"></span>watching whales`); return null; }
    if (!d.agent && nowMs() - (P.refusedAt[`${d.market}|${d.side}`] || 0) < 60000) return null; // Claude's own retries are not held back
    P.inFlight = d.id; P.halted = false;
    try {
      const r = await placeOrder(d);
      if (!r.placed) P.inFlight = null;
      return r;
    } catch (e) {
      P.inFlight = null;
      if (e.halted) { ui.say(`<span class="dot"></span>Paused <span class="m">· press Esc again to resume</span>`, { kind: "paused" }); return { orderId: null, placed: false, halted: true }; }
      return refuse(d, [e.message]);
    }
  }

  return Object.assign(P, {
    run, poll, closeAll,
    placeOrder: (o) => run(o.market ? o : { id: o.clientId, market: `${o.symbol}/USD`, side: o.side, size: o.size, stop: o.stop, target: o.target, refPrice: o.refPrice ?? o.price, why: "engine order", ts: nowMs() }),
    // executor interface (engine/src/executor/executor.js)
    balance: async () => { const a = readAccount(doc); return { currency: "USD", total: a.equity, available: a.available }; },
    positions: async () => (positionsState(doc) || []).map(({ row, ...p }) => p),
    cancel: async () => ({ ok: false }), // market orders only: there is never a resting order to cancel
    halt: async () => { P.halted = true; return { halted: true }; },
    symbolFor: (asset) => slugForMarket(`${asset}/USD`),
  });
}
