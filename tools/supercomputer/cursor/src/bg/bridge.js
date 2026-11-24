// ΑΠΟΛΛΩΝ
// THE BRIDGE: commands the BACKGROUND answers itself, through chrome.* and the DevTools protocol, so they work when a page
// is frozen (Alex 2026-11-24: "make the app perfect so you can execute any command I have right on the spot").
//   A hung tab cannot reload itself: its content script is the thing that is stuck (FundedNext country dropdown, a Kraken
//   tab, 24 Nov). Here the browser does it: reload, close, open, activate, list, probe, screenshot, eval, any CDP method,
//   any chrome.* call. Page commands (click, fill, read...) are relayed to the chosen tab's content script with a timeout,
//   so a dead tab answers "hung" in seconds instead of eating the caller's whole wait.
//   QUIET (on by default): nothing brings a tab to the front or focuses a window unless the command says force:true.
//   Screenshots go through CDP Page.captureScreenshot on that tab id and never front it (Alex's full-screen YouTube was
//   knocked off the TV by captureVisibleTab, 24 Nov).
// Pure factory: chrome and the clock are passed in, so test/bridge.test.mjs drives every handler against a mocked Chrome.

const hostOf = (u) => { try { return new URL(u).host; } catch { return ""; } };
const errText = (e) => String((e && e.message) || e);
export class Timeout extends Error {}
export const within = (p, ms, what) => {
  let t; const z = new Promise((_, rej) => { t = setTimeout(() => rej(new Timeout(`${what} did not answer in ${ms} ms`)), ms); });
  return Promise.race([Promise.resolve(p), z]).finally(() => clearTimeout(t));
};
export const brief = (t) => ({ id: t.id, window: t.windowId, index: t.index, active: !!t.active, title: (t.title || "").slice(0, 80), url: t.url, status: t.status,
  discarded: !!t.discarded, audible: !!t.audible, lastAccessed: t.lastAccessed });
// the commands the background answers itself; anything else is relayed to a tab's content script
export const BG_TYPES = ["ping", "quiet", "tabs", "list", "probe", "open", "activate", "front", "close", "reload", "look", "shot", "cdp", "eval", "bg", "detach", "screen"];

export function createBridge({ chrome, build = "?", ms = {}, sleep = (n) => new Promise((r) => setTimeout(r, n)) }) {
  const T = { relay: 20000, probe: 1500, shot: 8000, cdp: 15000, settle: 10000, step: 250, attach: 4000, ceiling: 40000, ...ms };
  let quiet = true; // default ON: Alex watches full screen on the same Chrome
  const ready = Promise.resolve(chrome.storage && chrome.storage.local.get(["quiet"])).then((r) => { if (r && typeof r.quiet === "boolean") quiet = r.quiet; }, () => {});
  async function setQuiet(on) { quiet = !!on; try { await chrome.storage.local.set({ quiet }); } catch {} return quiet; }

  // ---- the DevTools protocol on any tab id (attached once per tab; a second attach by us is not an error) ----
  const attached = new Set();
  async function cdp(tabId, method, params, timeout = T.cdp) {
    const t = { tabId };
    if (!attached.has(tabId)) {
      // attach to a FROZEN page never returns (proven in test/sim-bridge.mjs, 24 Nov): bounded, so it can never hold the line
      try { await within(chrome.debugger.attach(t, "1.3"), T.attach, "debugger.attach"); } catch (e) { if (!/already attached/i.test(errText(e))) throw e; }
      attached.add(tabId);
      try { await within(chrome.debugger.sendCommand(t, "Page.enable"), T.attach, "Page.enable"); } catch {}
    }
    return within(chrome.debugger.sendCommand(t, method, params || {}), timeout, method);
  }
  const detached = (tabId) => attached.delete(tabId);

  // ---- which tab: {tabId} or {tab: id | "active" | host | url words}; nothing given = the Kraken tab (the old default) ----
  async function target(c, { fallback = "kraken" } = {}) {
    const want = c.tabId ?? c.tab;
    if (typeof want === "number" || (typeof want === "string" && /^\d+$/.test(want))) return chrome.tabs.get(+want);
    if (want === "active") { const [a] = await chrome.tabs.query({ active: true, lastFocusedWindow: true }); return a || null; }
    const all = await chrome.tabs.query({});
    const newest = (xs) => xs.sort((a, b) => (b.lastAccessed || 0) - (a.lastAccessed || 0) || b.id - a.id)[0] || null;
    if (typeof want === "string" && want) {
      const w = want.toLowerCase();
      return newest(all.filter((t) => hostOf(t.url) === w)) || newest(all.filter((t) => (t.url || "").toLowerCase().includes(w) || (t.title || "").toLowerCase().includes(w)));
    }
    if (fallback === "kraken") return newest(all.filter((t) => hostOf(t.url) === "pro.kraken.com"));
    return null;
  }
  async function need(c) {
    const t = await target(c);
    if (!t) { const tabs = (await chrome.tabs.query({})).map(brief); throw Object.assign(new Error(`no tab for ${JSON.stringify(c.tabId ?? c.tab ?? "(none: no Kraken tab open)")}: give tab as an id, a host or "active"`), { tabs }); }
    return t;
  }

  // ---- a page command, run by that tab's content script; a frozen tab answers "hung" instead of a silent timeout ----
  async function relay(tabId, c, timeout = T.relay) {
    const send = new Promise((res, rej) => {
      try { chrome.tabs.sendMessage(tabId, { t: "run", c }, (x) => { const le = chrome.runtime.lastError; le ? rej(new Error(le.message)) : res(x); }); } catch (e) { rej(e); }
    });
    try { return { tabId, ...(await within(send, timeout, `tab ${tabId}`)) }; }
    catch (e) {
      if (e instanceof Timeout) return { error: `tab ${tabId} is not answering (hung page?)`, hung: true, tabId, fix: { type: "reload", tab: tabId } };
      return { error: `tab ${tabId}: ${errText(e)} (no agent line on this page: chrome:// page, or opened before the extension; reload it)`, tabId };
    }
  }
  async function probe(tabId) { const t0 = Date.now(); const r = await relay(tabId, { type: "ping", id: `probe-${t0}` }, T.probe); return { tabId, answers: !r.error, ms: Date.now() - t0, ...(r.error ? { why: r.error } : { build: r.build }) }; }

  // ---- reload that works on a frozen page: reload -> replace (a new tab at the same address and place) ----
  // chrome.tabs.discard is NOT used: it crashed the whole browser (SIGSEGV) in every run of the Chromium simulation, on a
  // healthy tab too (24 Nov). Replacing the tab is proven: the frozen renderer goes with the closed tab.
  // reloaded = the new page's own agent answers a ping. "loading" alone is not proof: a frozen tab went to loading and
  // stayed frozen (test/sim-bridge.mjs, 24 Nov). A page with no agent (chrome://, about:) only has to finish loading.
  async function settled(tabId) {
    for (let waited = 0; waited < T.settle; waited += T.step) {
      await sleep(T.step);
      let t; try { t = await chrome.tabs.get(tabId); } catch { return { gone: true }; }
      if (t.status !== "complete") continue;
      if (!/^https?:/.test(t.url || "") || (await probe(tabId)).answers) return { tab: t };
    }
    return null;
  }
  async function reload(c) {
    const tab = await need(c), steps = []; let how = c.how || "auto";
    // a page that does not answer a ping is frozen: a soft reload does not free it (went to "loading" and stayed frozen)
    if (how === "auto" && /^https?:/.test(tab.url || "") && !tab.discarded && !(await probe(tab.id)).answers) { steps.push("probe: not answering"); how = "replace"; }
    if (how === "auto" || how === "soft") {
      try { await within(chrome.tabs.reload(tab.id, { bypassCache: !!c.hard }), 3000, "tabs.reload"); steps.push("reload"); } catch (e) { steps.push(`reload failed: ${errText(e)}`); }
      const s = await settled(tab.id);
      if (s && !s.gone) return { reloaded: true, how: "reload", tabId: tab.id, steps };
      if (how === "soft") return { reloaded: false, tabId: tab.id, steps, error: "the page did not come back" };
    }
    // the same address in a new tab at the same place, then the frozen one is closed. Never fronts a background tab: the
    // new one is active only if the old one was. The tab id changes: the answer says the new one.
    const fresh = await chrome.tabs.create({ url: tab.url, windowId: tab.windowId, index: tab.index + 1, active: !!tab.active }); steps.push("replace");
    try { await within(chrome.tabs.remove(tab.id), 4000, "tabs.remove"); steps.push("closed the frozen tab"); } catch (e) { steps.push(`old tab not closed: ${errText(e)}`); }
    return { reloaded: true, how: "replace", tabId: fresh.id, oldTabId: tab.id, steps };
  }

  // ---- eyes: CDP on the tab id, never fronting; force:true is the old picture of the screen (fronts the tab) ----
  async function look(tab, c) {
    if (c.force) {
      await chrome.tabs.update(tab.id, { active: true }); await chrome.windows.update(tab.windowId, { focused: true }); await sleep(500);
      const url = await chrome.tabs.captureVisibleTab(tab.windowId, { format: "jpeg", quality: +c.quality || 50 });
      return { jpeg: url.split(",")[1], tabId: tab.id, how: "screen (forced to the front)" };
    }
    const params = { format: "jpeg", quality: +c.quality || 45, ...(c.clip ? { clip: { scale: 1, ...c.clip } } : {}) };
    try { const r = await cdp(tab.id, "Page.captureScreenshot", params, +c.timeout || T.shot); return { jpeg: r.data, tabId: tab.id, how: "cdp", front: false }; }
    catch (e) { return { error: `no picture of tab ${tab.id}: ${errText(e)}`, tabId: tab.id, front: false, fix: tab.active ? undefined : "a background tab may not paint: read it with eval/read, or send force:true when Alex is not watching" }; }
  }
  async function front(tab, force) {
    if (quiet && !force) return { front: false, skipped: "quiet", tabId: tab.id };
    await chrome.tabs.update(tab.id, { active: true }); await chrome.windows.update(tab.windowId, { focused: true });
    return { front: true, tabId: tab.id };
  }

  // ---- any chrome.* call by name: {api:"tabs.reload", args:[id]} ----
  async function api(name, args) {
    const parts = String(name || "").replace(/^chrome\./, "").split("."), fn = parts.pop();
    let owner = chrome; for (const p of parts) owner = owner && owner[p];
    if (!owner || typeof owner[fn] !== "function") throw new Error(`no chrome.${name}`);
    const r = await owner[fn](...(Array.isArray(args) ? args : args === undefined ? [] : [args]));
    return r === undefined ? null : JSON.parse(JSON.stringify(r));
  }

  async function run(c) {
    await ready;
    switch (c.type) {
      case "ping": return { ok: true, build, where: "background", quiet };
      case "quiet": return { quiet: "on" in c ? await setQuiet(c.on) : quiet };
      case "tabs": case "list": {
        const tabs = (await chrome.tabs.query({})).map(brief);
        if (c.probe) { const ps = await Promise.all(tabs.map((t) => (/^https?:/.test(t.url || "") && !t.discarded ? probe(t.id) : { answers: null }))); tabs.forEach((t, i) => { t.answers = ps[i].answers; }); }
        return { ok: true, tabs, quiet };
      }
      case "probe": return probe((await need(c)).id);
      case "open": {
        const active = !!c.active && (!quiet || !!c.force);
        const t = await chrome.tabs.create({ url: String(c.url || "about:blank"), active, ...(c.windowId ? { windowId: +c.windowId } : {}) });
        return { opened: brief(t), ...(c.active && !active ? { skipped: "quiet: opened in the background" } : {}) };
      }
      case "activate": case "front": return front(await need(c), !!c.force);
      case "close": { const t = await need(c); await within(chrome.tabs.remove(t.id), 4000, "tabs.remove"); return { closed: t.id, url: t.url }; }
      case "reload": return reload(c);
      case "look": case "shot": return look(await need(c), c);
      // the phone's picture (build 857): the tab in front (default) with its viewport size and title in ONE answer, so the
      // phone refreshes on one round trip. Never fronts anything.
      case "screen": {
        const t0 = Date.now(), t = await need({ ...c, tab: c.tab ?? "active" }); let vp = null;
        try { const m = await cdp(t.id, "Page.getLayoutMetrics", {}, 3000); vp = m && (m.cssVisualViewport || m.layoutViewport); } catch {}
        const r = await look(t, { quality: c.quality, timeout: c.timeout });
        return { ...r, vw: vp ? vp.clientWidth : null, vh: vp ? vp.clientHeight : null, tab: brief(t), ms: Date.now() - t0 };
      }
      case "cdp": { const t = await need(c); return { tabId: t.id, result: await cdp(t.id, String(c.method), c.params, +c.timeout || T.cdp) }; }
      case "eval": {
        const t = await need(c);
        const r = await cdp(t.id, "Runtime.evaluate", { expression: String(c.js || ""), returnByValue: true, awaitPromise: true }, +c.timeout || T.cdp);
        return { tabId: t.id, value: r && r.result && r.result.value, exception: r && r.exceptionDetails && r.exceptionDetails.text };
      }
      case "detach": { const t = await need(c); try { await chrome.debugger.detach({ tabId: t.id }); } catch {} attached.delete(t.id); return { detached: t.id }; }
      case "bg": return { api: c.api, result: await api(c.api, c.args) };
      default: { const t = await need(c); return relay(t.id, c, +c.timeout || T.relay); }
    }
  }
  // errors come back as an answer, never a thrown line
  // and every command has a ceiling: the line runs commands in order, so one that never returns would block all after it
  async function answer(c) { try { return await within(run(c), c.timeout ? Math.max(T.ceiling, +c.timeout + 5000) : T.ceiling, `${c.type}`); } catch (e) { return { error: errText(e), ...(e && e.tabs ? { tabs: e.tabs } : {}) }; } }
  return { run: answer, cdp, detached, look, front, relay, probe, target, setQuiet, get quiet() { return quiet; }, ready };
}
