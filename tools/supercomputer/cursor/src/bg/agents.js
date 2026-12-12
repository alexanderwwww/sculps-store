// THE PAGE AGENT, SERVED LIVE (build 857, Alex 24 Nov: "no more manual installs"). What changes often on the trading pages
// (the GTA timer first, and every widget after it) is NOT in the extension: the daytrader worker serves it as versioned
// JS (/x/version.json + /x/agent.js?v=N) and this core injects it into the trading tabs with the DevTools protocol
// (Runtime.evaluate in the page's own world, past its CSP) on every page load and whenever the version changes.
//   A new version: background trading tabs reload by themselves (never fronted); the tab in front is swapped in place
//   (the old agent's __scxStop, then the new one) unless quiet is off, when it reloads too. Other tabs (YouTube) are never
//   touched. A Kraken tab with an order in flight is swapped in place, never reloaded.
// Pure factory like the bridge: chrome, fetch and the CDP call are passed in (test/agents.test.mjs drives it).
const hostOf = (u) => { try { return new URL(u).hostname; } catch { return ""; } };

export function createAgents({ chrome, cdp, base, fetchFn = (...a) => fetch(...a), quiet = () => true, busy = () => false, cfg = () => ({}), log = () => {} }) {
  let cur = null; // {v, matches, url, code}
  const tabV = new Map(); // tabId -> version running there
  let lastCheck = 0, lastError = null;
  const adopted = new Set(); // other pages that carry a TradingView chart (their content script asked): they get it too
  const matches = (url, id) => !!cur && (cur.matches.includes(hostOf(url)) || adopted.has(id));

  async function inject(tab) {
    if (!cur || !tab || !/^https?:/.test(tab.url || "") || !matches(tab.url, tab.id)) return null;
    try {
      // the switches the popup sets (chart signals on/off) go in front of the served code
      const r = await cdp(tab.id, "Runtime.evaluate", { expression: `window.__scxCfg = ${JSON.stringify(cfg())};\n${cur.code}`, returnByValue: true, awaitPromise: false });
      if (r && r.exceptionDetails) throw new Error(r.exceptionDetails.text || "exception");
      tabV.set(tab.id, cur.v); return cur.v;
    } catch (e) { tabV.delete(tab.id); lastError = `tab ${tab.id}: ${String((e && e.message) || e)}`; log(lastError); return null; }
  }
  // a version change: reload the background trading tabs, swap the front one in place (or reload it when quiet is off)
  async function roll() {
    const tabs = await chrome.tabs.query({}), done = [];
    for (const t of tabs) {
      if (!matches(t.url, t.id)) continue;
      const kraken = hostOf(t.url) === "pro.kraken.com";
      if ((t.active && quiet()) || (kraken && busy())) { done.push({ tab: t.id, how: "swapped", v: await inject(t) }); continue; }
      try { await chrome.tabs.reload(t.id); done.push({ tab: t.id, how: "reloaded" }); } catch (e) { done.push({ tab: t.id, error: String(e && e.message || e) }); }
    }
    return done;
  }
  async function check(force) {
    if (!base) return { v: null, error: "no agent address" };
    if (!force && Date.now() - lastCheck < 20000) return status();
    lastCheck = Date.now();
    try {
      const m = await (await fetchFn(`${base}/version.json?t=${Date.now()}`, { cache: "no-store" })).json();
      if (!m || m.v == null) throw new Error("version.json has no v");
      if (cur && String(cur.v) === String(m.v)) return status();
      const code = await (await fetchFn(new URL(m.js || `agent.js?v=${m.v}`, `${base}/`).href, { cache: "no-store" })).text();
      const first = !cur; cur = { v: m.v, matches: m.matches || [], code }; lastError = null;
      if (first) { for (const t of await chrome.tabs.query({})) if (matches(t.url, t.id)) await inject(t); return { ...status(), changed: "first" }; }
      return { ...status(), changed: true, rolled: await roll() };
    } catch (e) { lastError = `version check: ${String((e && e.message) || e)}`; return status(); }
  }
  // every finished page load of a trading tab gets the agent (a reload, a new tab, a navigation)
  function onUpdated(tabId, info, tab) { if (info.status === "complete" && cur && matches(tab.url, tabId)) inject(tab); else if (info.status === "loading") { tabV.delete(tabId); adopted.delete(tabId); } }
  // a page outside the list whose content script found a TradingView chart frame
  async function adopt(tab) { if (!tab || adopted.has(tab.id) && tabV.has(tab.id)) return tabV.get(tab.id) || null; adopted.add(tab.id); if (!cur) await check(true); return inject(tab); }
  // a switch changed (popup): every tab running the agent gets it again in place (no reload)
  async function reinject() { const out = {}; for (const t of await chrome.tabs.query({})) if (matches(t.url, t.id)) out[t.id] = await inject(t); return out; }
  function status() { return { v: cur ? cur.v : null, matches: cur ? cur.matches : [], tabs: Object.fromEntries(tabV), error: lastError }; }
  async function cmd(c) { return c.check || c.force ? check(true) : status(); }
  return { check, inject, onUpdated, status, cmd, roll, adopt, reinject, forget: (id) => { tabV.delete(id); adopted.delete(id); } };
}
