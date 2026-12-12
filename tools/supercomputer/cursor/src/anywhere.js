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
// really shown to a person: has a size, not hidden or see-through, and (onScreen) inside the window and not covered
function shown(e, onScreen = true) {
  const r = e.getBoundingClientRect(); if (!r.width || !r.height) return false;
  const st = getComputedStyle(e); if (st.visibility !== "visible" || +st.opacity < 0.05) return false;
  if (!onScreen) return true;
  if (r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) return false;
  const h = document.elementFromPoint(Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), Math.min(innerHeight - 1, Math.max(0, r.top + r.height / 2)));
  return !!h && (h === e || e.contains(h) || h.contains(e));
}
const esc = (t) => String(t).replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[ch]);
// buttons, tabs, toggles and inputs on screen: what the line can see and use (rule 12: read the page, never guess)
function controls(max = 250) {
  return [...document.querySelectorAll('button,[role="button"],[role="tab"],[role="switch"],[role="checkbox"],input,select,label')].filter(visible).slice(0, max).map(describe);
}
// By words: the EXACT text only, the innermost element only, really shown, and never a guess between two: if the words
// match more than one control the click is refused (GMGN has many "Buy", Hyperliquid's position row has a "Market" close).
const CLICKABLE = 'button,[role="button"],[role="tab"],[role="switch"],[role="option"],[role="menuitem"],label,a,span,div';
function findByText(t, within) {
  const want = String(t || "").replace(/\s+/g, " ").trim().toLowerCase(), root = within ? document.querySelector(within) : document;
  if (!root) throw new Error(`no "${within}" on the page`);
  const hits = [...root.querySelectorAll(CLICKABLE)].filter((e) => txt(e).toLowerCase() === want).filter((e, _, a) => !a.some((o) => o !== e && e.contains(o))).filter((e) => shown(e));
  if (hits.length > 1) throw new Error(`"${t}" matches ${hits.length} controls on the page: give a selector, a point or "within"`);
  return hits[0] || null;
}
// a click inside a list row or a positions table on words that trade or close is refused unless asked for (allowRow)
const DANGER_ZONE = 'table,tr,[role="row"],[class*="position" i],[class*="quick" i],[data-testid*="quick" i]';
function rowGuard(e, c) {
  if (!c.allowRow && e.closest(DANGER_ZONE) && /^(market|limit|reverse|close|buy|sell)\b/i.test(txt(e))) throw new Error(`refused "${txt(e).slice(0, 40)}": it sits in a list or positions row (pass allowRow to mean it)`);
}
// the input that belongs to a label: label for / aria-labelledby / the first real field after the label in the page
const FIELD = 'input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=range]),textarea,[contenteditable="true"]';
function inputFor(l) {
  if (!l) return null;
  if (l.control) return l.control;
  if (l.htmlFor) { const x = document.getElementById(l.htmlFor); if (x) return x; }
  if (l.id) { const x = document.querySelector(`[aria-labelledby~="${CSS.escape(l.id)}"]`); if (x) return x; }
  const inside = l.querySelector(FIELD); if (inside) return inside;
  for (const f of document.querySelectorAll(FIELD)) if (l.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING && visible(f)) return f;
  return null;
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
  try { await u.moveTo(x, y); if (label) u.say(esc(label)); } catch {}
}
// POPUPS (Alex 2026-11-23: "anything that comes on the screen, you must close or go through them, click them as a human"):
// a visible modal, banner or overlay that is NOT a trade confirmation gets its close / dismiss / accept button pressed.
// Trade confirmations are never touched here (their words are refused), the trade code answers those itself.
const POPUP = '[role="dialog"],[role="alertdialog"],[aria-modal="true"],[class*="modal" i],[class*="popup" i],[class*="overlay" i],[class*="cookie" i],[class*="banner" i],[id*="cookie" i]';
const DISMISS = /^(×|✕|x|close|dismiss|got it|ok|okay|accept|accept all|allow all|i agree|agree|continue|no thanks|not now|maybe later|skip|later|understood|confirm and continue)$/i;
const TRADEWORD = /\b(buy|sell|long|short|place|order|trade|close position|withdraw|transfer|deposit)\b/i;
function clearPopups() {
  const out = [];
  for (const box of [...document.querySelectorAll(POPUP)].filter((b) => shown(b))) {
    if (TRADEWORD.test(txt(box).slice(0, 400))) continue; // a trade confirmation: not ours to dismiss
    const btn = [...box.querySelectorAll('button,[role="button"],a,[aria-label]')].find((b) => shown(b) && (DISMISS.test(txt(b).trim()) || /close|dismiss/i.test(b.getAttribute("aria-label") || "")));
    if (btn) { try { press(btn); out.push(txt(box).slice(0, 60) || btn.getAttribute("aria-label")); } catch {} }
  }
  return out;
}
// what really sits on top of an element (a popup over a button means the click would land on the popup)
function covered(e) { const r = e.getBoundingClientRect(); const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return top && top !== e && !e.contains(top) && !top.contains(e) ? top : null; }
async function lookNow() { return new Promise((res) => { try { chrome.runtime.sendMessage({ t: "look", quality: 45 /* CDP, never fronts */ }, (x) => res(x && x.ok ? x.jpeg : null)); } catch { res(null); } }); }

async function run(c) {
  if (c.type === "ping") { const u = ui(); const cs = u && getComputedStyle(u.cur); return { ok: true, build: BUILD, host: HOST, url: location.pathname + location.search, cursor: !!u, seen: !!cs && +cs.opacity > 0.9 && !/grayscale/.test(cs.filter), tabInFront: !document.hidden }; }
  if (c.type === "go") { const to = new URL(String(c.url || ""), location.href); setTimeout(() => location.assign(to.href), 400); return { going: to.href }; } // any page, same tab
  if (c.type === "key") { // one key {key:"Escape"} or a hotkey chord {keys:["Space","q"]} (GMGN instant trade: Space + Q/W/E/R/A/S/D/F)
    const t = c.into && document.activeElement ? document.activeElement : document.body; // hotkeys go to the page, not into a box
    const ks = (Array.isArray(c.keys) ? c.keys : [c.key || "Escape"]).map((k) => { const s = String(k); const key = /^space$/i.test(s) ? " " : s.length === 1 ? s.toLowerCase() : s;
      const code = key === " " ? "Space" : /^[a-z]$/.test(key) ? `Key${key.toUpperCase()}` : /^[0-9]$/.test(key) ? `Digit${key}` : s; return { key, code }; });
    const KC = { " ": 32, Escape: 27, Enter: 13, Tab: 9, ArrowUp: 38, ArrowDown: 40, ArrowLeft: 37, ArrowRight: 39 };
    const has = (re) => ks.some((k) => re.test(k.key)), mods = { ctrlKey: has(/^control$/i), shiftKey: has(/^shift$/i), altKey: has(/^alt$/i), metaKey: has(/^meta$/i) };
    const keys = ks.map((k) => ({ ...k, kc: KC[k.key] ?? (k.key.length === 1 ? k.key.toUpperCase().charCodeAt(0) : 0) }));
    const r = await new Promise((res) => { try { chrome.runtime.sendMessage({ t: "mainKeys", keys, mods, hold: +c.hold || 80, into: !!c.into }, (x) => res(x || { ok: false, error: chrome.runtime.lastError && chrome.runtime.lastError.message })); } catch (e) { res({ ok: false, error: String(e) }); } });
    if (!r.ok) return { error: `keys not pressed: ${r.error}` };
    return { keys: ks.map((k) => k.code), on: describe(t) }; }
  if (c.type === "clear") return { cleared: clearPopups() };
  if (c.type === "look") { const r = await new Promise((res) => { try { chrome.runtime.sendMessage({ t: "look", quality: +c.quality || 50, force: !!c.force }, (x) => res(x || { ok: false, error: chrome.runtime.lastError && chrome.runtime.lastError.message })); } catch (e) { res({ ok: false, error: String(e) }); } }); return r.ok ? { jpeg: r.jpeg } : r; }
  if (c.type === "cdp" || c.type === "eval" || c.type === "reload" || c.type === "shot" || c.type === "tabs") { // see background.js: hands and eyes
    const ask = (m) => new Promise((res) => { try { chrome.runtime.sendMessage(m, (x) => res(x || { ok: false, error: chrome.runtime.lastError && chrome.runtime.lastError.message })); } catch (e) { res({ ok: false, error: String(e) }); } });
    if (c.type === "tabs") return ask({ t: "tabs" });
    if (c.type === "reload") { setTimeout(() => ask({ t: "cdp", method: "Page.reload", params: { ignoreCache: !!c.hard } }), 300); return { reloading: true }; }
    if (c.type === "eval") { const r = await ask({ t: "cdp", method: "Runtime.evaluate", params: { expression: String(c.js || ""), returnByValue: true, awaitPromise: true } }); return r.ok ? { value: r.result && r.result.result && r.result.result.value, exception: r.result && r.result.exceptionDetails && r.result.exceptionDetails.text } : r; }
    if (c.type === "shot") { const r = await ask({ t: "cdp", method: "Page.captureScreenshot", params: { format: "jpeg", quality: +c.quality || 45, ...(c.clip ? { clip: { ...c.clip, scale: 1 } } : {}) } }); return r.ok ? { jpeg: r.result.data } : r; }
    return ask({ t: "cdp", method: c.method, params: c.params });
  }
  if (c.type === "front" || c.type === "show") { // front: bring this tab forward; show: front + glide the cursor to a thing, no click
    const r = await new Promise((res) => { try { chrome.runtime.sendMessage({ t: "front", force: !!c.force }, (x) => res(x || { ok: false, error: chrome.runtime.lastError && chrome.runtime.lastError.message })); } catch (e) { res({ ok: false, error: String(e) }); } });
    if (c.type === "front") return { front: !!r.ok, error: r.error, skipped: r.skipped };
    await new Promise((z) => setTimeout(z, 600)); // let the page paint once it is in front
    const e = c.selector ? [...document.querySelectorAll(c.selector)].find((x) => shown(x, false)) : c.text ? findByText(String(c.text), c.within) : null;
    if (!e) return { front: !!r.ok, error: `nothing to show for ${c.selector || c.text}` };
    try { e.scrollIntoView({ block: "center", inline: "nearest" }); } catch {}
    await glide(e, c.label || txt(e).slice(0, 40)); return { front: !!r.ok, shown: describe(e) };
  }
  if (c.type === "controls") return { url: location.pathname, controls: controls(+c.max || 250) };
  if (c.type === "query") return { url: location.pathname, els: [...document.querySelectorAll(c.selector || "input")].slice(0, +c.max || 40).map(describe) };
  if (c.type === "click") { // by selector, by exact text, or by screen point {point:[x,y]} (the element there; it must read as c.expect if given)
    const x = c.point && +c.point[0], y = c.point && +c.point[1];
    let e = c.point ? document.elementFromPoint(x, y) : c.selector ? document.querySelector(c.selector) : findByText(c.text, c.within);
    if (e && c.point) {
      if (e.tagName === "IFRAME") return { error: `the point ${c.point} is inside an embedded frame (a chart?): the cursor cannot click there` };
      const t = e.closest('button,[role="button"],[role="tab"],a,label,input'); if (t) e = t;
      const r = e.getBoundingClientRect(); if (x < r.left || x > r.right || y < r.top || y > r.bottom) return { error: `the point ${c.point} is not inside "${txt(e).slice(0, 40)}"` };
    }
    if (e && c.expect && txt(e).toLowerCase() !== String(c.expect).trim().toLowerCase()) return { error: `that is "${txt(e).slice(0, 60)}", not "${c.expect}"`, found: describe(e) };
    if (e) rowGuard(e, c);
    let cleared = [];
    if (!e || covered(e)) { cleared = clearPopups(); if (cleared.length) { await wait(400); if (!e && !c.point) e = c.selector ? document.querySelector(c.selector) : findByText(c.text, c.within); } }
    if (!e) return { error: `no "${c.text || c.selector}" on the page`, cleared, controls: controls(120), jpeg: c.look === false ? undefined : await lookNow() };
    await glide(e, c.label || txt(e).slice(0, 40)); const sell = /sell|short/i.test(txt(e)); if (UI && /place-and-modify|side-control/.test(e.getAttribute("data-name") || "")) UI.ripple(sell ? "sell" : "buy");
    press(e); await wait(+c.wait || 500);
    // CHECK IT WENT THROUGH (Alex: "always check if your trade goes through … otherwise see what's going on on the page"):
    // with verify = a selector or exact text that must appear after the click, wait up to 6 s; if it never does, clear popups,
    // and answer with what the page shows (dialog texts + a picture) instead of a silent "clicked".
    if (c.verify) {
      const ok = () => { try { return c.verify.startsWith("text:") ? findByText(c.verify.slice(5)) : [...document.querySelectorAll(c.verify)].find((x) => shown(x, false)); } catch { return null; } };
      let v = null; for (let i = 0; i < 30 && !(v = ok()); i++) await wait(200);
      if (!v) { const pops = [...document.querySelectorAll(POPUP)].filter((b) => shown(b)).map((b) => txt(b).slice(0, 160)); cleared = cleared.concat(clearPopups());
        return { clicked: describe(e), verified: false, popups: pops, cleared, jpeg: await lookNow() }; }
      return { clicked: describe(e), verified: true, cleared };
    }
    return { clicked: describe(e), cleared, controls: controls(120) };
  }
  if (c.type === "fill") { // by CSS selector, or by the visible label text next to an input
    let e = c.selector ? document.querySelector(c.selector) : null;
    if (!e && c.label) e = inputFor(findByText(c.label, c.within));
    if (e && (e.readOnly || e.disabled)) return { error: `the box for ${c.selector || c.label} is read-only or disabled` };
    if (!e) return { error: `no input for ${c.selector || c.label}`, controls: controls(120) };
    await glide(e, c.label || String(c.value));
    if (e.isContentEditable) { // chat boxes (Grok, ChatGPT…): select what is there and insert, the way the editor expects typing
      e.focus(); const sel = getSelection(), r = document.createRange(); r.selectNodeContents(e); sel.removeAllRanges(); sel.addRange(r);
      if (!document.execCommand("insertText", false, String(c.value))) e.textContent = String(c.value); e.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: String(c.value) }));
    } else setValue(e, String(c.value));
    await wait(400); const now = (e.isContentEditable ? e.innerText : e.value || "").trim();
    const want = String(c.value).trim(), num = (v) => parseFloat(String(v).replace(/[^0-9.\-]/g, ""));
    const stuck = now === want || (!isNaN(num(want)) && Math.abs(num(now) - num(want)) <= Math.abs(num(want)) * 1e-9 + 1e-12) || (e.isContentEditable && now.includes(want));
    if (!stuck) return { error: `typed "${want}" but the box shows "${now.slice(0, 60)}"`, filled: describe(e) };
    return { filled: { ...describe(e), value: now.slice(0, 200) } };
  }
  if (c.type === "read") { // the whole text of an element (Grok's last answer): {selector, last:true, max}
    const all = [...document.querySelectorAll(c.selector || "main")].filter((x) => shown(x, false)), e = c.last ? all[all.length - 1] : all[0];
    if (!e) return { error: `no "${c.selector}" on the page`, count: 0 };
    const full = e.innerText || e.textContent || "", max = +c.max || 8000;
    return { count: all.length, length: full.length, truncated: full.length > max, text: full.slice(0, max) };
  }
  if (c.type === "say") { SIG && SIG.say(String(c.text || "")); return { ok: !!SIG }; }
  return { error: `unknown command ${c.type} here (${HOST})` };
}

// Alex: "the widget will be available everywhere … you will be able to drift everywhere". The whale cards and the mini bar
// show on every page, and the same agent line answers on every tab (build 702+).
function miniBar() {
  const h = document.createElement("div"); h.id = "sc-mini"; document.documentElement.appendChild(h);
  const r = h.attachShadow({ mode: "open" });
  r.innerHTML = `<style>:host{all:initial}.b{position:fixed;left:16px;bottom:16px;z-index:2147483600;display:flex;align-items:center;gap:8px;padding:7px 12px;border-radius:999px;background:rgba(28,28,30,.72);backdrop-filter:blur(20px) saturate(180%);-webkit-backdrop-filter:blur(20px) saturate(180%);border:1px solid rgba(255,255,255,.12);color:#f5f5f7;font:12px -apple-system,BlinkMacSystemFont,"SF Pro Text",sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.35);cursor:default;user-select:none}.d{width:8px;height:8px;border-radius:50%;background:#2ee07a;box-shadow:0 0 8px #2ee07a}.m{color:rgba(245,245,247,.55)}.x{margin-left:4px;color:rgba(245,245,247,.45);cursor:pointer}</style><div class="b"><span class="d"></span><b>Supercomputer X</b><span class="m">drifting · whales live · build ${BUILD}</span><span class="x" title="hide on this site">×</span></div>`;
  r.querySelector(".x").addEventListener("click", () => { h.remove(); try { localStorage.setItem("sc-mini-hidden", "1"); } catch {} });
  try { if (localStorage.getItem("sc-mini-hidden") === "1") h.remove(); } catch {}
}
let SIG = null;
if (!window.__scAnywhere && window.top === window) {
  window.__scAnywhere = true;
  // Whale cards and the mini bar only on the trading sites (Alex, 23 Nov 2026: "take the whale notifications off my YouTube
  // screen"). The agent line stays on every tab.
  if (/(^|\.)(tradingview\.com|hyperliquid\.xyz|kraken\.com)$/.test(HOST)) { try { SIG = startSignals(); } catch {} try { miniBar(); } catch {} }
  startLine({ host: HOST, build: BUILD, run, ...(CONFIG.lineBase ? { base: CONFIG.lineBase } : {}) }); // the same line on every tab (Alex: "the same cursor works on every tab and you just command it")
  // the background relays page commands here by tab id (bridge.js), so two tabs on one host can each be addressed
  chrome.runtime.onMessage.addListener((m, _s, reply) => { if (!m || m.t !== "run" || !m.c) return; Promise.resolve().then(() => run(m.c)).then(reply, (e) => reply({ error: String((e && e.message) || e) })); return true; });
  // build 857: a page that embeds TradingView's charting library (its frame) gets the X Scalper signals too: the background
  // injects the served page agent here. Looked for during the first minute (charts load late).
  let looks = 0; const lookChart = setInterval(() => {
    if (++looks > 30) return clearInterval(lookChart);
    if (document.querySelector('iframe[id^="tradingview_"], iframe[src*="charting_library"], iframe[src*="tradingview"]')) { clearInterval(lookChart); try { chrome.runtime.sendMessage({ t: "chartHere" }); } catch {} }
  }, 2000);
}
