// ΑΠΟΛΛΩΝ
// The supercomputer on TradingView and Hyperliquid (Alex 2026-11-22: "make him able to go on TradingView … so we can
// train for one day on paper"). Here it has no autopilot pilot (that one is Kraken-only, with its money guard): it has
// the whale signal cards and the agent line, so Claude can read the page and drive the paper-trading panel step by step
// (click by words, fill an input, read back). Commands are addressed by host, so a Kraken command never lands here.
import { startSignals } from "./page/signals.js";
import { setValue, press } from "./page/hands.js";

const AGENT = "https://daytrader.gardenbuddystore.workers.dev/agent";
const HOST = location.host;
const txt = (e) => (e.innerText || e.textContent || e.getAttribute("aria-label") || "").replace(/\s+/g, " ").trim();
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

function describe(e) {
  const r = e.getBoundingClientRect();
  return { tag: e.tagName.toLowerCase(), text: txt(e).slice(0, 160), aria: e.getAttribute("aria-label"), role: e.getAttribute("role"), testid: e.getAttribute("data-name") || e.getAttribute("data-testid"), value: "value" in e ? String(e.value).slice(0, 60) : undefined, checked: e.type === "checkbox" ? e.checked : undefined, rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] };
}
const visible = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
// buttons, tabs, toggles and inputs on screen: what the line can see and use (rule 12: read the page, never guess)
function controls(max = 250) {
  return [...document.querySelectorAll('button,[role="button"],[role="tab"],[role="switch"],[role="checkbox"],input,select,label')].filter(visible).slice(0, max).map(describe);
}
function findByText(t) {
  const want = String(t || "").replace(/\s+/g, " ").trim().toLowerCase();
  const all = [...document.querySelectorAll('button,[role="button"],[role="tab"],[role="switch"],[role="option"],[role="menuitem"],label,a,span,div')].filter(visible);
  return all.find((e) => txt(e).toLowerCase() === want && e.children.length <= 3) || all.find((e) => txt(e).toLowerCase().startsWith(want) && e.children.length <= 3) || null;
}
async function run(c) {
  if (c.type === "ping") return { ok: true, host: HOST, url: location.pathname + location.search };
  if (c.type === "controls") return { url: location.pathname, controls: controls(+c.max || 250) };
  if (c.type === "query") return { url: location.pathname, els: [...document.querySelectorAll(c.selector || "input")].slice(0, +c.max || 40).map(describe) };
  if (c.type === "click") {
    const e = c.selector ? document.querySelector(c.selector) : findByText(c.text);
    if (!e) return { error: `no "${c.text || c.selector}" on the page`, controls: controls(120) };
    press(e); await wait(+c.wait || 500); return { clicked: describe(e), controls: controls(120) };
  }
  if (c.type === "fill") { // by CSS selector, or by the visible label text next to an input
    let e = c.selector ? document.querySelector(c.selector) : null;
    if (!e && c.label) { const l = findByText(c.label); const box = l && (l.closest("div") || l.parentElement); e = box && (box.querySelector("input") || box.parentElement?.querySelector("input")); }
    if (!e) return { error: `no input for ${c.selector || c.label}`, controls: controls(120) };
    setValue(e, String(c.value)); await wait(400); return { filled: describe(e) };
  }
  if (c.type === "say") { SIG && SIG.say(String(c.text || "")); return { ok: !!SIG }; }
  return { error: `unknown command ${c.type} here (${HOST})` };
}

let SIG = null;
if (!window.__scAnywhere) {
  window.__scAnywhere = true;
  try { SIG = startSignals(); } catch {}
  setInterval(async () => {
    try {
      const c = await (await fetch(`${AGENT}/next?host=${encodeURIComponent(HOST)}`)).json(); if (!c) return;
      let out; try { out = await run(c); } catch (e) { out = { error: String((e && e.message) || e) }; }
      await fetch(`${AGENT}/result`, { method: "POST", body: JSON.stringify({ id: c.id, type: c.type, host: HOST, ...out }) });
    } catch {}
  }, 2000);
}
