// ΑΠΟΛΛΩΝ
// Content script on pro.kraken.com: the drawn glass cursor, the widget, Esc, and the pilot. It acts only on the two
// trade pages (/app/trade/<x> and /prop/account/<id>/trade/<x>); on any other Kraken page it does nothing at all.
import { CONFIG } from "./config.js";
import { pageOf } from "./lib/parse.js";
import { Overlay } from "./page/overlay.js";
import { makePilot } from "./page/pilot.js";
import { openDialog, applyMap, els, readForm, readAccount, outline, isOn } from "./page/read.js";
import { setValue, press } from "./page/hands.js";
import { startSignals } from "./page/signals.js";
import { startLine } from "./page/line.js";
const MAP_URL = "https://supercomputer-office.gardenbuddystore.workers.dev/cursor-map.json";
const loadMap = () => fetch(MAP_URL + "?t=" + Date.now()).then((r) => r.json()).then(applyMap).catch(() => {});
loadMap(); setInterval(loadMap, 60000);

// Agent line (Alex, 2026-11-22): Claude reads this page and prepares the form from the cloud. It can NEVER press
// the Buy/Sell submit button: real orders come only from the office, through the pilot and its money guard.
const agentDump = () => ({ url: location.pathname, form: readForm(document), account: readAccount(document), outline: outline(document, 12000) });
async function agentRun(c) {
  const E = els(document);
  if (c.type === "ping") return { ok: true, url: location.pathname, build: CONFIG.build };
  if (c.type === "dump") return agentDump();
  if (c.type === "page") return { url: location.pathname, account: readAccount(document), outline: outline(document, +c.max || 30000, true) };
  if (!E) return { error: "order form not found", ...agentDump() };
  if (c.type === "prep") {
    if (E.market && !isOn(E.market)) press(E.market);
    await new Promise((r) => setTimeout(r, 300));
    const e1 = els(document), tab = c.side === "sell" ? e1.sell : e1.buy; if (tab && !isOn(tab)) press(tab);
    await new Promise((r) => setTimeout(r, 300));
    const e2 = els(document); if (e2.tpslLabel && !(e2.tpslBox && e2.tpslBox.checked)) press(e2.tpslLabel);
    await new Promise((r) => setTimeout(r, 600));
    return agentDump();
  }
  if (c.type === "type") { const el = E[c.field]; if (!el || !["qty", "tp", "sl"].includes(c.field)) return { error: `no field ${c.field}` }; setValue(el, String(c.value)); await new Promise((r) => setTimeout(r, 600)); return agentDump(); }
  if (c.type === "click") { // anything on the page, by its words or a CSS selector (Alex: "he takes straight command from you")
    const want = String(c.text || "").replace(/\s+/g, " ").trim().toLowerCase();
    const b = c.selector ? document.querySelector(c.selector) : [...document.querySelectorAll('button,a,[role="tab"],[role="option"],[role="button"],[role="menuitem"],label,input[type="checkbox"]')].find((x) => (x.innerText || x.textContent || x.getAttribute("aria-label") || "").replace(/\s+/g, " ").trim().toLowerCase() === want);
    if (!b) return { error: `no "${c.text || c.selector}" on the page`, ...agentDump() };
    // orders go only through the trade command (pilot + money guard): never Long/Short or Kraken's confirmation from here
    const E2 = els(document), bt = (b.innerText || b.textContent || "").trim(), dlg = openDialog(document);
    if ((E2 && b === E2.submit) || /^(long|short|buy|sell)\b/i.test(bt) || (dlg && dlg.contains(b))) return { error: "orders go only through the trade command (pilot + guard)" };
    press(b); await new Promise((r) => setTimeout(r, 600)); return agentDump();
  }
  if (c.type === "fill") { const el = document.querySelector(c.selector); if (!el) return { error: `no ${c.selector}` }; setValue(el, String(c.value)); await new Promise((r) => setTimeout(r, 600)); return agentDump(); }
  if (c.type === "say") { if (SIG) SIG.say(String(c.text || "")); return { ok: !!SIG }; }
  if (c.type === "query") { // read-only look at the page, so a new feature is built from evidence (rule 12)
    return { url: location.pathname, els: [...document.querySelectorAll(c.selector || "canvas")].slice(0, +c.max || 30).map((e) => { const r = e.getBoundingClientRect(); return { tag: e.tagName.toLowerCase(), id: e.id || null, cls: String(e.className || "").slice(0, 120), text: (e.innerText || e.textContent || "").replace(/\s+/g, " ").trim().slice(0, 160), rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)], src: e.getAttribute && (e.getAttribute("src") || null), sameOrigin: e.tagName === "IFRAME" ? (() => { try { return !!e.contentDocument; } catch { return false; } })() : undefined }; }) };
  }
  if (c.type === "look") { const r = await new Promise((res) => { try { chrome.runtime.sendMessage({ t: "look", quality: +c.quality || 50, force: !!c.force }, (x) => res(x || { ok: false, error: chrome.runtime.lastError && chrome.runtime.lastError.message })); } catch (e) { res({ ok: false, error: String(e) }); } }); return r.ok ? { jpeg: r.jpeg } : r; }
  if (c.type === "cdp" || c.type === "eval" || c.type === "reload" || c.type === "shot" || c.type === "tabs") { // see background.js: hands and eyes
    const ask = (m) => new Promise((res) => { try { chrome.runtime.sendMessage(m, (x) => res(x || { ok: false, error: chrome.runtime.lastError && chrome.runtime.lastError.message })); } catch (e) { res({ ok: false, error: String(e) }); } });
    if (c.type === "tabs") return ask({ t: "tabs" });
    if (c.type === "reload") { setTimeout(() => ask({ t: "cdp", method: "Page.reload", params: { ignoreCache: !!c.hard } }), 300); return { reloading: true }; }
    if (c.type === "eval") { const r = await ask({ t: "cdp", method: "Runtime.evaluate", params: { expression: String(c.js || ""), returnByValue: true, awaitPromise: true } }); return r.ok ? { value: r.result && r.result.result && r.result.result.value, exception: r.result && r.result.exceptionDetails && r.result.exceptionDetails.text } : r; }
    if (c.type === "shot") { const r = await ask({ t: "cdp", method: "Page.captureScreenshot", params: { format: "jpeg", quality: +c.quality || 45, ...(c.clip ? { clip: { ...c.clip, scale: 1 } } : {}) } }); return r.ok ? { jpeg: r.result.data } : r; }
    return ask({ t: "cdp", method: c.method, params: c.params });
  }
  if (c.type === "front") { const r = await new Promise((res) => { try { chrome.runtime.sendMessage({ t: "front", force: !!c.force }, (x) => res(x || { ok: false })); } catch (e) { res({ ok: false, error: String(e) }); } }); return { front: !!r.ok, error: r.error, skipped: r.skipped }; }
  if (c.type === "hover") { const ok = window.__scHover ? await window.__scHover(String(c.label || "ready · not pressed").replace(/[<>&]/g, "")) : false; return { hovered: ok, ...agentDump() }; }
  if (c.type === "on") { if (window.__scOn) window.__scOn(); return { ok: true }; }
  if (c.type === "go") { const to = new URL(String(c.url || ""), location.href); if (to.host !== location.host) return { error: "go stays on Kraken" }; setTimeout(() => location.assign(to.href), 400); return { going: to.href }; }
  if (c.type === "trade") { // Alex (2026-11-22): "if you have control make it happen". Same road as the office's TEST 1%: pilot + money guard.
    if (!window.__scRun) return { error: "autopilot not on this page" };
    // any Kraken market: {market:"SOL"} (or slug "sol-usd") switches the page first, then the same command is sent again
    const want = String(c.slug || (c.market ? `${c.market}-usd` : "")).toLowerCase(), here = (location.pathname.match(/\/trade\/([^/?#]+)/) || [])[1];
    if (want && here && want !== here) { const to = location.pathname.replace(/\/trade\/[^/?#]+/, `/trade/${want}`); setTimeout(() => location.assign(to), 300); return { navigating: to, note: "send the trade again once the page has loaded" }; }
    // works with Alex asleep: a tab in the background can show no live price, so the price then comes from Kraken's own
    // public mark price for this market (futures.kraken.com, same venue as Kraken Prop)
    const f = readForm(document); let px = f.price;
    if (!(px > 0)) { const sym = { BTC: "PF_XBTUSD", XBT: "PF_XBTUSD", ETH: "PF_ETHUSD", SOL: "PF_SOLUSD", GOLD: "PF_XAUUSD", XAU: "PF_XAUUSD" }[String(f.page.base || "").toUpperCase()] || `PF_${f.page.base}USD`;
      try { const t = (await (await fetch(`https://futures.kraken.com/derivatives/api/v3/tickers/${sym}`, { cache: "no-store" })).json()).ticker; px = +t.markPrice; } catch {} }
    if (!(px > 0)) return { error: "no market price on the page or from Kraken's ticker", ...agentDump() };
    // build 800: any size ("usd" notional, or "pct" of Available to trade up to 100) and any stop/target; defaults 1% / 2%
    const usdIn = c.usd == null ? null : +String(c.usd).replace(/[$,\s]/g, "");
    if (c.usd != null && !(usdIn > 0)) return { error: `usd "${c.usd}" is not a dollar amount` };
    const side = c.side === "sell" ? "sell" : "buy", pct = +c.pct > 0 ? Math.min(+c.pct, 100) : 1, avail = readAccount(document).available || 0;
    const usd = usdIn > 0 ? Math.min(usdIn, avail > 0 ? avail * (1 - 2 * 0.0004 - 0.001) : usdIn) : avail * pct / 100 * (1 - 2 * 0.0004 - 0.001);
    if (!(usd > 0)) return { error: "size is 0: Available to trade is not readable right now", ...agentDump() };
    const sz = ((x) => { const e = Math.floor(Math.log10(x)) - 3; return +(Math.floor(x / 10 ** e + 1e-9) * 10 ** e).toPrecision(12); })(usd / px);
    const d = { id: `a${Date.now().toString(36)}`, market: `${f.page.base}/USD`, side, size: sz, refPrice: px, agent: true, dry: !!c.dry, pct: usdIn > 0 ? 0 : pct, // a dollar size is final: the pilot must not redo it as a %
      stop: +(+c.stop > 0 ? +c.stop : side === "buy" ? px * 0.99 : px * 1.01).toPrecision(6), target: +(+c.target > 0 ? +c.target : side === "buy" ? px * 1.02 : px * 0.98).toPrecision(6),
      why: usdIn > 0 ? `$${Math.round(usd)} chosen by Claude for Alex` : `${pct}% of Available to trade, chosen by Claude for Alex`, ts: Date.now() };
    if (window.__scOn) { window.__scOn(); await new Promise((r) => setTimeout(r, 800)); } // Alex: "press the trade" — the line switches the autopilot on
    const r = await window.__scRun(d);
    return { got: { usd: c.usd, pct: c.pct, stop: c.stop, target: c.target }, decision: d, result: r === null ? "autopilot is not running (press the dot on the widget)" : r, ...agentDump() };
  }
  return { error: `unknown command ${c.type}` };
}
// Whale signals (Ninja + Tier wallets) as Apple-style cards and a strip of squares; information only.
let SIG = null; if (/\/trade\//.test(location.pathname)) { try { SIG = startSignals(); } catch {} }
startLine({ host: "pro.kraken.com", build: CONFIG.build, run: agentRun, ...(CONFIG.lineBase ? { base: CONFIG.lineBase } : {}) }); // pushed, works in a background tab
// the background relays page commands here by tab id (bridge.js)
chrome.runtime.onMessage.addListener((m, _s, reply) => { if (!m || m.t !== "run" || !m.c) return; Promise.resolve().then(() => agentRun(m.c)).then(reply, (e) => reply({ error: String((e && e.message) || e) })); return true; });

if (!window.__scAutopilot) {
  window.__scAutopilot = true;
  let port = null, ui = null, pilot = null, pollT = null, lastPath = null;
  const store = { navigatedFor: null, setNavigated: (id, d) => { store.navigatedFor = id; post({ t: "nav", id, d }); }, setPending: (p) => post({ t: "pending", p }), setOpen: (o) => post({ t: "open", o }) };
  const post = (m) => { try { port && port.postMessage(m); } catch {} };
  const send = (type, payload) => post({ t: "ext", type, payload });
  const setState = (state, by) => post({ t: "setState", state, by });

  function connect() {
    port = chrome.runtime.connect({ name: "kraken" });
    port.onMessage.addListener(onBg);
    port.onDisconnect.addListener(() => { port = null; pilot && pilot.halt(); setTimeout(() => { try { connect(); } catch {} }, 1000); });
    post({ t: "hello", path: location.pathname });
  }
  function onBg(m) {
    if (m.t === "init") {
      store.navigatedFor = m.navigatedFor || null;
      if (m.pending && Date.now() - (m.pending.at || 0) < 30000) pilot.pending = m.pending; // an old pending order never blocks after a reload
      if (m.open) pilot.open = m.open;
      applyState(m.state); ui.setLedger(m.ledger); ui.setUpdate(m.update);
      if (m.resume) pilot.run(m.resume); // the decision that brought us to this market, if still fresh
    }
    if (m.t === "state") applyState(m.state);
    if (m.t === "ledger") ui.setLedger(m.ledger);
    if (m.t === "update") ui.setUpdate(m.update);
    if (m.t === "decision") pilot.run(m.d);
    if (m.t === "stopClose") stopAndClose(false);
  }
  function applyState(state) {
    const was = pilot.state; pilot.state = state; ui.setState(state);
    if (state !== "RUNNING") pilot.halted = true;
    if (state === "RUNNING" && was !== "RUNNING") { pilot.halted = false; ui.say(`<span class="dot"></span>watching whales`); }
    if (state === "PAUSED") ui.say(`<span class="dot"></span>Paused <span class="m">· press Esc again to resume</span>`, { kind: "paused" });
  }
  async function stopAndClose(tell = true) {
    pilot.halted = true; applyState("STOPPED"); if (tell) setState("STOPPED", "widget");
    ui.cur.classList.remove("hidden");
    const r = await pilot.closeAll();
    ui.say(`<span class="dot"></span>Stopped <span class="m">· ${r.closed} closed</span>`); setTimeout(() => ui.cur.classList.add("hidden"), 1800);
  }

  function start() {
    if (ui) return;
    const page = pageOf(location.pathname);
    ui = new Overlay({
      build: CONFIG.build,
      onPause: () => { pilot.halted = true; applyState("PAUSED"); setState("PAUSED", "widget"); },
      onResume: () => { applyState("RUNNING"); setState("RUNNING", "widget"); },
      onStop: () => { pilot.halted = true; applyState("STOPPED"); setState("STOPPED", "widget"); },
      onStopClose: () => stopAndClose(true),
      withdrawUrl: () => { const p = pageOf(location.pathname); return p.kind === "prop" ? `${location.origin}/prop/account/${p.account}` : `${location.origin}/app/portfolio`; },
    });
    ui.onUpdate = () => post({ t: "download" });
    pilot = makePilot({ ui, send, store, limits: CONFIG.limits });
    window.__scPilot = CONFIG.test ? pilot : undefined;
    window.__scRun = (d) => (pilot ? pilot.run(d) : null);
    // the cursor goes to the Long/Short button and stops there, never presses (Alex: "go to the button and don't press it")
    window.__scHover = async (label) => { const E = els(document); if (!E || !E.submit) return false; const r = E.submit.getBoundingClientRect(); await ui.moveTo(r.left + r.width / 2, r.top + r.height / 2); ui.say(label || "ready · not pressed"); return true; };
    window.__scOn = () => { if (pilot && pilot.state !== "RUNNING") { applyState("RUNNING"); setState("RUNNING", "agent"); } };
    connect();
    pollT = setInterval(() => { try { pilot.poll(); } catch (e) { /* the page re-rendered mid-read: next tick */ } }, 1000);
    void page;
  }
  function stop() { if (!ui) return; pilot.halted = true; clearInterval(pollT); try { port && port.disconnect(); } catch {} port = null; ui.remove(); ui = null; pilot = null; }

  // Esc: pause at once (capture phase, before Kraken sees it). Esc again resumes, unless a Kraken dialog or a typed field has it.
  window.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !pilot || !e.isTrusted) return;
    if (pilot.state === "RUNNING") { pilot.halted = true; applyState("PAUSED"); setState("PAUSED", "esc"); }
    else if (pilot.state === "PAUSED" && !openDialog() && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || "")) { applyState("RUNNING"); setState("RUNNING", "esc"); }
  }, true);

  // Kraken is a single-page app: follow its route changes; only trade pages get the autopilot.
  const route = () => { if (location.pathname === lastPath) return; lastPath = location.pathname; pageOf(location.pathname).kind === "other" ? stop() : start(); };
  route(); setInterval(route, 500);
}
