// SUPERCOMPUTER X, served (build 857, 24 Nov 2026: Alex: "no more manual installs").
//   /x/version.json  {v, matches, js}     the page agent's version and the trading hosts it runs on
//   /x/agent.js?v=N                       the page agent itself: the extension's core injects it into every trading tab
//                                         (DevTools Runtime.evaluate, the page's own world) on each load and on a new v
//   /x/ext/version.json {build, zip, sha256, size}   the extension build the core's update helper installs by itself
//   /x/ext/<zip>                          that zip (written by tools/supercomputer/cursor/pack.sh into ../x/)
// Publishing = deploying this worker (the Cloudflare token is the only way to change what runs on his trading pages).
// A new page-agent version: change the code below and bump AGENT_V. The GTA timer is tools/supercomputer/banner.js (the
// same file pnlfeed.py injects), windows from tools/supercomputer/schedule.json (baked from schedule.py by build.mjs).
import BANNER from "../../supercomputer/banner.js";
import PRICEDOWN from "./pricedown.mjs";
import SCHED from "../../supercomputer/schedule.json";
import EXT from "../x/ext.json";
import ZIP from "../x/ext.zip";
import { xscalper } from "../../supercomputer/pine/xscalper.js";
import { tfOf, sourceFor, aggregate } from "../../supercomputer/pine/tf.js";

export const AGENT_V = 10;
export const MATCHES = ["pro.kraken.com", "www.tradingview.com", "app.hyperliquid.xyz", "gmgn.ai"];
// the GTA timer shows on these hosts; the chart signals on every page with a TradingView chart (the core also injects the
// agent into any other page whose content script finds a TradingView charting-library frame)

// runs in the trading page. Self-contained: it is sent as source text.
function agentMain(X) {
  if (typeof window.__scxStop === "function") { try { window.__scxStop(); } catch (e) {} }
  window.__scxV = X.v; document.documentElement.dataset.scx = String(X.v);
  // whale-alert squares: off the sites' top-right buttons, to the bottom left (Alex 24 Nov: "on the left side so it doesn't bother")
  const moveSig = () => { const h = document.getElementById("sc-signals"), w = h && h.shadowRoot && h.shadowRoot.querySelector(".wrap"); if (w && w.dataset.moved !== "1") { const T = { "www.tradingview.com": 290, "pro.kraken.com": 470, "app.hyperliquid.xyz": 470 }; w.style.top = (T[location.hostname] || 300) + "px"; w.style.right = "auto"; w.style.left = "64px"; w.style.bottom = "auto"; w.dataset.moved = "1"; } };
  moveSig(); clearInterval(window.__scxSig); window.__scxSig = setInterval(moveSig, 3000);
  window.__scxStop = () => {
    try { clearInterval(window.__scTime); window.__scTime = null; const b = document.getElementById("sc-time"); if (b) b.remove(); } catch (e) {}
    try { if (typeof window.__scxChartStop === "function") window.__scxChartStop(); } catch (e) {}
  };
}

// X SCALPER ON THE CHART (Alex 24 Nov: "for ALL charts automatically when I open them, even where the site doesn't allow
// it"). Runs in the page's own world (injected past its CSP). Finds the TradingView chart API the page carries
// (tradingview.com: TradingViewApi; sites that embed TradingView's charting library: the widget or the frame's
// tradingViewApi), reads the candles (the chart's own exportData first, else public candles for that symbol: Hyperliquid
// candleSnapshot, GeckoTerminal for a gmgn.ai token), runs the shared port of x-scalper.pine and draws it with the chart's
// own drawing tools: the ribbon and the OB/OS bands as lines, BUY/SELL arrows, target/stop boxes, R and TP marks, and a
// last-signal badge at the chart's top right. Redrawn on a symbol or timeframe change and on each new candle.
// TO VERIFY ON THE FIRST LIVE RUN (proven only on the stand-in chart in test/sim-x.mjs): where Kraken, Hyperliquid and
// GMGN keep the widget, exportData's columns, the shape names/overrides (polyline, rectangle, arrow_up/down, text), the
// symbol names each site uses, the gmgn.ai address pattern /<chain>/token/<address>.
function chartMain(X, xscalper, TF) {
  if (typeof window.__scxChartStop === "function") { try { window.__scxChartStop(); } catch (e) {} }
  const cfg = window.__scxCfg || {};
  if (cfg.chart === false) return "chart off";
  // TradingView's free plan allows 30 drawings in total; the overlay hit it and covered the chart with an upgrade pop-up
  // (24 Nov). On tradingview.com X Scalper goes in as a real Pine indicator instead (x/pine_install.py), not as drawings.
  const G = "#2ee07a", R = "#ff4d5e";
  // Alex 24 Nov: every chart grey with black-and-white candles (white = up, black = down)
  const LOOK = { "paneProperties.backgroundType": "solid", "paneProperties.background": "#3b3b41", "paneProperties.vertGridProperties.color": "#46464d", "paneProperties.horzGridProperties.color": "#46464d",
    "mainSeriesProperties.candleStyle.upColor": "#ffffff", "mainSeriesProperties.candleStyle.downColor": "#000000", "mainSeriesProperties.candleStyle.borderUpColor": "#ffffff", "mainSeriesProperties.candleStyle.borderDownColor": "#000000",
    "mainSeriesProperties.candleStyle.wickUpColor": "#e6e6e6", "mainSeriesProperties.candleStyle.wickDownColor": "#111111", "mainSeriesProperties.candleStyle.drawBorder": true,
    "mainSeriesProperties.hollowCandleStyle.upColor": "#ffffff", "mainSeriesProperties.hollowCandleStyle.downColor": "#000000" };
  function look(c) { const done = []; for (const t of [c, ...wins().flatMap((w) => ["TradingViewApi", "tradingViewApi", "tvWidget", "widget"].map((k) => { try { return w[k]; } catch (e) { return null; } }))]) {
      try { if (t && typeof t.applyOverrides === "function") { t.applyOverrides(LOOK); done.push(1); } } catch (e) {} } return done.length; }
  // intervals each public source really has (read 24 Nov: Hyperliquid candleSnapshot answered all of these, 45m and 3h
  // were refused; GeckoTerminal ohlcv has minute 1/5/15, hour 1/4/12, day 1). Others are built from a finer one (TF.aggregate).
  const HL = ["1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "8h", "12h", "1d", "3d", "1w", "1M"].map((iv) => { const m = iv.match(/^(\d+)([mhdwM])$/); return { iv, unit: m[2], n: +m[1] }; });
  const GT = [["minute", 1, "m"], ["minute", 5, "m"], ["minute", 15, "m"], ["hour", 1, "h"], ["hour", 4, "h"], ["hour", 12, "h"], ["day", 1, "d"]].map(([p, n, unit]) => ({ iv: `${p}/${n}`, unit, n }));
  const IVMS = { m: 60e3, h: 36e5, d: 864e5, w: 6048e5, M: 31 * 864e5 };
  const st = { chart: null, ids: [], key: "", timer: null, subs: [], stopped: false, src: null, err: null, drawn: 0, at: 0, tried: 0, busy: false, again: false };
  window.__scxChartState = st;
  const wins = () => { const w = [window]; for (const f of document.querySelectorAll("iframe")) { try { if (f.contentWindow && f.contentWindow.document) w.push(f.contentWindow); } catch (e) {} } return w; };
  if (location.hostname.endsWith("tradingview.com")) { let n = 0; const t = setInterval(() => { try { const c = window.TradingViewApi && window.TradingViewApi.activeChart(); if (c && look(c)) clearInterval(t); } catch (e) {} if (++n > 30) clearInterval(t); }, 2000); return "tradingview: pine indicator"; }
  function findChart() {
    for (const w of wins()) for (const k of ["TradingViewApi", "tradingViewApi", "tvWidget", "widget", "tvChart"]) {
      try { const a = w[k]; if (a && typeof a.activeChart === "function") { const c = a.activeChart(); if (c && typeof c.createShape === "function") return c; } } catch (e) {}
    }
    return null;
  }
  const res = () => { try { return String(st.chart.resolution()); } catch (e) { return "15"; } };
  const sym = () => { try { return String(st.chart.symbol() || ""); } catch (e) { return ""; } };
  function parseExport(d) {
    if (!d || !Array.isArray(d.data) || !Array.isArray(d.schema)) return [];
    const ix = (name) => d.schema.findIndex((s) => String(s.plotTitle || s.title || "").toLowerCase() === name);
    const ti = d.schema.findIndex((s) => s.type === "time"), o = ix("open"), h = ix("high"), l = ix("low"), c = ix("close"), v = ix("volume");
    if (ti < 0 || o < 0 || h < 0 || l < 0 || c < 0) return [];
    return d.data.map((r) => ({ t: r[ti] < 1e12 ? r[ti] * 1000 : r[ti], o: +r[o], h: +r[h], l: +r[l], c: +r[c], v: v >= 0 ? +r[v] : null })).filter((b) => isFinite(b.c));
  }
  async function candles() {
    // 1. the chart's own candles, at whatever timeframe it shows
    try { if (typeof st.chart.exportData === "function") { const b = parseExport(await st.chart.exportData({ includeTime: true, includeSeries: true, includedStudies: [] })); if (b.length >= 30) { st.src = "chart"; return b; } } } catch (e) {}
    // 2. public candles at that timeframe, built from a finer interval when the source lacks it (45m, 3h, 2D, weekly...)
    const tf = TF.tfOf(res()), host = location.hostname;
    const g = location.pathname.match(/^\/(sol|eth|base|bsc)\/token\/([A-Za-z0-9]+)/);
    if (host === "gmgn.ai" && g) { // GeckoTerminal public OHLCV (read 24 Nov: [sec, o, h, l, c, v], newest first, CORS *)
      const net = { sol: "solana", eth: "eth", base: "base", bsc: "bsc" }[g[1]];
      const pools = await (await fetch(`https://api.geckoterminal.com/api/v2/networks/${net}/tokens/${g[2]}/pools?page=1`)).json();
      const pool = pools.data && pools.data[0] && pools.data[0].attributes.address;
      const src = TF.sourceFor(tf, GT); if (!src) throw new Error(`no public candles for ${res()}`);
      const [period, agg] = src.iv.split("/");
      const j = await (await fetch(`https://api.geckoterminal.com/api/v2/networks/${net}/pools/${pool}/ohlcv/${period}?aggregate=${agg}&limit=1000&currency=usd`)).json();
      const raw = j.data.attributes.ohlcv_list.map((r) => ({ t: r[0] * 1000, o: r[1], h: r[2], l: r[3], c: r[4], v: r[5] })).reverse();
      st.src = `geckoterminal ${src.iv}${src.agg ? " -> " + res() : ""}`; return src.agg ? TF.aggregate(raw, tf) : raw;
    }
    // crypto by its base coin: Hyperliquid candleSnapshot (read 24 Nov: {t ms, o, h, l, c, v} strings, CORS *)
    let coin = sym().split(":").pop().toUpperCase().replace(/[-_/]?(USDT|USDC|USD|PERP)(\.P)?$/, "").replace(/^PF_/, "").replace(/^XBT$/, "BTC");
    if (!coin) throw new Error("no symbol");
    const src = TF.sourceFor(tf, HL); if (!src) throw new Error(`no public candles for ${res()}`);
    const now = Date.now(), base = HL.find((h) => h.iv === src.iv), span = Math.min(5000, 500 * (src.per || 31)) * base.n * IVMS[base.unit];
    const j = await (await fetch("https://api.hyperliquid.xyz/info", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ type: "candleSnapshot", req: { coin, interval: src.iv, startTime: now - span, endTime: now } }) })).json();
    if (!Array.isArray(j) || !j.length) { // not a Hyperliquid coin: indexes, gold, stocks through our line's Yahoo reader (Nasdaq etc.)
      const Y = { NAS100: "NQ=F", NAS100USD: "NQ=F", US100: "NQ=F", NQ: "NQ=F", NQ1: "NQ=F", MNQ1: "NQ=F", NDX: "^NDX", SPX500: "ES=F", SPX500USD: "ES=F", US500: "ES=F", ES1: "ES=F", SPX: "^GSPC", XAUUSD: "GC=F", GOLD: "GC=F", XAU: "GC=F", XAGUSD: "SI=F", SILVER: "SI=F", XAG: "SI=F", US30: "YM=F", DJI: "^DJI", USOIL: "CL=F", WTI: "CL=F" };
      const raw0 = sym().split(":").pop().toUpperCase(), yt = Y[raw0] || Y[coin] || raw0;
      const YI = [["1m", "m", 1], ["5m", "m", 5], ["15m", "m", 15], ["30m", "m", 30], ["60m", "h", 1], ["1d", "d", 1], ["1wk", "w", 1], ["1mo", "M", 1]].map(([iv, unit, n]) => ({ iv, unit, n }));
      const ys = TF.sourceFor(tf, YI); if (!ys) throw new Error(`no public candles for ${res()}`);
      const y = await (await fetch(`https://daytrader.gardenbuddystore.workers.dev/x/candles?y=${encodeURIComponent(yt)}&i=${ys.iv}`)).json();
      if (!Array.isArray(y) || y.length < 30) throw new Error(`no public candles for ${raw0}`);
      st.src = `yahoo ${yt} ${ys.iv}${ys.agg ? " -> " + res() : ""}`; return ys.agg ? TF.aggregate(y, tf) : y;
    }
    const raw = j.map((b) => ({ t: b.t, o: +b.o, h: +b.h, l: +b.l, c: +b.c, v: +b.v }));
    st.src = `hyperliquid ${src.iv}${src.agg ? " -> " + res() : ""}`; return src.agg ? TF.aggregate(raw, tf) : raw;
  }
  const keep = async (p) => { try { const id = await p; if (id != null) st.ids.push(id); } catch (e) {} };
  function clear() { for (const id of st.ids.splice(0)) { try { st.chart.removeEntity(id); } catch (e) {} } const b = document.getElementById("scx-last"); if (b) b.remove(); }
  const LOCK = { lock: true, disableSelection: true, disableSave: true, disableUndo: true };
  async function draw(force) {
    if (st.stopped || !st.chart) return;
    if (st.busy) { if (force) st.again = true; return; }
    st.busy = true; st.tried = Date.now();
    try { await drawNow(force); } finally { st.busy = false; if (st.again && !st.stopped) { st.again = false; draw(true); } }
  }
  async function drawNow(force) {
    let bars; try { bars = await candles(); } catch (e) { st.err = String(e && e.message || e); return; }
    if (!bars || bars.length < 30) { st.err = "not enough candles"; return; }
    const key = `${sym()}|${res()}|${bars.length}|${bars[bars.length - 1].t}|${bars[bars.length - 1].c}`;
    if (!force && key === st.key) return;
    st.key = key; st.err = null;
    const r = xscalper(bars), n = bars.length, from = Math.max(0, n - 300), sec = (t) => Math.floor(t / 1000), barMs = bars[n - 1].t - bars[n - 2].t;
    clear();
    const line = (k, color, width) => { const pts = []; for (let i = from; i < n; i++) { const v = r.rows[i][k]; if (v != null) pts.push({ time: sec(bars[i].t), price: v }); }
      if (pts.length > 1) return keep(st.chart.createMultipointShape(pts, { shape: "polyline", ...LOCK, overrides: { linecolor: color, linewidth: width, fillBackground: false, backgroundColor: "rgba(0,0,0,0)", transparency: 100, linestyle: 0 } })); };
    // Alex 24 Nov: the indicator in purples (light lavender = up, deep violet = down); BUY/SELL and their boxes stay green/red
    const PU = "#c9a7ff", PD = "#7b2cff";
    // ONE smooth band like the reel (Alex 24 Nov: "too much going on, I want that exactly, smooth and perfect"): the space between
    // the fast and slow lines of the smoothed price, filled soft, one piece per trend run (lavender up, violet down).
    const runs = []; let k0 = from;
    for (let i = from + 1; i <= n; i++) if (i === n || r.rows[i].dir !== r.rows[k0].dir) { runs.push([k0, Math.min(i, n - 1)]); k0 = i; }
    for (const [a, b] of runs.slice(-14)) {
      const up = r.rows[a].dir === 1, col = up ? PU : PD, pts = [];
      for (let i = a; i <= b; i++) if (r.rows[i].fast != null) pts.push({ time: sec(bars[i].t), price: r.rows[i].fast });
      for (let i = b; i >= a; i--) if (r.rows[i].slow != null) pts.push({ time: sec(bars[i].t), price: r.rows[i].slow });
      if (pts.length > 3) await keep(st.chart.createMultipointShape(pts, { shape: "polyline", ...LOCK, overrides: { linecolor: col, linewidth: 1, fillBackground: true, backgroundColor: col, transparency: 72 } }));
    }
    const box = (t1, t2, hi, lo, color) => keep(st.chart.createMultipointShape([{ time: sec(t1), price: hi }, { time: sec(t2), price: lo }], { shape: "rectangle", ...LOCK, overrides: { color, backgroundColor: color, fillBackground: true, transparency: 86, linewidth: 0 } }));
    for (const s of r.signals.filter((x) => x.i >= from).slice(-4)) {
      const buy = s.side === "BUY", t2 = s.t + 30 * barMs;
      await keep(st.chart.createShape({ time: sec(s.t), price: buy ? bars[s.i].l : bars[s.i].h }, { shape: buy ? "arrow_up" : "arrow_down", text: s.side, ...LOCK, overrides: { color: buy ? G : R, fontsize: 13, bold: true } }));
      await box(s.t, t2, Math.max(s.tp, s.entry), Math.min(s.tp, s.entry), G);
      await box(s.t, t2, Math.max(s.sl, s.entry), Math.min(s.sl, s.entry), R);
    }
    for (const m of r.marks.filter((x) => x.i >= from && x.kind === "TP").slice(-4))
      await keep(st.chart.createShape({ time: sec(m.t), price: m.price }, { shape: "text", text: "✕ TP", ...LOCK, overrides: { color: m.side === "up" ? G : R, fontsize: 12, bold: true } }));
    st.drawn = st.ids.length; st.at = Date.now(); st.signals = r.signals.length; st.last = r.last;
    return;
    // the last signal and its entry, top right of the chart
    if (r.last) {
      const frame = [...document.querySelectorAll('iframe[id^="tradingview_"], .chart-container, .chart-gui-wrapper, canvas')].map((e) => [e, e.getBoundingClientRect()]).filter(([, b]) => b.width > 300 && b.height > 200).sort((a, b) => b[1].width * b[1].height - a[1].width * a[1].height)[0];
      const b = frame ? frame[1] : { top: 60, right: innerWidth - 10 };
      const el = document.createElement("div"); el.id = "scx-last";
      // below the GTA timer when the timer sits in the same corner
      const tm = document.getElementById("sc-time"), tr = tm && tm.getBoundingClientRect();
      const top = tr && tr.height && tr.left < b.right && tr.bottom > b.top ? tr.bottom + 8 : b.top + 8;
      el.style.cssText = `position:fixed;top:${Math.round(top)}px;left:${Math.round(b.right - 190)}px;width:120px;z-index:2147483000;pointer-events:none;font:700 13px -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,sans-serif;background:rgba(7,8,13,.88);border-radius:10px;padding:7px 10px;color:#eef0ff;display:flex;gap:8px;justify-content:space-between`;
      el.innerHTML = `<span style="color:${r.last.side === "BUY" ? G : R}">${r.last.side}</span><span>${(+r.last.entry).toPrecision(6).replace(/\.?0+$/, "")}</span>`;
      document.body.appendChild(el);
    }
    st.drawn = st.ids.length; st.at = Date.now(); st.signals = r.signals.length; st.last = r.last;
  }
  const redraw = () => { st.key = ""; draw(true); };
  function attach(c) {
    st.chart = c; try { st.look = look(c); } catch (e) {}
    for (const ev of ["onSymbolChanged", "onIntervalChanged"]) { try { const s = c[ev](); s.subscribe(null, redraw); st.subs.push(() => s.unsubscribe(null, redraw)); } catch (e) {} }
    draw(true);
  }
  st.timer = setInterval(() => { if (st.stopped) return; const c = findChart(); if (!c) return; if (c !== st.chart) { for (const u of st.subs.splice(0)) { try { u(); } catch (e) {} } if (st.chart) clear(); attach(c); } else if (Date.now() - st.tried > 15000) draw(false); }, 2000);
  window.__scxChartStop = () => { st.stopped = true; clearInterval(st.timer); for (const u of st.subs.splice(0)) { try { u(); } catch (e) {} } if (st.chart) clear(); };
  return "chart on";
}
export function agentCode(v, timerHosts = MATCHES) {
  const banner = String(BANNER).replace("__MK__", JSON.stringify(SCHED.MARKETS)).replace("__NQ__", JSON.stringify(SCHED.NQ));
  // wrangler bundles with keepNames, which puts __name(fn, "x") calls inside these functions; the page has no __name, so
  // give it a no-op first (24 Nov: the chart part died with "__name is not defined" on the real pages).
  return `var __name = globalThis.__name || ((f) => f);\n(${agentMain.toString()})(${JSON.stringify({ v })});\n` +
    `if (${JSON.stringify(timerHosts)}.includes(location.hostname)) {\n(function(){ if (window.__scPD) return; try { const b = Uint8Array.from(atob("${PRICEDOWN}"), (c) => c.charCodeAt(0)); const f = new FontFace("Pricedown", b.buffer); f.load().then((x) => { document.fonts.add(x); window.__scPD = 1; }); } catch (e) {} })();\n${banner};\n}\n` +
    `(${chartMain.toString()})(${JSON.stringify({ v })}, ${xscalper.toString()}, { tfOf: ${tfOf.toString()}, sourceFor: ${sourceFor.toString()}, aggregate: ${aggregate.toString()} });\nwindow.__scxV`;
}
const J = (o) => new Response(JSON.stringify(o), { headers: { "content-type": "application/json", "access-control-allow-origin": "*", "cache-control": "no-store" } });

async function yahooCandles(u) {
  const y = u.searchParams.get("y") || "", i = u.searchParams.get("i") || "15m";
  const range = { "1m": "7d", "5m": "60d", "15m": "60d", "30m": "60d", "60m": "730d", "1d": "10y", "1wk": "10y", "1mo": "max" }[i];
  if (!range || !/^[\^A-Z0-9=.\-]{1,15}$/.test(y)) return J({ error: "bad symbol or interval" });
  try {
    const r = await fetch(`https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(y)}?interval=${i}&range=${range}`, { headers: { "user-agent": "Mozilla/5.0" }, cf: { cacheTtl: 30 } });
    const d = (await r.json()).chart.result[0], q = d.indicators.quote[0], out = [];
    for (let k = 0; k < d.timestamp.length; k++) if (q.close[k] != null && q.open[k] != null) out.push({ t: d.timestamp[k] * 1000, o: q.open[k], h: q.high[k], l: q.low[k], c: q.close[k], v: q.volume[k] || 0 });
    return J(out);
  } catch (e) { return J({ error: String(e && e.message || e) }); }
}
export function xRoute(u, env = {}) {
  const v = Number(env.X_AGENT_V || AGENT_V); // X_AGENT_V: set only by the local simulation (test/sim-x.mjs) to publish v2, v3
  const matches = [...MATCHES, ...String(env.X_MATCHES || "").split(",").filter(Boolean)];
  if (u.pathname === "/x/candles") return yahooCandles(u); // Nasdaq, S&P, gold for the chart overlay (pages cannot read Yahoo: no CORS)
  if (u.pathname === "/x/version.json") return J({ v, matches, js: `agent.js?v=${v}` });
  if (u.pathname === "/x/agent.js") return new Response(agentCode(v, matches), { headers: { "content-type": "text/javascript; charset=utf-8", "access-control-allow-origin": "*", "cache-control": "no-store" } });
  if (u.pathname === "/x/ext/version.json") return J(EXT);
  if (u.pathname === `/x/ext/${EXT.zip}`) return new Response(ZIP, { headers: { "content-type": "application/zip", "cache-control": "no-store" } });
  return null;
}
