// ΑΠΟΛΛΩΝ
// The supercomputer on TradingView and Hyperliquid (Alex 2026-11-22: "make him able to go on TradingView … so we can
// train for one day on paper"). Here it has no autopilot pilot (that one is Kraken-only, with its money guard): it has
// the whale signal cards and the agent line, so Claude can read the page and drive the paper-trading panel step by step
// (click by words, fill an input, read back). Commands are addressed by host, so a Kraken command never lands here.
import { startSignals } from "./page/signals.js";
import { Overlay } from "./page/overlay.js";
import { setValue, press } from "./page/hands.js";
import { CONFIG } from "./config.js";
import { startLine } from "./page/line.js";
const BUILD = CONFIG.build;


const HOST = location.host;
const txt = (e) => (e.innerText || e.textContent || e.getAttribute("aria-label") || "").replace(/\s+/g, " ").trim();
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

function describe(e) {
  const r = e.getBoundingClientRect();
  return { tag: e.tagName.toLowerCase(), text: txt(e).slice(0, 160), href: e.getAttribute("href") || undefined, aria: e.getAttribute("aria-label"), role: e.getAttribute("role"), testid: e.getAttribute("data-name") || e.getAttribute("data-testid"), value: "value" in e ? String(e.value).slice(0, 60) : undefined, checked: e.type === "checkbox" ? e.checked : undefined, rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] };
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
// Alex: "there is no cursor, the most important part": the same glass cursor as on Kraken glides to every control
// before it is pressed or typed into, with a label pill. Only the cursor layer is used here (no autopilot bar).
let UI = null;
function ui() {
  if (UI) return UI;
  // The Overlay starts in Kraken's STOPPED look (grey, 55% opacity, hidden), which vanished on TradingView's white chart
  // (Alex 2026-11-22, build 702: "i dont see the cursor"). Off Kraken there is no autopilot to be stopped: the cursor is
  // always the live blue glass one, shown from the first command.
  try { UI = new Overlay({ build: BUILD, onPause() {}, onResume() {}, onStop() {}, onStopClose() {}, withdrawUrl: () => location.href }); UI.$(".bar").style.display = "none"; UI.cur.classList.remove("paused", "hidden"); }
  catch (e) { UI = null; report(`cursor did not start on ${HOST}: ${e && e.message}`); }
  return UI;
}
function report(message) { try { fetch("https://daytrader.gardenbuddystore.workers.dev/diag", { method: "POST", body: JSON.stringify({ at: Date.now(), message: `build ${BUILD} · ${message}`.slice(0, 1990) }) }); } catch {} }
async function glide(e, label) {
  const u = ui(); if (!u || !e) return;
  const r = e.getBoundingClientRect(); const x = r.left + r.width / 2, y = r.top + r.height / 2;
  try { await u.moveTo(x, y); if (label) u.say(label); } catch {}
}
async function run(c) {
  if (c.type === "ping") { const u = ui(); const cs = u && getComputedStyle(u.cur); return { ok: true, build: BUILD, host: HOST, url: location.pathname + location.search, cursor: !!u, seen: !!cs && +cs.opacity > 0.9 && !/grayscale/.test(cs.filter), tabInFront: !document.hidden }; }
  if (c.type === "go") { const to = new URL(String(c.url || ""), location.href); setTimeout(() => location.assign(to.href), 400); return { going: to.href }; } // any page, same tab
  if (c.type === "key") { // one key {key:"Escape"} or a hotkey chord {keys:["Space","q"]} (GMGN instant trade: Space + Q/W/E/R/A/S/D/F)
    const t = document.activeElement && document.activeElement !== document.body ? document.activeElement : document.body;
    const ks = (Array.isArray(c.keys) ? c.keys : [c.key || "Escape"]).map((k) => { const s = String(k); const key = /^space$/i.test(s) ? " " : s.length === 1 ? s.toLowerCase() : s;
      const code = key === " " ? "Space" : /^[a-z]$/.test(key) ? `Key${key.toUpperCase()}` : /^[0-9]$/.test(key) ? `Digit${key}` : s; return { key, code }; });
    const ev = (type, k) => t.dispatchEvent(new KeyboardEvent(type, { key: k.key, code: k.code, bubbles: true, cancelable: true, composed: true }));
    for (const k of ks) ev("keydown", k); await wait(+c.hold || 80); for (const k of [...ks].reverse()) ev("keyup", k);
    return { keys: ks.map((k) => k.code), on: describe(t) }; }
  if (c.type === "controls") return { url: location.pathname, controls: controls(+c.max || 250) };
  if (c.type === "query") return { url: location.pathname, els: [...document.querySelectorAll(c.selector || "input")].slice(0, +c.max || 40).map(describe) };
  if (c.type === "click") { // by selector, by exact text, or by screen point {point:[x,y]} (the element there; it must read as c.expect if given)
    let e = c.point ? document.elementFromPoint(+c.point[0], +c.point[1]) : c.selector ? document.querySelector(c.selector) : findByText(c.text);
    if (e && c.point) e = e.closest('button,[role="button"],a,label,input') || e;
    if (e && c.expect && !txt(e).toLowerCase().includes(String(c.expect).toLowerCase())) return { error: `at ${c.point} is "${txt(e).slice(0, 60)}", not "${c.expect}"`, found: describe(e) };
    if (!e) return { error: `no "${c.text || c.selector}" on the page`, controls: controls(120) };
    await glide(e, c.label || txt(e).slice(0, 40)); const sell = /sell|short/i.test(txt(e)); if (UI && /place-and-modify|side-control/.test(e.getAttribute("data-name") || "")) UI.ripple(sell ? "sell" : "buy");
    press(e); await wait(+c.wait || 500); return { clicked: describe(e), controls: controls(120) };
  }
  if (c.type === "fill") { // by CSS selector, or by the visible label text next to an input
    let e = c.selector ? document.querySelector(c.selector) : null;
    if (!e && c.label) { const l = findByText(c.label); const box = l && (l.closest("div") || l.parentElement); e = box && (box.querySelector("input") || box.parentElement?.querySelector("input")); }
    if (!e) return { error: `no input for ${c.selector || c.label}`, controls: controls(120) };
    await glide(e, c.label || String(c.value));
    if (e.isContentEditable) { // chat boxes (Grok, ChatGPT…): select what is there and insert, the way the editor expects typing
      e.focus(); const sel = getSelection(), r = document.createRange(); r.selectNodeContents(e); sel.removeAllRanges(); sel.addRange(r);
      if (!document.execCommand("insertText", false, String(c.value))) e.textContent = String(c.value); e.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: String(c.value) }));
    } else setValue(e, String(c.value));
    await wait(400); return { filled: { ...describe(e), value: (e.isContentEditable ? e.innerText : e.value || "").slice(0, 200) } };
  }
  if (c.type === "read") { // the whole text of an element (Grok's last answer): {selector, last:true, max}
    const all = [...document.querySelectorAll(c.selector || "main")].filter(visible), e = c.last ? all[all.length - 1] : all[0];
    if (!e) return { error: `no "${c.selector}" on the page`, count: 0 };
    return { count: all.length, text: (e.innerText || e.textContent || "").slice(0, +c.max || 8000) };
  }
  if (c.type === "say") { SIG && SIG.say(String(c.text || "")); return { ok: !!SIG }; }
  return { error: `unknown command ${c.type} here (${HOST})` };
}

// Alex: "the widget will be available everywhere … you will be able to drift everywhere". The whale cards and the mini bar
// show on every page, and the same agent line answers on every tab (build 702+).
function miniBar() {
  const h = document.createElement("div"); h.id = "sc-mini"; document.documentElement.appendChild(h);
  const r = h.attachShadow({ mode: "open" });
  r.innerHTML = `<style>:host{all:initial}.b{position:fixed;left:16px;bottom:16px;z-index:2147483600;display:flex;align-items:center;gap:8px;padding:7px 12px;border-radius:999px;background:rgba(28,28,30,.72);backdrop-filter:blur(20px) saturate(180%);-webkit-backdrop-filter:blur(20px) saturate(180%);border:1px solid rgba(255,255,255,.12);color:#f5f5f7;font:12px -apple-system,BlinkMacSystemFont,"SF Pro Text",sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.35);cursor:default;user-select:none}.d{width:8px;height:8px;border-radius:50%;background:#0a84ff;box-shadow:0 0 8px #0a84ff}.m{color:rgba(245,245,247,.55)}.x{margin-left:4px;color:rgba(245,245,247,.45);cursor:pointer}</style><div class="b"><span class="d"></span><b>supercomputer</b><span class="m">drifting · whales live · build ${BUILD}</span><span class="x" title="hide on this site">×</span></div>`;
  r.querySelector(".x").addEventListener("click", () => { h.remove(); try { localStorage.setItem("sc-mini-hidden", "1"); } catch {} });
  try { if (localStorage.getItem("sc-mini-hidden") === "1") h.remove(); } catch {}
}
let SIG = null;
if (!window.__scAnywhere && window.top === window) {
  window.__scAnywhere = true;
  try { SIG = startSignals(); } catch {}
  try { miniBar(); } catch {}
  startLine({ host: HOST, build: BUILD, run }); // the same line on every tab (Alex: "the same cursor works on every tab and you just command it")
}
