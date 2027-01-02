// ΑΠΟΛΛΩΝ
// Reads Kraken's page. Selectors are the ones found on the REAL pro.kraken.com order form (STATUS.md); label text is
// used next to them so a moved field is found by what it says, not by position.
import { num, qtyUnit, sideOf, parseSubmit, parsePnl, parseLossLine, parseLeverage, pageOf, parsePositions, isForbidden } from "../lib/parse.js";

// Page map: the words Kraken shows, as regex sources. Defaults here; a newer map is fetched from the office worker
// (cursor-map.json) on every load and every minute, so a reading fix never needs a new build (Alex, 2026-11-22).
export const MAP = {
  submit: "^(long|short) \\((buy|sell)\\)", buy: "^buy$", sell: "^sell$", market: "^market$", limit: "^limit$",
  quantity: "^quantity$", takeProfit: "^take profit\\b(?!.*%)", stopLoss: "^stop loss\\b(?!.*%)", tpsl: "^TP\\/SL$",
  units: "^(USD|USDC|BTC|XBT|ETH|SOL|XRP|GOLD|XAU|OZ|AAVE|DOGE|ADA)$",
  equity: "^(account )?(equity|account value|portfolio value):?$", available: "^available (to trade|margin|balance)?:?$",
  dayStart: "^(day start balance|starting daily balance|daily start):?$", balance: "^balance:?$",
  headerMoney: "^[\\d,]+\\.\\d{2}\\s*USD$",
};
export function applyMap(m) { if (m && typeof m === "object") for (const k of Object.keys(MAP)) if (typeof m[k] === "string") { try { new RegExp(m[k]); MAP[k] = m[k]; } catch {} } }
const R = (k) => new RegExp(MAP[k], "i");
const txt = (el) => (el ? (el.innerText ?? el.textContent ?? "").replace(/\s+/g, " ").trim() : "");
const visible = (el) => { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };

export function orderForm(doc = document) {
  const tab = doc.querySelector('[data-testid="buy-tab"]');
  if (tab) return tab.closest("form") || tab.parentElement?.parentElement;
  // Prop page (no data-testids): the submit button reads "Long (buy) X" / "Short (sell) X"; the form is its nearest
  // ancestor that also holds a Quantity field and Buy + Sell tabs.
  const sub = [...doc.querySelectorAll('button, [role="button"]')].find((b) => R("submit").test(txt(b)) && visible(b));
  for (let n = sub && sub.parentElement; n && n !== doc.body; n = n.parentElement) {
    if (n.querySelector("input") && byText(n, R("buy")) && byText(n, R("sell")) && R("quantity").source.replace(/[\^$]/g, "") && new RegExp(MAP.quantity.replace(/[\^$]/g, ""), "i").test(txt(n))) return n;
  }
  return null;
}
// Prop page: the unit is the text on the toggle beside the field ("$ USD"), not in the label
export function unitNear(input) {
  for (let n = input && input.parentElement, i = 0; n && i < 4; n = n.parentElement, i++) {
    const leaf = [...n.querySelectorAll("span, div, button, p")].filter((e) => e.children.length === 0 && visible(e)).map((e) => txt(e).toUpperCase()).find((t) => R("units").test(t));
    if (leaf) return leaf;
  }
  return null;
}
// Market orders have no price field: Kraken shows "Market price ≈ 60,183.3" in the form
export function marketPrice(f) {
  const m = txt(f).match(/market price\s*(?:usd)?\s*[≈~]?\s*([\d,]+(?:\.\d+)?)/i);
  return m ? num(m[1]) : null;
}
// smallest visible clickable whose own text matches
export function byText(root, re) {
  return [...root.querySelectorAll('button, [role="tab"], [role="button"], a, label')].filter((b) => visible(b) && re.test(txt(b))).sort((a, b) => txt(a).length - txt(b).length)[0] || null;
}
// the input that belongs to a caption: walk up from the caption until an ancestor holds exactly one text input
export function inputNear(root, re) {
  const cap = [...root.querySelectorAll("span, div, label, p")].find((e) => e.children.length === 0 && re.test(txt(e)));
  for (let n = cap; n && n !== root.parentElement; n = n.parentElement) {
    const ins = [...n.querySelectorAll('input:not([type="checkbox"]):not([type="radio"]):not([type="range"])')].filter(visible);
    if (ins.length === 1) return ins[0];
    if (ins.length > 1) return null;
  }
  return null;
}
// compact outline of the order form area, for the report Alex never has to read
export function outline(doc = document, max = 9000, whole = false) {
  const sub = [...doc.querySelectorAll('button, [role="button"]')].find((b) => /^(long|short) \((buy|sell)\)/i.test(txt(b)));
  let root = orderForm(doc); if (!root) { root = sub; for (let i = 0; root && i < 7; i++) root = root.parentElement; }
  root = whole ? doc.body : root || doc.body; const out = [];
  const walk = (n, d) => { if (out.join("\n").length > max || d > 14) return;
    const a = (k) => n.getAttribute && n.getAttribute(k);
    const own = [...n.childNodes].filter((c) => c.nodeType === 3).map((c) => c.textContent.trim()).join(" ").slice(0, 40);
    const tag = n.tagName.toLowerCase(), attrs = ["role", "type", "name", "data-testid", "aria-label", "aria-selected", "aria-pressed", "aria-checked", "data-state"].map((k) => a(k) != null ? `${k}=${a(k)}` : "").filter(Boolean).join(" ");
    if (attrs || own || ["input", "button", "label"].includes(tag)) out.push(`${"  ".repeat(d)}<${tag} ${attrs}>${own}`);
    for (const c of n.children) walk(c, d + 1); };
  walk(root, 0); return out.join("\n").slice(0, max);
}

// input whose <label> text starts with one of the words (label[for] or wrapping label)
export function inputByLabel(root, re) {
  for (const lab of root.querySelectorAll("label")) {
    if (!re.test(txt(lab))) continue;
    const id = lab.getAttribute("for");
    const el = (id && root.querySelector(`#${CSS.escape(id)}`)) || lab.querySelector("input");
    if (el && el.tagName === "INPUT" && el.type !== "checkbox") return el;
  }
  return null;
}

export function els(doc = document) {
  const f = orderForm(doc); if (!f) return null;
  const q = (s) => f.querySelector(s);
  const tpsl = q('label[aria-label="TP/SL"]') || [...f.querySelectorAll("label")].find((l) => R("tpsl").test(txt(l)));
  const submit = [...f.querySelectorAll('button, a, [role="button"]')].reverse().find((b) => visible(b) && (b.type === "submit" || parseSubmit(txt(b)).trade || /sign ?up|log ?in/i.test(txt(b)))) || null;
  return {
    form: f,
    buy: q('[data-testid="buy-tab"]') || byText(f, R("buy")), sell: q('[data-testid="sell-tab"]') || byText(f, R("sell")),
    market: q('[data-testid="market-order-tab"]') || byText(f, R("market")), limit: q('[data-testid="limit-order-tab"]') || byText(f, R("limit")),
    qty: q('[data-testid="quantity-input"]') || q('input[name="volume"]') || inputNear(f, R("quantity")),
    qtyLabel: q('[data-testid="quantity-label"]'),
    qtyToggle: q('[data-testid="quantity-unit-toggle"]') || [...f.querySelectorAll("button")].find((b) => /^(usd|switch unit|toggle unit)/i.test(b.getAttribute("aria-label") || "")) || null,
    price: q('input[name="price"]'),
    tpslLabel: tpsl, tpslBox: tpsl ? tpsl.querySelector('input[type="checkbox"]') : null,
    tpslMode: q('button[aria-label^="TP/SL"]') || q('[role="tablist"][aria-label^="TP/SL"]'),
    tp: inputByLabel(f, /^take profit( at)?\b(?!.*%)/i) || q('input[name="attachedOrders.0.price"]') || inputNear(f, R("takeProfit")),
    sl: inputByLabel(f, /^stop loss( at)?\b(?!.*%)/i) || q('input[name="attachedOrders.1.price"]') || inputNear(f, R("stopLoss")),
    submit,
  };
}

// What the form shows right now. Values are what Kraken rendered into the inputs, read back, not what we typed.
export const isOn = (b) => !!b && (b.getAttribute("aria-selected") === "true" || b.getAttribute("aria-pressed") === "true" || b.getAttribute("aria-checked") === "true" || b.getAttribute("data-state") === "active" || b.getAttribute("data-state") === "on" || b.getAttribute("data-active") === "true");
export function readForm(doc = document, loc = location) {
  const E = els(doc); if (!E) return null;
  const sel = (b) => isOn(b);
  const f = E.form; const ftext = txt(f);
  // Kraken's own P&L for the TP/SL: "Estimated P&L: +$a / -$b" (spot and futures, read live) or a "Loss $x" line (Prop)
  let loss = null, profit = null;
  const pnlLab = [...f.querySelectorAll("span, div")].find((s) => /^Estimated P&L:?$/i.test(txt(s)) && s.children.length === 0);
  if (pnlLab) { const box = pnlLab.nextElementSibling; const p = parsePnl(box ? [...box.querySelectorAll("span")].map(txt) : []); loss = p.loss; profit = p.profit; }
  if (loss == null) loss = parseLossLine(ftext);
  const levEl = [...f.querySelectorAll('button[aria-label="Custom leverage"], [data-testid="leverage"]')][0];
  const sub = E.submit ? parseSubmit(txt(E.submit)) : { trade: false, text: "" };
  return {
    page: pageOf(loc.pathname),
    side: sel(E.buy) ? "buy" : sel(E.sell) ? "sell" : null,
    sideWord: sel(E.buy) ? txt(E.buy) : sel(E.sell) ? txt(E.sell) : null,
    orderType: sel(E.market) ? "market" : sel(E.limit) ? "limit" : null,
    qty: E.qty ? num(E.qty.value) : null,
    qtyUnit: qtyUnit(txt(E.qtyLabel)) || unitNear(E.qty),
    price: (E.price && num(E.price.value)) || (inputNear(E.form, /^market price$/i) && num(inputNear(E.form, /^market price$/i).value)) || marketPrice(E.form),
    tpsl: !!(E.tpslBox && E.tpslBox.checked),
    tpslMode: E.tpslMode ? (E.tpslMode.getAttribute("role") === "tablist" ? txt([...E.tpslMode.querySelectorAll('[role="tab"]')].find(isOn)) : txt(E.tpslMode)) : null,
    tp: E.tp ? num(E.tp.value) : null,
    sl: E.sl ? num(E.sl.value) : null,
    loss, profit,
    lev: parseLeverage(levEl ? txt(levEl) : "") ?? levFromPage(doc),
    submit: { ...sub, enabled: !!E.submit && sub.trade && !E.submit.disabled && E.submit.getAttribute("aria-disabled") !== "true" && !isForbidden(sub.text, E.submit.getAttribute("href")) },
  };
}

// "GOLD 5x" on the Prop header (Alex's screen) — the market's leverage cap.
function levFromPage(doc) {
  const m = (doc.title || "").match(/\b(\d+)x\b/); if (m) return +m[1];
  for (const el of doc.querySelectorAll('[data-testid*="leverage"], [aria-label*="everage"]')) { const v = parseLeverage(txt(el)); if (v) return v; }
  return null;
}

// "Equity $4,987.20" / "Available to trade $9,400.00": the value printed next to a label, anywhere on the page.
export function labelValue(doc, re) {
  const all = doc.querySelectorAll("span, div, dt, th, td, label, p");
  for (const el of all) {
    if (el.children.length > 2) continue;
    const t = txt(el); if (!re.test(t) || t.length > 40) continue;
    const own = t.replace(re, ""); const v1 = num(own); if (v1 != null && /\d/.test(own)) return v1;
    let sib = el.nextElementSibling; for (let i = 0; i < 2 && sib; i++, sib = sib.nextElementSibling) { const v = num(txt(sib)); if (v != null) return v; }
    const par = el.parentElement; if (par && par.children.length <= 4) { const rest = txt(par).replace(t, ""); const v = num(rest); if (v != null) return v; }
  }
  return null;
}
// Prop page (live, 2026-11-22): no "Equity" label; the account balance is a button at the top ("4,951.38 USD").
// The topmost button reading as money outside the order form is the account balance.
export function headerBalance(doc = document) {
  const form = orderForm(doc), re = R("headerMoney");
  const c = [...doc.querySelectorAll('button, [role="button"]')].filter((b) => !(form && form.contains(b)) && re.test(txt(b)));
  if (!c.length) return null;
  c.sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
  return num(txt(c[0]));
}
export function readAccount(doc = document) {
  return {
    equity: labelValue(doc, R("equity")) ?? headerBalance(doc),
    available: labelValue(doc, R("available")),
    dayStartBalance: labelValue(doc, R("dayStart")),
    balance: labelValue(doc, R("balance")) ?? headerBalance(doc),
  };
}

// Positions widget: a <table> or an ARIA grid whose header has a market and a size column.
export function positionsTables(doc = document) {
  const out = [];
  for (const t of doc.querySelectorAll('table, [role="table"], [role="grid"]')) {
    let rows = [...t.querySelectorAll('tr, [role="row"]')].map((r) => ({ el: r, cells: [...r.querySelectorAll('th, td, [role="columnheader"], [role="cell"], [role="gridcell"]')].map(txt) }));
    rows = rows.filter((r) => r.cells.length);
    if (rows.length && /market|symbol|contract/i.test(rows[0].cells.join(" ")) && /size|quantity/i.test(rows[0].cells.join(" "))) out.push({ table: t, rows });
  }
  return out;
}
export function readPositions(doc = document) {
  const res = [];
  for (const { rows } of positionsTables(doc)) {
    const parsed = parsePositions(rows.map((r) => r.cells));
    let k = 0;
    for (const r of rows.slice(1)) { const p = parsed[k]; if (p && r.cells.join("|").includes(p.symbol)) { res.push({ ...p, row: r.el }); k++; } }
  }
  return res;
}
// null = cannot tell (no Positions table and no "no positions" text on screen); [] = none open.
export function positionsState(doc = document) {
  if (positionsTables(doc).length) return readPositions(doc);
  for (const el of doc.querySelectorAll("div, span, p, td")) if (el.children.length === 0 && /^no (open )?positions( yet)?\.?$/i.test(txt(el)) && visible(el)) return [];
  return null;
}
// The layout tab "Positions" in Kraken's bottom panel (a flexlayout tab, found live signed out).
export function positionsTab(doc = document) {
  return [...doc.querySelectorAll('[data-layout-path*="/tb"]')].find((t) => /^positions$/i.test(txt(t))) || null;
}
// A react-aria select (TP/SL "Simple"/"Risk-Reward", "Price USD"/"Entry distance %"): its open listbox options.
export function listOptions(doc = document) { return [...doc.querySelectorAll('[role="option"]')].filter(visible); }

// The close button inside one position row (Kraken's own), never anything else.
export function closeButtonFor(row) {
  if (!row) return null;
  return [...row.querySelectorAll("button, [role=button]")].find((b) => /^(close|market close|close position)$/i.test(txt(b) || b.getAttribute("aria-label") || "")) || null;
}
// A confirmation dialog Kraken may show after submit / close.
export function openDialog(doc = document) {
  return [...doc.querySelectorAll('[role="dialog"], [role="alertdialog"], dialog[open]')].find(visible) || null;
}
export const textOf = txt;
