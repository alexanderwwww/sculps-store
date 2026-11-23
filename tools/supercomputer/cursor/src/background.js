// ΑΠΟΛΛΩΝ
// Service worker: the switchboard between the office page (amethystus, contract v1) and the Kraken tab(s).
//   office port(s)  <- content script relay (office.js) or chrome.runtime.connect from the page (externally_connectable)
//   kraken port(s)  <- kraken.js on pro.kraken.com trade pages
// It holds the autopilot state (RUNNING / PAUSED / STOPPED, starts STOPPED), the ledger the widget shows (built only
// from the cursor's own fill / closed messages, with the contract's applyExt), and the self-update check.
import { CONFIG } from "./config.js";
import { envelope, validate, newLedger, applyExt } from "../../../amethystus/src/contract.js";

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
    const ready = v && v.build != null && String(v.build) !== String(CONFIG.build);
    S.update = { ready, build: String(v.build), zip: v.zip ? new URL(v.zip, CONFIG.updateUrl).href : null };
    toKrakens({ t: "update", update: S.update });
  } catch {}
}
chrome.alarms.create("update", { periodInMinutes: 360 });
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "update") checkUpdate(); });
chrome.runtime.onStartup.addListener(checkUpdate); chrome.runtime.onInstalled.addListener(checkUpdate);

// Hotkeys must be pressed from the page's own side: an event made in the extension's world reaches the page with keyCode 0,
// and hotkey libraries (GMGN's Space + Q…) read keyCode. The content script asks; this runs the keys in the page (MAIN world).
// HANDS AND EYES ON ANY TAB, NO NEW BUILD NEEDED (Alex 2026-11-23: "when I tell you to fix something … you can give him any
// command … eyes on the screen in real time … if you need to reload the tab, you reload it … I don't have to make new
// versions of the app for any minor mistake"). Claude sends {t:"cdp", method, params} through the line; this attaches Chrome's
// DevTools protocol to the asking tab and runs it: Runtime.evaluate (any JS, past the page's CSP), Page.reload,
// Page.captureScreenshot (the eyes), Input.dispatchMouseEvent / dispatchKeyEvent (real clicks and keys). Native page dialogs
// ("Leave site?") are answered automatically so a tab can never freeze the line again.
const attached = new Set();
async function cdp(tabId, method, params) {
  const t = { tabId };
  if (!attached.has(tabId)) {
    await chrome.debugger.attach(t, "1.3"); attached.add(tabId);
    try { await chrome.debugger.sendCommand(t, "Page.enable"); } catch {}
  }
  return chrome.debugger.sendCommand(t, method, params || {});
}
chrome.debugger.onDetach.addListener((src) => attached.delete(src.tabId));
chrome.debugger.onEvent.addListener((src, method, params) => {
  if (method === "Page.javascriptDialogOpening") chrome.debugger.sendCommand({ tabId: src.tabId }, "Page.handleJavaScriptDialog", { accept: true }).catch(() => {});
});
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || m.t !== "cdp" || !sender.tab) return;
  cdp(sender.tab.id, m.method, m.params).then((r) => reply({ ok: true, result: r }), (e) => reply({ ok: false, error: String(e && e.message || e) }));
  return true;
});
// EYES without the debugger (Alex 2026-11-23: "can you build some yourself in the extension?"): the asking tab is brought to
// the front and Chrome's own captureVisibleTab takes the picture, exactly what the screen shows, no debugging bar.
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || m.t !== "look" || !sender.tab) return;
  (async () => {
    await chrome.tabs.update(sender.tab.id, { active: true }); await chrome.windows.update(sender.tab.windowId, { focused: true });
    await new Promise((z) => setTimeout(z, 500));
    const url = await chrome.tabs.captureVisibleTab(sender.tab.windowId, { format: "jpeg", quality: m.quality || 50 });
    return { ok: true, jpeg: url.split(",")[1] };
  })().then(reply, (e) => reply({ ok: false, error: String(e && e.message || e) }));
  return true;
});
// every open tab (title, url, which is in front), so Claude knows where everything is
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || m.t !== "tabs") return;
  chrome.tabs.query({}).then((ts) => reply({ ok: true, tabs: ts.map((t) => ({ id: t.id, title: (t.title || "").slice(0, 80), url: t.url, active: t.active, window: t.windowId })) }), (e) => reply({ ok: false, error: String(e) }));
  return true;
});
// Bring the asking tab to the front, the way a person clicks its tab (Alex 2026-11-23: "make the cursor travel everywhere so
// you can change the tabs when I ask and show me trades, like a human would"). Activates the tab and focuses its window.
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (!m || m.t !== "front" || !sender.tab) return;
  chrome.tabs.update(sender.tab.id, { active: true })
    .then(() => chrome.windows.update(sender.tab.windowId, { focused: true }))
    .then(() => reply({ ok: true }), (e) => reply({ ok: false, error: String(e && e.message || e) }));
  return true;
});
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
