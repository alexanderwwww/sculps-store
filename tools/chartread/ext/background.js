/* chartread shell: capture, page detection, data fetching for the panel, and engine updates.
   The engine (analysis + panel UI) is data the shell hands to the sandboxed panel; a newer engine
   published at UPDATE_BASE/version.json is used from the next read, no re-install. */
const SHELL_BUILD = 6;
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

/* runs inside the page (every frame, isolated world): url, title, what the chart's own toolbar says, the site's saved interval,
   and the biggest canvas (the plot), in top-window coordinates */
function probe(sel) {
  const TF = /^(\d{1,3}\s?(s|m|min|h|H|d|D|w|W|M)|[DWM]|\d{1,4})$/;
  const txt = list => { for (const s of list) { try { const e = document.querySelector(s); const t = e && (e.getAttribute("data-value") || e.getAttribute("aria-label") || e.textContent || "").trim(); if (t) return t.slice(0, 40); } catch (_) {} } return null; };
  let tf = txt(sel.tf), tfHow = tf ? "toolbar" : null; if (tf) { const m = tf.match(/(\d+\s*[a-zA-Z]*|[DWM])\b/); tf = m ? m[1].replace(/\s+/g, "") : tf; }
  // offset of this frame inside the top window (same-origin parents only)
  let ox = 0, oy = 0, reach = true;
  try { for (let w = window; w !== w.top; w = w.parent) { const fe = w.frameElement; if (!fe) { reach = false; break; } const r = fe.getBoundingClientRect(); ox += r.left + fe.clientLeft; oy += r.top + fe.clientTop; } } catch (_) { reach = false; }
  // the site's own saved interval: Binance keeps it in localStorage chart_spot / chart_futures {state:{interval:"1d"}}
  const saved = [];
  try { for (let k = 0; k < localStorage.length; k++) { const key = localStorage.key(k); if (!/^chart_/.test(key)) continue;
    try { const v = JSON.parse(localStorage.getItem(key)); const iv = v && v.state && v.state.interval; if (typeof iv === "string") saved.push({ key, interval: iv }); } catch (_) {} } } catch (_) {}
  // interval buttons: Binance gives each one id="15m" and paints the chosen one bright; other sites mark it aria-pressed/selected/active
  let active = null;
  try {
    const ids = [...document.querySelectorAll("[id]")].filter(e => /^(\d{1,3}[smhdwM]|time)$/.test(e.id) && e.getClientRects().length);
    if (ids.length >= 3) {
      const lum = e => { const m = getComputedStyle(e).color.match(/\d+(\.\d+)?/g) || [0, 0, 0]; return 0.299 * m[0] + 0.587 * m[1] + 0.114 * m[2]; };
      const L = ids.map(e => ({ e, l: lum(e) })).sort((a, b) => b.l - a.l);
      if (L[0].l - L[1].l > 40 && L[0].e.id !== "time") active = { tf: L[0].e.id, how: "the highlighted interval button" };
    }
    // other sites: a button the page marks aria-pressed/selected/checked, among 3+ sibling interval buttons (a lone "active" class
    // is not trusted: on Hyperliquid a quick-pick "5m" stayed highlighted while the chart ran on 15m)
    if (!active) for (const e of document.querySelectorAll("[aria-pressed='true'],[aria-selected='true'],[aria-checked='true']")) {
      const t = (e.textContent || "").trim(), sib = e.parentElement ? [...e.parentElement.children].filter(x => TF.test((x.textContent || "").trim())).length : 0;
      if (t.length <= 5 && TF.test(t) && sib >= 3 && e.getClientRects().length) { active = { tf: t, how: "the page's selected interval button" }; break; }
    }
  } catch (_) {}
  // the plot: the biggest visible canvas (pixel mapping when no chart API answers)
  let plot = null;
  try { for (const c of document.querySelectorAll("canvas")) { const r = c.getBoundingClientRect(); if (r.width * r.height > (plot ? plot.width * plot.height : 40000) && r.width > 200 && r.height > 120) plot = { left: r.left + ox, top: r.top + oy, width: r.width, height: r.height }; } } catch (_) {}
  return { url: location.href, title: document.title, tf, tfHow, saved, active, plot: reach ? plot : null, symbol: txt(sel.symbol), top: window === window.top };
}

/* runs in the page's own world, every frame: a TradingView chart object (tradingview.com's TradingViewApi, or the charting library's
   tradingViewApi that Hyperliquid, Kraken Pro/Prop, Binance's "TradingView" tab and GMGN embed in an iframe) knows the exact symbol,
   timeframe, visible time and price range. Same-origin child frames (about:blank, blob:) are read from here too. */
async function tvProbe() {
  const found = [];
  /* build 6: TradingView's OWN bars of another resolution, asked of tradingview.com's own chart connection in a separate chart session
     (probed live 27 Nov: chartModel().chartApi()._chartApi.createSession / chartCreateSession / resolveSymbol / createSeries; a logged-out
     session takes ONE series, so one session per request). His chart is not touched: own session, removed after. Answers
     [t s, o, h, l, c, v] sorted, or {err}. 1D = TradingView's daily candles exactly as it draws them (holidays and half days folded its way). */
  const tvBars = (c, res, count) => new Promise(done => {
    let api = null, sid = "", timer = 0, over = false; const got = new Map();
    const fin = err => { if (over) return; over = true; clearTimeout(timer); try { api.chartDeleteSession(sid); } catch (_) {} try { api.removeSession(sid); } catch (_) {}
      done({ bars: [...got.values()].sort((a, b) => a[0] - b[0]), err: err || null }); };
    try {
      const ms = c.chartModel().mainSeries(); api = c.chartModel().chartApi()._chartApi;
      if (!api || typeof api.createSession !== "function" || typeof api.createSeries !== "function") return done({ bars: [], err: "no chart connection on this page" });
      sid = "cs_cr" + Math.random().toString(36).slice(2, 12);
      const on = m => { if (!m || over) return;
        if (m.method === "data_update") { for (const p of (m.params && m.params.plots) || []) { const v = p && p.value; if (v && v[0] > 0 && v[4] > 0) got.set(v[0], [v[0], +v[1], +v[2], +v[3], +v[4], +v[5] || 0]); } }
        else if (m.method === "series_completed") fin(null);
        else if (/error/.test(m.method)) fin(m.method + ": " + JSON.stringify(m.params).slice(0, 120)); };
      timer = setTimeout(() => fin("no answer in 6 s"), 6000);
      api.createSession(sid, { onMessage: on }); api.chartCreateSession(sid, true);
      api.resolveSymbol(sid, "sds_sym_1", "=" + JSON.stringify(ms._getResolvingSymbolObject()), on);
      api.createSeries(sid, "sds_1", "s1", "sds_sym_1", res, count, null, on);
    } catch (e) { fin(String(e && e.message || e)); }
  });
  const one = async (w, ox, oy) => {
    // tradingview.com: window.TradingViewApi; the charting library: window.tradingViewApi (its frame ALSO has a TradingViewApi
    // without activeChart, seen on Hyperliquid 26 Nov), so take whichever one can give the chart
    let api = null; try { api = [w.TradingViewApi, w.tradingViewApi].find(x => x && typeof x.activeChart === "function"); } catch (_) { return; }
    if (api) {
      try {
        const c = api.activeChart(), out = { symbol: c.symbol(), resolution: c.resolution(), range: c.getVisibleRange() };
        try { out.price = c.getPanes()[0].getMainSourcePriceScale().getVisiblePriceRange(); } catch (_) {}
        // the empty space right of the last candle, in candles (its clock time can span a closed session: 26 Nov, Thanksgiving)
        try { const ts = c.getTimeScale(); out.rightOffset = ts.rightOffset(); out.barSpacing = ts.barSpacing(); out.scaleWidth = ts.width(); } catch (_) {}
        // build 4: the chart's OWN time under the pixels and its last real candle. Exact over
        // closed sessions and holidays (26 Nov: CME halted 13:00-18:00 NY), so the rectangle needs no counting at all.
        // runs [x where a candle starts, its time], walked pixel by pixel (at most 2,000 steps), so an edge lands on the right candle
        try { const ts = c.getTimeScale(), bs = ts.barSpacing(), W = ts.width(), step = Math.max(1, W / 2000); out.times = []; let prev;
          for (let x = 0; x < W; x += step) { let t = ts.coordinateToTime(x); t = t == null ? null : t; if (t !== prev) { out.times.push([Math.round(x * 10) / 10, t]); prev = t; } }
          if (ts.rightOffset() > 0) { const t = ts.coordinateToTime(W - (ts.rightOffset() + 0.5) * bs); if (t != null) out.lastBar = t; } } catch (_) {}
        // the chart's own last candle (time, close): fresher-or-not is judged against what HE sees, and a stand-in is priced to it
        try { const d = c.getSeries().data().last(); if (d && d.value && d.value[0] > 0) { out.lastBar = d.value[0]; out.lastClose = d.value[4]; } } catch (_) {}
        // build 5: the chart's OWN candles [time s, o, h, l, c, v], exactly what he sees (tradingview.com loads 300 at first, more when
        // he scrolls back). Yahoo's NQ=F/GC=F 15m stopped for a day on 26-27 Nov while TradingView kept drawing: these come first.
        try { const bars = []; c.getSeries().data().each((i, v) => { if (v && v[0] > 0 && v[4] > 0) bars.push([v[0], v[1], v[2], v[3], v[4], v[5] || 0]); return false; });
          if (bars.length) out.bars = bars.slice(-3000); } catch (_) {}
        // build 6: the feed's delay (CME on a logged-out chart: 600 s), whether the market is open now, the exchange's time zone
        try { const x = c.symbolExt(); if (x) { out.delay = +x.delay || 0; out.type = x.type || null; } } catch (_) {}
        try { const m = c.marketStatus(); out.market = m && typeof m.value === "function" ? m.value() : null; if (m && m.release) m.release(); } catch (_) {}
        try { out.tz = c.chartModel().mainSeries().symbolInfo().timezone || null; } catch (_) {}
        // build 6: TradingView's own daily candles (prior day, day open), and on 1m-10m more of the chart's own timeframe (the chart loads
        // 300 = 5 h on 1m, too short for the day): both from TradingView itself, never from another feed
        const res = String(out.resolution || ""), mins = /^\d+$/.test(res) ? +res : 0;
        if (mins > 0 && mins < 1440) {
          const need = Math.min(3000, Math.ceil(52 * 60 / mins)), have = out.bars ? out.bars.length : 0;
          const [d, x] = await Promise.all([tvBars(c, "1D", 15), need > have ? tvBars(c, res, need) : Promise.resolve(null)]);
          if (d.bars.length) out.daily = d.bars; if (d.err) out.dailyErr = d.err;
          if (x && x.bars.length && out.bars && out.bars.length) {
            // the chart's own bars win; the longer request must agree with them on every CLOSED bar both have, or it is not used
            const mine = new Map(out.bars.map(v => [v[0], v])), lastT = out.bars[out.bars.length - 1][0]; let diff = 0, both = 0;
            for (const v of x.bars) { const m = mine.get(v[0]); if (m && v[0] < lastT) { both++; if ([1, 2, 3, 4].some(k => m[k] !== v[k])) diff++; } }
            out.more = { n: x.bars.length, both, diff, err: x.err };
            if (!diff && both >= Math.min(20, have - 1)) out.bars = [...x.bars.filter(v => v[0] < out.bars[0][0]), ...out.bars];
          } else if (x) out.more = { n: 0, err: x.err };
        }
        const d = w.document, pane = d.querySelector(".chart-markup-table.pane") || d.querySelector(".chart-gui-wrapper");
        if (pane) { const r = pane.getBoundingClientRect(); out.pane = { left: r.left + ox, top: r.top + oy, width: r.width, height: r.height }; }
        found.push(JSON.parse(JSON.stringify(out)));
      } catch (e) { found.push({ error: String(e.message || e) }); }
    }
    let frames = []; try { frames = [...w.document.querySelectorAll("iframe")]; } catch (_) {}
    for (const f of frames) { try { const r = f.getBoundingClientRect(); if (f.contentWindow && f.contentWindow.document) await one(f.contentWindow, ox + r.left + f.clientLeft, oy + r.top + f.clientTop); } catch (_) {} }
  };
  let ox = 0, oy = 0, reach = true;
  try { for (let w = window; w !== w.top; w = w.parent) { const fe = w.frameElement; if (!fe) { reach = false; break; } const r = fe.getBoundingClientRect(); ox += r.left + fe.clientLeft; oy += r.top + fe.clientTop; } } catch (_) { reach = false; }
  if (window !== window.top && reach) return [];   // the top frame already walked into this one
  await one(window, ox, oy);
  if (!reach) found.forEach(x => { delete x.pane; });   // cannot place a cross-origin frame's pane on the screen
  return found;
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
  let charts = [];
  try { charts = (await chrome.scripting.executeScript({ target: { tabId: tab.id, allFrames: true }, world: "MAIN", func: tvProbe })).flatMap(r => r.result || []); } catch (_) {}
  // the biggest chart on the screen is the one he is looking at
  const area = c => c.pane ? c.pane.width * c.pane.height : 0;
  const tv = charts.filter(c => c && c.symbol && !c.error).sort((a, b) => area(b) - area(a))[0] || charts.find(c => c && c.error) || null;
  const plots = frames.map(f => f.plot).filter(Boolean).sort((a, b) => b.width * b.height - a.width * a.height);
  const page = { url: topf.url || tab.url, title: topf.title || tab.title, hints: frames.map(f => ({ tf: f.tf, tfHow: f.tfHow, symbol: f.symbol, saved: f.saved, active: f.active })), tv, plot: plots[0] || null };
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
