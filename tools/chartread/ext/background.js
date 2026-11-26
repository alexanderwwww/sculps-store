/* chartread shell: capture, page detection, data fetching for the panel, and engine updates.
   The engine (analysis + panel UI) is data the shell hands to the sandboxed panel; a newer engine
   published at UPDATE_BASE/version.json is used from the next read, no re-install. */
const SHELL_BUILD = 2;
const UPDATE_BASE = "https://chartread.gardenbuddystore.workers.dev";
const HOSTS = ["data-api.binance.vision", "api.binance.com", "query1.finance.yahoo.com", "query2.finance.yahoo.com", "api.hyperliquid.xyz", "api.dexscreener.com", "api.geckoterminal.com", "chartread.gardenbuddystore.workers.dev"];
const DEFAULT_PROBES = {
  tf: ["#header-toolbar-intervals button[aria-checked='true']", "#header-toolbar-intervals button[aria-pressed='true']", "[data-name='header-toolbar-intervals'] button[aria-checked='true']", "#header-toolbar-intervals button[class*='isActive']", "#header-toolbar-intervals [data-role='button'] [class*='value']", "#header-toolbar-intervals button"],
  symbol: ["#header-toolbar-symbol-search [class*='text']", "#header-toolbar-symbol-search", "[data-name='legend-source-title']"]
};

async function store(k, v) { if (v === undefined) return (await chrome.storage.local.get(k))[k]; await chrome.storage.local.set({ [k]: v }); }

/* engine update: version.json {engine, engineUrl, shell, zip}; checked at most every 10 minutes and on every read */
async function checkUpdate(force) {
  const last = (await store("upd.checked")) || 0;
  if (!force && Date.now() - last < 10 * 60e3) return store("upd.info");
  try {
    const r = await fetch(UPDATE_BASE + "/version.json?ts=" + Date.now(), { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const info = await r.json(); await store("upd.checked", Date.now()); await store("upd.info", info);
    const have = (await store("engine")) || {};
    if (info.engine && info.engine !== have.build && info.engineUrl) {
      const code = await (await fetch(new URL(info.engineUrl, UPDATE_BASE).href + "?b=" + info.engine, { cache: "no-store" })).text();
      if (code.includes("ChartRead") && code.includes("ENGINE_BUILD")) await store("engine", { build: info.engine, code, at: Date.now() });
    }
    if (info.probes) await store("probes", info.probes);
    return info;
  } catch (e) { return store("upd.info"); }
}
chrome.runtime.onInstalled.addListener(() => { chrome.alarms.create("upd", { periodInMinutes: 30 }); checkUpdate(true); });
chrome.alarms.onAlarm.addListener(a => { if (a.name === "upd") checkUpdate(true); });

/* runs inside the page (every frame): url, title and what the chart's own toolbar says */
function probe(sel) {
  const txt = list => { for (const s of list) { try { const e = document.querySelector(s); const t = e && (e.getAttribute("data-value") || e.getAttribute("aria-label") || e.textContent || "").trim(); if (t) return t.slice(0, 40); } catch (_) {} } return null; };
  let tf = txt(sel.tf); if (tf) { const m = tf.match(/(\d+\s*[a-zA-Z]*|[DWM])\b/); tf = m ? m[1].replace(/\s+/g, "") : tf; }
  return { url: location.href, title: document.title, tf, symbol: txt(sel.symbol), top: window === window.top };
}

/* runs in the page's own world: TradingView's chart object knows the exact symbol, timeframe, visible time and price range */
function tvProbe() {
  try {
    const api = window.TradingViewApi; if (!api || !api.activeChart) return null;
    const c = api.activeChart(), out = { symbol: c.symbol(), resolution: c.resolution(), range: c.getVisibleRange() };
    try { out.price = c.getPanes()[0].getMainSourcePriceScale().getVisiblePriceRange(); } catch (_) {}
    const pane = document.querySelector(".chart-markup-table.pane") || document.querySelector(".chart-gui-wrapper");
    if (pane) { const r = pane.getBoundingClientRect(); out.pane = { left: r.left, top: r.top, width: r.width, height: r.height }; }
    return JSON.parse(JSON.stringify(out));
  } catch (e) { return { error: String(e.message || e) }; }
}

async function read(tab) {
  if (!tab || !tab.id || /^(chrome|edge|about|chrome-extension):/.test(tab.url || "")) return;
  try { await chrome.tabs.sendMessage(tab.id, { type: "hide" }); await new Promise(r => setTimeout(r, 260)); } catch (_) {}
  let shot = null, shotErr = null;
  try { shot = await chrome.tabs.captureVisibleTab(tab.windowId, { format: "jpeg", quality: 82 }); } catch (e) { shotErr = String(e.message || e); }
  const probes = (await store("probes")) || DEFAULT_PROBES;
  let frames = [];
  try { frames = (await chrome.scripting.executeScript({ target: { tabId: tab.id, allFrames: true }, func: probe, args: [probes] })).map(r => r.result).filter(Boolean); } catch (_) {}
  const topf = frames.find(f => f.top) || { url: tab.url, title: tab.title };
  let tv = null;
  try { tv = (await chrome.scripting.executeScript({ target: { tabId: tab.id }, world: "MAIN", func: tvProbe }))[0].result; } catch (_) {}
  const page = { url: topf.url || tab.url, title: topf.title || tab.title, hints: frames.map(f => ({ tf: f.tf, symbol: f.symbol })), tv };
  const info = await checkUpdate(false).catch(() => null);
  const eng = (await store("engine")) || null;
  await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["content.js"] });
  await chrome.tabs.sendMessage(tab.id, { type: "select", shot, shotErr, shotAt: Date.now(), page, shell: { build: SHELL_BUILD },
    update: info ? { shell: info.shell, zip: info.zip, engine: info.engine } : null, engine: eng && eng.code ? { build: eng.build, code: eng.code } : null });
}
chrome.action.onClicked.addListener(tab => { read(tab).catch(e => console.warn("chartread", e)); });

/* the panel's requests, relayed by content.js */
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (msg.type !== "rpc") return;
  (async () => {
    const { method, args = {} } = msg;
    if (method === "fetch") {
      const u = new URL(args.url); if (!HOSTS.includes(u.hostname)) throw new Error("host not allowed: " + u.hostname);
      const r = await fetch(u.href, { method: args.method || "GET", body: args.body, headers: args.body ? { "content-type": "application/json" } : undefined, cache: "no-store" });
      const t = await r.text(); if (!r.ok) throw new Error(`${u.hostname} answered ${r.status}`);
      return JSON.parse(t);
    }
    if (method === "get") return (await store("data." + args.key)) ?? null;
    if (method === "set") { await store("data." + args.key, args.value); return true; }
    if (method === "update") return checkUpdate(true);
    if (method === "reread") { const tab = await chrome.tabs.get(sender.tab.id); await read(tab); return true; }
    throw new Error("unknown method " + method);
  })().then(v => reply({ ok: true, v }), e => reply({ ok: false, e: String(e.message || e) }));
  return true;
});

/* agent line: other extensions/pages of Alex's never needed; the agent drives tests through chrome.runtime in Playwright */
self.chartread = { read, checkUpdate, SHELL_BUILD };
