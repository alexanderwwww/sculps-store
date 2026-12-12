// ΑΠΟΛΛΩΝ
// Service worker: the switchboard between the office page (amethystus, contract v1) and the Kraken tab(s).
//   office port(s)  <- content script relay (office.js) or chrome.runtime.connect from the page (externally_connectable)
//   kraken port(s)  <- kraken.js on pro.kraken.com trade pages
// It holds the autopilot state (RUNNING / PAUSED / STOPPED, starts STOPPED), the ledger the widget shows (built only
// from the cursor's own fill / closed messages, with the contract's applyExt), and the self-update check.
import { CONFIG } from "./config.js";
import { envelope, validate, newLedger, applyExt } from "../../../amethystus/src/contract.js";
import { createBridge } from "./bg/bridge.js";
import { startLine } from "./page/line.js";
import { createAgents } from "./bg/agents.js";
import { createUpdater } from "./bg/updater.js";

const offices = new Set(); const krakens = new Set();
let S = { state: "STOPPED", ledger: newLedger(), navigatedFor: null, navDecision: null, pending: null, open: null, update: null };
const ready = chrome.storage.local.get(["S"]).then((r) => { if (r.S) S = { ...S, ...r.S, update: null }; });
const save = () => chrome.storage.local.set({ S: { state: S.state, ledger: S.ledger, navigatedFor: S.navigatedFor, navDecision: S.navDecision, pending: S.pending, open: S.open } });

const toOffices = (type, payload) => { const env = envelope("ext", type, payload); for (const p of offices) try { p.postMessage(env); } catch {} return env; };
const toKrakens = (m, except) => { for (const p of krakens) if (p !== except) try { p.postMessage(m); } catch {} };
const cursorStatus = () => (krakens.size && S.state === "RUNNING" ? "ready" : "halted");
const hello = () => toOffices("hello", { app: "supercomputer cursor", build: CONFIG.build, cursor: cursorStatus() });

function setState(state, by, from) {
  if (!["RUNNING", "PAUSED", "STOPPED"].includes(state)) return;
  S.state = state; save();
  toKrakens({ t: "state", state }, from);
  if (by !== "page") toOffices("state", { state, by });
  hello();
}

// ---- the office side ----
async function fromOffice(m, port) {
  const errs = validate(m, "page");
  if (errs.length) { try { port.postMessage(envelope("ext", "error", { message: `rejected page message: ${errs.join(", ")}` })); } catch {} return; }
  const p = m.payload;
  if (m.type === "hello") { port.postMessage(envelope("ext", "hello", { app: "supercomputer cursor", build: CONFIG.build, cursor: cursorStatus() })); port.postMessage(envelope("ext", "state", { state: S.state, by: "extension" })); }
  if (m.type === "state") setState(p.state, "page");
  // one Kraken tab only (the newest), so there is never more than one cursor and one order in flight
  if (m.type === "decision" && S.state === "RUNNING" && p.side !== "none") { const k = [...krakens].at(-1); if (k) try { k.postMessage({ t: "decision", d: p }); } catch {} }
  if (m.type === "fetch") {
    const host = (() => { try { return new URL(p.url).host; } catch { return ""; } })();
    if (!CONFIG.fetchHosts.includes(host)) { port.postMessage(envelope("ext", "fetched", { id: p.id, ok: false, status: 403, body: "" })); return; }
    try { const r = await fetch(p.url); port.postMessage(envelope("ext", "fetched", { id: p.id, ok: r.ok, status: r.status, body: await r.text() })); }
    catch (e) { port.postMessage(envelope("ext", "fetched", { id: p.id, ok: false, status: 0, body: "" })); }
  }
}
function addOffice(port) {
  offices.add(port);
  setTimeout(() => ready.then(() => { try { port.postMessage(envelope("ext", "hello", { app: "supercomputer cursor", build: CONFIG.build, cursor: cursorStatus() })); } catch {} }), 1500);
  port.onMessage.addListener((m) => ready.then(() => fromOffice(m, port)));
  port.onDisconnect.addListener(() => offices.delete(port));
}

// ---- the Kraken side ----
function fromKraken(m, port) {
  if (m.t === "hello") {
    const fresh = S.navDecision && Date.now() - S.navDecision.ts < 20000 && S.state === "RUNNING";
    port.postMessage({ t: "init", state: S.state, ledger: S.ledger, update: S.update, navigatedFor: S.navigatedFor, pending: S.pending, open: S.open, resume: fresh ? S.navDecision : null });
    if (fresh) S.navDecision = null;
    hello();
  }
  if (m.t === "setState") setState(m.state, m.by, port);
  if (m.t === "nav") { S.navigatedFor = m.id; S.navDecision = m.d; save(); }
  if (m.t === "pending") { S.pending = m.p; save(); }
  if (m.t === "open") { S.open = m.o; save(); }
  if (m.t === "download" && S.update && S.update.zip) chrome.downloads.download({ url: S.update.zip });
  if (m.t === "ext") {
    const env = toOffices(m.type, m.payload);
    if (validate(env, "ext").length) return;
    if (m.type === "fill" || m.type === "closed") { S.ledger = applyExt(S.ledger, env); save(); toKrakens({ t: "ledger", ledger: S.ledger }); }
  }
}

chrome.runtime.onConnect.addListener((port) => {
  if (port.name === "kraken") {
    krakens.add(port);
    port.onMessage.addListener((m) => ready.then(() => fromKraken(m, port)));
    port.onDisconnect.addListener(() => { krakens.delete(port); hello(); });
  } else if (port.name === "office") addOffice(port);
});
chrome.runtime.onConnectExternal.addListener((port) => addOffice(port)); // the office page with ?ext=<id>

// ---- self-update (rule 35, as far as Chrome allows an unpacked extension): different build in either direction ----
async function checkUpdate() {
  if (!CONFIG.updateUrl) return;
  try {
    const v = await (await fetch(`${CONFIG.updateUrl}?t=${Date.now()}`, { cache: "no-store" })).json();
    // with the auto-update helper installed the core installs it by itself (src/bg/updater.js): no "Update ready" button
    const ready = v && v.build != null && String(v.build) !== String(CONFIG.build) && !U.status().helper;
    S.update = { ready, build: String(v.build), zip: v.zip ? new URL(v.zip, CONFIG.updateUrl).href : null };
    toKrakens({ t: "update", update: S.update });
  } catch {}
}
chrome.alarms.create("update", { periodInMinutes: 360 });
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "update") checkUpdate(); });
chrome.alarms.create("autoupdate", { periodInMinutes: CONFIG.test ? 0.5 : 5 });
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "autoupdate") U.check(); if (a.name === "line" || a.name === "autoupdate") AG.check(); });
chrome.runtime.onStartup.addListener(checkUpdate); chrome.runtime.onInstalled.addListener(checkUpdate);

// Hotkeys must be pressed from the page's own side: an event made in the extension's world reaches the page with keyCode 0,
// and hotkey libraries (GMGN's Space + Q…) read keyCode. The content script asks; this runs the keys in the page (MAIN world).
// HANDS AND EYES ON ANY TAB, NO NEW BUILD NEEDED (Alex 2026-11-23: "when I tell you to fix something … you can give him any
// command … eyes on the screen in real time … if you need to reload the tab, you reload it … I don't have to make new
// versions of the app for any minor mistake"). Claude sends {t:"cdp", method, params} through the line; this attaches Chrome's
// DevTools protocol to the asking tab and runs it: Runtime.evaluate (any JS, past the page's CSP), Page.reload,
// Page.captureScreenshot (the eyes), Input.dispatchMouseEvent / dispatchKeyEvent (real clicks and keys). Native page dialogs
// ("Leave site?") are answered automatically so a tab can never freeze the line again.
// The bridge (src/bg/bridge.js) holds the debugger sessions, the quiet flag and every background command.
const B = createBridge({ chrome, build: CONFIG.build });
const cdp = (tabId, method, params) => B.cdp(tabId, method, params);
chrome.debugger.onDetach.addListener((src) => B.detached(src.tabId));
chrome.debugger.onEvent.addListener((src, method, params) => {
  if (method === "Page.javascriptDialogOpening") chrome.debugger.sendCommand({ tabId: src.tabId }, "Page.handleJavaScriptDialog", { accept: true }).catch(() => {});
});
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || m.t !== "cdp" || !sender.tab) return;
  cdp(sender.tab.id, m.method, m.params).then((r) => reply({ ok: true, result: r }), (e) => reply({ ok: false, error: String(e && e.message || e) }));
  return true;
});
// EYES that never front a tab (Alex 2026-11-24: a look knocked his full-screen YouTube off the TV): CDP captures the asking
// tab where it is. Only {force:true} still brings it forward and photographs the screen (the build 855 way).
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || m.t !== "look" || !sender.tab) return;
  B.ready.then(() => B.look(sender.tab, { quality: m.quality, force: !!m.force }))
    .then((r) => reply(r.jpeg ? { ok: true, jpeg: r.jpeg, how: r.how } : { ok: false, error: r.error }), (e) => reply({ ok: false, error: String(e && e.message || e) }));
  return true;
});
// every open tab (title, url, which is in front), so Claude knows where everything is
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || m.t !== "tabs") return;
  B.run({ type: "tabs" }).then((r) => reply(r), (e) => reply({ ok: false, error: String(e) }));
  return true;
});
// Bring the asking tab to the front (Alex 2026-11-23: "change the tabs when I ask and show me trades"). QUIET (default on)
// turns this into a no-op unless the command says force:true.
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || m.t !== "front" || !sender.tab) return;
  B.ready.then(() => B.front(sender.tab, !!m.force)).then((r) => reply({ ok: r.front, ...r }), (e) => reply({ ok: false, error: String(e && e.message || e) }));
  return true;
});
// THE BACKGROUND ON THE LINE (host "bg"): tabs, reload, close, open, activate, look, cdp, eval, any chrome.* call, and page
// commands relayed to a tab by id or host. It answers when a page is frozen. The 25 s ping keeps the service worker awake;
// the alarm brings it back if Chrome stops it anyway.
// build 857: the line also answers `agent` {check} (the served page agent) and `update` {rollback | helper} (the core's
// own update), and ping says the agent version and the last update
const busy = () => !!S.pending;
// X Scalper on the charts: on by default, one switch in the popup (stored)
let chartOn = true; const chartReady = chrome.storage.local.get(["chart"]).then((r) => { if (typeof r.chart === "boolean") chartOn = r.chart; }, () => {});
const AG = createAgents({ chrome, cdp: (id, m, p) => B.cdp(id, m, p), base: `${CONFIG.site}/x`, quiet: () => B.quiet, busy, cfg: () => ({ chart: chartOn }) });
const U = createUpdater({ chrome, config: CONFIG, busy });
const runLine = async (c) => {
  if (c.type === "agent") return AG.cmd(c);
  if (c.type === "update") return U.cmd(c);
  const r = await B.run(c);
  return c.type === "ping" ? { ...r, name: "Supercomputer X", agent: AG.status().v, update: U.status() } : r;
};
const LINE = startLine({ host: "bg", build: CONFIG.build, run: runLine, ...(CONFIG.lineBase ? { base: CONFIG.lineBase } : {}) });
chrome.tabs.onUpdated.addListener((id, info, tab) => AG.onUpdated(id, info, tab));
chrome.tabs.onRemoved.addListener((id) => AG.forget(id));
// start: the page agent, the update check, and after an update the trading tabs reload in the background (never the tab
// in front: the old build's scripts there keep running until it reloads by itself)
(async () => {
  await B.ready; await ready; await chartReady;
  const upd = await U.started();
  await AG.check(true);
  if (upd && upd.ok && Date.now() - upd.at < 10 * 60e3) {
    const trading = AG.status().matches.length ? AG.status().matches : ["pro.kraken.com", "www.tradingview.com", "app.hyperliquid.xyz"];
    for (const t of await chrome.tabs.query({})) { let h = ""; try { h = new URL(t.url).hostname; } catch {}
      if (!t.active && trading.includes(h)) chrome.tabs.reload(t.id).catch(() => {}); }
  }
  U.helper().then(() => U.check());
})();
// a page with a TradingView chart frame that is not on the list (its content script found the frame): it gets the agent too
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || m.t !== "chartHere" || !sender.tab) return;
  AG.adopt(sender.tab).then((v) => reply({ v }), () => reply({ v: null }));
  return true;
});
// the toolbar popup: build, line, quiet, the page agent, the update helper and the autopilot's money
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || (m.t !== "status" && m.t !== "setQuiet" && m.t !== "setChart")) return;
  (async () => {
    await ready; await B.ready; await chartReady;
    if (m.t === "setQuiet") await B.setQuiet(!!m.on);
    if (m.t === "setChart") { chartOn = !!m.on; await chrome.storage.local.set({ chart: chartOn }); await AG.reinject(); }
    reply({ build: CONFIG.build, line: !!LINE.live, quiet: B.quiet, chart: chartOn, agent: AG.status(), update: U.status(), state: S.state, ledger: S.ledger, open: S.open, site: CONFIG.site, sched: CONFIG.sched });
  })();
  return true;
});
chrome.alarms.create("line", { periodInMinutes: 0.5 });
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || m.t !== "mainKeys" || !sender.tab) return;
  chrome.scripting.executeScript({ target: { tabId: sender.tab.id, frameIds: [sender.frameId || 0] }, world: "MAIN", args: [m.keys, m.mods, m.hold || 80, !!m.into],
    func: (keys, mods, hold, into) => new Promise((res) => {
      const t = into && document.activeElement ? document.activeElement : document.body;
      const ev = (type, k) => { const e = new KeyboardEvent(type, { key: k.key, code: k.code, bubbles: true, cancelable: true, composed: true, ...mods });
        Object.defineProperty(e, "keyCode", { get: () => k.kc }); Object.defineProperty(e, "which", { get: () => k.kc }); t.dispatchEvent(e); };
      for (const k of keys) ev("keydown", k); setTimeout(() => { for (const k of [...keys].reverse()) ev("keyup", k); res(true); }, hold);
    }) }).then(() => reply({ ok: true }), (e) => reply({ ok: false, error: String(e && e.message || e) }));
  return true;
});
