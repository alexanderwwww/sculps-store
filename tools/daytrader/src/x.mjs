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

export const AGENT_V = 18;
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
  const LOOK = { "paneProperties.backgroundType": "solid", "paneProperties.background": "#a7a8ad", "paneProperties.vertGridProperties.color": "#b4b5b9", "paneProperties.horzGridProperties.color": "#b4b5b9", "scalesProperties.textColor": "#1d1e22", "scalesProperties.lineColor": "#8e8f94",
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
      const Y = { NAS100: "NQ=F", NAS100USD: "NQ=F", US100: "NQ=F", NQ: "NQ=F", NQ1: "NQ=F", MNQ1: "NQ=F", NDX: "^NDX", SPX500: "ES=F", SP500: "ES=F", SP500USD: "ES=F", "XYZ:SP500": "ES=F", SPX500USD: "ES=F", US500: "ES=F", ES1: "ES=F", SPX: "^GSPC", XAUUSD: "GC=F", GOLD: "GC=F", XAU: "GC=F", XAGUSD: "SI=F", SILVER: "SI=F", XAG: "SI=F", US30: "YM=F", DJI: "^DJI", USOIL: "CL=F", WTI: "CL=F" };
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
    // X Scalper v2, the Pro Scalper look (research 24 Nov): a fading red cloud above price and a fading green cloud below,
    // small solid BUY/SELL tags, TP crosses, one-bar reversal stripes, and the reel's target/stop boxes ending where the
    // trade closes with a dashed entry-to-exit line. Every signal in view, behind the candles.
    const r = xscalper(bars), n = bars.length, sec = (t) => Math.floor(t / 1000);
    let first = 0; try { const vr = st.chart.getVisibleRange(); if (vr && vr.from) { const f0 = vr.from * 1000; first = Math.max(0, bars.findIndex((b) => b.t >= f0) - 150); } } catch (e) {}
    const from = Math.max(first, n - 400);
    clear();
    // Alex 24 Nov: colours that fit the grey/black/white charts: BLUE = buy side (the cloud under price, BUY tags and boxes),
    // PURPLE = sell side (the cloud over price, SELL tags and boxes).
    const BL = "#1f6bff", PU = "#a020f0"; // vibrant web blue / purple (Alex 24 Nov)
    const CR = ["rgba(162,89,255,0.42)", "rgba(132,64,230,0.30)", "rgba(110,50,200,0.18)"], CG = ["rgba(61,139,255,0.42)", "rgba(45,110,230,0.30)", "rgba(35,90,200,0.18)"];
    const back = (id) => { try { const s = st.chart.getShapeById(id); if (s && s.sendToBack) s.sendToBack(); } catch (e) {} };
    const poly = async (pts, fill, tr) => { if (pts.length < 4) return; pts.push(pts[0]);
      const id = await st.chart.createMultipointShape(pts, { shape: "polyline", filled: true, ...LOCK, overrides: { linecolor: fill, linewidth: 1, linestyle: 0, fillBackground: true, backgroundColor: fill, transparency: tr } });
      if (id != null) { st.ids.push(id); back(id); } };
    // clouds: 3 layers each, edge k to k+1, split where a value is missing (like Pine leaves gaps)
    // clouds off: Alex 24 Nov "I just need the boxes and the buy and sell"
    for (const [key, cols] of []) for (let k = 0; k < 3; k++) {
      let seg = [];
      const flush = async () => { if (seg.length > 2) { const a = seg.map((i) => ({ time: sec(bars[i].t), price: r.rows[i][key][k] })), b2 = seg.slice().reverse().map((i) => ({ time: sec(bars[i].t), price: r.rows[i][key][k + 1] })); await poly(a.concat(b2), cols[k], [60, 70, 80][k]); } seg = []; };
      for (let i = from; i < n; i++) { if (r.rows[i][key]) seg.push(i); else await flush(); }
      await flush();
    }
    // trades: the reel's boxes (target green, stop red) from the signal to the bar the trade closes, and the dashed line
    const sigs = r.signals.filter((x) => x.i >= from);
    // THE REEL'S RECIPE (Alex 24 Nov: "look at his image, his components are at those places"): always in the market, a trade
    // runs from its tag to the next opposite tag. The big box = entry to exit price (what the trade made), in the trade's colour
    // when it won (blue buy / purple sell), the other colour when it lost; the small box on the other side = the stop
    // (1.5 ATR); the dashed line joins entry and exit. The last trade runs to the latest candle.
    for (let q = 0; q < sigs.length; q++) {
      const s = sigs[q], buy = s.side === "BUY", atr = r.rows[s.i].atr || 0, e = s.entry, sl = buy ? e - 1.5 * atr : e + 1.5 * atr;
      const xi = q + 1 < sigs.length ? sigs[q + 1].i : n - 1, xp = q + 1 < sigs.length ? sigs[q + 1].entry : bars[n - 1].c;
      const won = buy ? xp >= e : xp <= e, t1 = sec(s.t), t2 = sec(bars[Math.max(xi, s.i + 1)].t);
      const own = buy ? "31,107,255" : "160,32,240", other = buy ? "160,32,240" : "31,107,255";
      const box = async (hi, lo, col) => { if (Math.abs(hi - lo) <= 0) return; const id = await st.chart.createMultipointShape([{ time: t1, price: hi }, { time: t2, price: lo }], { shape: "rectangle", ...LOCK, overrides: { color: col, backgroundColor: col, fillBackground: true, transparency: 80, linewidth: 1 } }); if (id != null) { st.ids.push(id); back(id); } };
      await box(Math.max(xp, e), Math.min(xp, e), `rgba(${won ? own : other},0.55)`); // the move it made
      await box(Math.max(sl, e), Math.min(sl, e), `rgba(${other},0.22)`); // the stop
      await keep(st.chart.createMultipointShape([{ time: t1, price: e }, { time: t2, price: xp }], { shape: "trend_line", ...LOCK, overrides: { linecolor: "#ffffff", linestyle: 2, linewidth: 1 } }));
      // the tag: small solid rectangle, BUY under the low, SELL over the high
      await keep(st.chart.createShape({ time: t1, price: buy ? bars[s.i].l - 0.6 * atr : bars[s.i].h + 0.6 * atr }, { shape: "text", text: s.side, ...LOCK, overrides: { color: "#ffffff", bold: true, fontsize: 12, fillBackground: true, backgroundColor: buy ? BL : PU, backgroundTransparency: 0, drawBorder: false } }));
    }
    // TP crosses (#4CAF50): a long's above the high, a short's below the low
    // at most 2 TP crosses per trade, only the first bar of each touch (not every bar inside the cloud)
    const tps = []; { let lastI = -9, perTrade = 0, sigI = -1; const sIdx = r.signals.map((x) => x.i);
      for (const m of r.marks.filter((x) => x.i >= from && x.kind === "TP")) { const cur = sIdx.filter((i) => i <= m.i).pop() ?? -1; if (cur !== sigI) { sigI = cur; perTrade = 0; }
        if (m.i - lastI > 2 && perTrade < 2) { tps.push(m); perTrade++; } lastI = m.i; } }
    for (const m of []) { // TP crosses off: only tags, clouds and boxes (Alex 24 Nov)
      const atr = r.rows[m.i].atr || 0;
      await keep(st.chart.createShape({ time: sec(m.t), price: m.side === "up" ? m.price + 0.4 * atr : m.price - 0.4 * atr }, { shape: "text", text: "✕\nTP", ...LOCK, overrides: { color: "#4CAF50", bold: true, fontsize: 10 } }));
    }
    // reversal stripes: one bar, full height, 15%
    // stripes off: the reel shows none and they cluttered the chart (Alex 24 Nov "too much going on")
    for (const m of []) {
      const id = await st.chart.createShape({ time: sec(m.t), price: m.price }, { shape: "vertical_line", ...LOCK, overrides: { linecolor: m.side === "up" ? "rgba(0,255,8,0.15)" : "rgba(255,0,0,0.15)", linewidth: 6, showTime: false } });
      if (id != null) { st.ids.push(id); back(id); }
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
