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
import GTAZIP from "../x/gta-money.zip"; // the small GTA Money extension (tools/moneypop), a download link for Alex
import { xscalper } from "../../supercomputer/pine/xscalper.js";
import { tfOf, sourceFor, aggregate } from "../../supercomputer/pine/tf.js";
import { genericCursor } from "../../supercomputer/cursor/src/page/generic.js";
import { setValue } from "../../supercomputer/cursor/src/page/hands.js";
import { pnlPop } from "../../supercomputer/pnlpop.js";
import CASHSTACK from "./cashstack.mjs";

export const AGENT_V = 27; // v27 (15 Dec): small GTA-style pop (30px, counts up, small stack), register ka-ching with coins; v26 (15 Dec): money pop fires ONCE per close (open profit to 0), the agent copy stands aside for the extension; v25 (15 Dec): money pop reads the balance next to the account id in the collapsed Tradovate bar; v24 (15 Dec): money pop reads table panels + status badge; v23 (15 Dec): GTA money pop + cash stack + sound on TradingView the moment a position closes (pnlpop.js)
export const MATCHES = ["pro.kraken.com", "www.tradingview.com", "app.hyperliquid.xyz", "gmgn.ai"];
// the GTA timer shows on these hosts; the chart signals on every page with a TradingView chart (the core also injects the
// agent into any other page whose content script finds a TradingView charting-library frame)

// runs in the trading page. Self-contained: it is sent as source text.
function agentMain(X) {
  if (typeof window.__scxStop === "function") { try { window.__scxStop(); } catch (e) {} }
  window.__scxV = X.v; document.documentElement.dataset.scx = String(X.v);
  // whale-alert squares: off the sites' top-right buttons, to the bottom left (Alex 24 Nov: "on the left side so it doesn't bother")
  const moveSig = () => { const h = document.getElementById("sc-signals"), w = h && h.shadowRoot && h.shadowRoot.querySelector(".wrap"); if (w && w.dataset.moved !== "1") { const T = { "www.tradingview.com": 200, "pro.kraken.com": 380, "app.hyperliquid.xyz": 380, "gmgn.ai": 540 }; w.style.top = (T[location.hostname] || 300) + "px"; w.style.right = "auto"; w.style.left = "64px"; w.style.bottom = "auto"; w.dataset.moved = "1"; } };
  moveSig(); clearInterval(window.__scxSig); window.__scxSig = setInterval(moveSig, 3000);
  // v21 (Alex 24 Nov: "Kraken must work like every other venue"): the old Kraken-only autopilot bar, its profit card and
  // menu (#sc-autopilot-root, "Supercomputer X ▶ Net profit … esc stops") are hidden on every site, so Kraken looks like the
  // others. Trading goes through the generic cursor below; the extension's own Kraken pilot is no longer on the trading path.
  const noBar = () => { const h = document.getElementById("sc-autopilot-root"), r = h && h.shadowRoot; if (!r) return; for (const q of [".bar", ".card", ".menu"]) { const x = r.querySelector(q); if (x && x.style.display !== "none") x.style.display = "none"; } };
  noBar(); clearInterval(window.__scxBar); window.__scxBar = setInterval(noBar, 1000);
  window.__scxStop = () => {
    try { clearInterval(window.__scTime); window.__scTime = null; const b = document.getElementById("sc-time"); if (b) b.remove(); } catch (e) {}
    try { if (typeof window.__scxChartStop === "function") window.__scxChartStop(); } catch (e) {}
    try { clearInterval(window.__scxBar); } catch (e) {}
  };
}

// X SCALPER ON THE CHART (Alex 24 Nov: "for ALL charts automatically when I open them, even where the site doesn't allow
// it"). Runs in the page's own world (injected past its CSP). Finds the TradingView chart API the page carries
// (tradingview.com: TradingViewApi; sites that embed TradingView's charting library: the widget or the frame's
// tradingViewApi), reads the candles (the chart's own exportData first, else public candles for that symbol: Hyperliquid
// candleSnapshot, GeckoTerminal for a gmgn.ai token), fetches the 5m/15m/1h/4h/1D candles the vote version needs from the
// same public sources, runs the shared port of x-scalper.pine with opt.vote (5/15/60, majority, Daily+4H gate) and
// opt.retest, and draws it with the chart's own drawing tools: BUY/SELL tags with the vote strength, the retest countdown
// and ✓, the trade boxes. Redrawn on a symbol or timeframe change and on each new candle close (agent v20).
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
  const st = { chart: null, ids: [], key: "", timer: null, subs: [], stopped: false, src: null, err: null, drawn: 0, at: 0, tried: 0, busy: false, again: false, cache: {}, pool: {}, yahoo: {}, input: null, sigs: [] };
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
  // where a symbol's public candles come from: GeckoTerminal for a gmgn.ai token, else Hyperliquid by its base coin, else
  // (not a Hyperliquid coin: indexes, gold, stocks) our worker's Yahoo reader
  function symInfo() {
    const g = location.pathname.match(/^\/(sol|eth|base|bsc)\/token\/([A-Za-z0-9]+)/);
    if (location.hostname === "gmgn.ai" && g) return { kind: "gt", key: `gt:${g[1]}:${g[2]}`, net: { sol: "solana", eth: "eth", base: "base", bsc: "bsc" }[g[1]], token: g[2] };
    const raw0 = sym().split(":").pop().toUpperCase();
    const coin = raw0.replace(/[-_/]?(USDT|USDC|USD|PERP)(\.P)?$/, "").replace(/^PF_/, "").replace(/^XBT$/, "BTC");
    if (!coin) throw new Error("no symbol");
    return { kind: "hl", key: `hl:${raw0}`, coin, raw0 };
  }
  // one request at a time per source, spaced (GeckoTerminal's public API allows 30 calls a minute)
  const GAP = { gt: 2100, hl: 150, y: 150 }, lastCall = {};
  async function get(kind, url, init) {
    const wait = (lastCall[kind] || 0) + GAP[kind] - Date.now(); lastCall[kind] = Date.now() + Math.max(0, wait);
    if (wait > 0) await new Promise((z) => setTimeout(z, wait));
    return (await fetch(url, init)).json();
  }
  // candles of timeframe tf for a symbol, built from a finer interval when the source lacks it (45m, 3h, 2D, weekly...);
  // want = how many candles of tf to ask for (the sources cap it: Hyperliquid 5000, GeckoTerminal 1000)
  async function fetchTf(info, tf, label, want) {
    if (info.kind === "gt") { // GeckoTerminal public OHLCV (read 24 Nov: [sec, o, h, l, c, v], newest first, CORS *)
      if (!st.pool[info.key]) { const pools = await get("gt", `https://api.geckoterminal.com/api/v2/networks/${info.net}/tokens/${info.token}/pools?page=1`);
        st.pool[info.key] = pools.data && pools.data[0] && pools.data[0].attributes.address; }
      const pool = st.pool[info.key]; if (!pool) throw new Error("no pool for this token");
      const src = TF.sourceFor(tf, GT); if (!src) throw new Error(`no public candles for ${label}`);
      const [period, agg] = src.iv.split("/");
      const j = await get("gt", `https://api.geckoterminal.com/api/v2/networks/${info.net}/pools/${pool}/ohlcv/${period}?aggregate=${agg}&limit=1000&currency=usd`);
      const raw = j.data.attributes.ohlcv_list.map((r) => ({ t: r[0] * 1000, o: r[1], h: r[2], l: r[3], c: r[4], v: r[5] })).reverse();
      return { bars: src.agg ? TF.aggregate(raw, tf) : raw, src: `geckoterminal ${src.iv}${src.agg ? " -> " + label : ""}` };
    }
    // crypto by its base coin: Hyperliquid candleSnapshot (read 24 Nov: {t ms, o, h, l, c, v} strings, CORS *)
    if (!st.yahoo[info.key]) {
      const src = TF.sourceFor(tf, HL); if (!src) throw new Error(`no public candles for ${label}`);
      const now = Date.now(), base = HL.find((h) => h.iv === src.iv), span = Math.min(5000, want * (src.per || 31)) * base.n * IVMS[base.unit];
      const j = await get("hl", "https://api.hyperliquid.xyz/info", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ type: "candleSnapshot", req: { coin: info.coin, interval: src.iv, startTime: now - span, endTime: now } }) });
      if (Array.isArray(j) && j.length) { const raw = j.map((b) => ({ t: b.t, o: +b.o, h: +b.h, l: +b.l, c: +b.c, v: +b.v }));
        return { bars: src.agg ? TF.aggregate(raw, tf) : raw, src: `hyperliquid ${src.iv}${src.agg ? " -> " + label : ""}` }; }
      if (Array.isArray(j)) st.yahoo[info.key] = true; // an empty answer = not a Hyperliquid coin (an error is retried next time)
    }
    // Nasdaq, S&P, gold, stocks through our line's Yahoo reader
    const Y = { NAS100: "NQ=F", NAS100USD: "NQ=F", US100: "NQ=F", NQ: "NQ=F", NQ1: "NQ=F", MNQ1: "NQ=F", NDX: "^NDX", SPX500: "ES=F", SP500: "ES=F", SP500USD: "ES=F", "XYZ:SP500": "ES=F", SPX500USD: "ES=F", US500: "ES=F", ES1: "ES=F", SPX: "^GSPC", XAUUSD: "GC=F", GOLD: "GC=F", XAU: "GC=F", XAGUSD: "SI=F", SILVER: "SI=F", XAG: "SI=F", US30: "YM=F", DJI: "^DJI", USOIL: "CL=F", WTI: "CL=F" };
    const yt = Y[info.raw0] || Y[info.coin] || info.raw0;
    const YI = [["1m", "m", 1], ["5m", "m", 5], ["15m", "m", 15], ["30m", "m", 30], ["60m", "h", 1], ["1d", "d", 1], ["1wk", "w", 1], ["1mo", "M", 1]].map(([iv, unit, n]) => ({ iv, unit, n }));
    const ys = TF.sourceFor(tf, YI); if (!ys) throw new Error(`no public candles for ${label}`);
    const y = await get("y", `https://daytrader.gardenbuddystore.workers.dev/x/candles?y=${encodeURIComponent(yt)}&i=${ys.iv}`);
    if (!Array.isArray(y) || y.length < 30) throw new Error(`no public candles for ${info.raw0}`);
    return { bars: ys.agg ? TF.aggregate(y, tf) : y, src: `yahoo ${yt} ${ys.iv}${ys.agg ? " -> " + label : ""}` };
  }
  async function candles() {
    // 1. the chart's own candles, at whatever timeframe it shows
    try { if (typeof st.chart.exportData === "function") { const b = parseExport(await st.chart.exportData({ includeTime: true, includeSeries: true, includedStudies: [] })); if (b.length >= 30) { st.src = "chart"; return b; } } } catch (e) {}
    // 2. public candles at that timeframe
    const got = await fetchTf(symInfo(), TF.tfOf(res()), res(), 500); st.src = got.src; return got.bars;
  }
  // THE VOTE VERSION (Alex 24 Nov; +42% after fees over 2 years on BTC/ETH/SOL/gold, both years positive): seven tools vote
  // on the 5m, 15m and 1h closes, a tag prints only when all three agree and the Daily + 4H trend agrees too. Those five
  // timeframes are fetched for the chart's symbol, kept per symbol and timeframe, and fetched again only after a new candle
  // of that timeframe has closed. Only closed candles are kept (the one still forming would make a tag move).
  const VOTE = { tfs: [5, 15, 60], rule: "majority", d4h: "gate" }, VTF = { 5: "5", 15: "15", 60: "60", 240: "240", 1440: "1D" };
  async function voteBars() {
    const info = symInfo(), out = {};
    for (const m in VTF) {
      const tf = TF.tfOf(VTF[m]), k = `${info.key}|${m}`, slot = Math.floor((Date.now() - 2000) / tf.ms), c = st.cache[k];
      if (!c || c.slot !== slot) { const got = await fetchTf(info, tf, VTF[m], 5000), now = Date.now();
        st.cache[k] = { slot, bars: got.bars.filter((b) => +b.t + tf.ms <= now), src: got.src }; }
      out[m] = st.cache[k].bars;
    }
    return out;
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
    let bars, tfb; try { bars = await candles(); tfb = await voteBars(); } catch (e) { st.err = String(e && e.message || e); if (force) clear(); return; }
    // closed candles only: the chart's last one is dropped while it is still forming
    { const ms = TF.tfOf(res()).ms, now = Date.now(); if (bars.length && +bars[bars.length - 1].t + ms > now) bars = bars.slice(0, -1); }
    if (!bars || bars.length < 30) { st.err = "not enough candles"; return; }
    const key = `${sym()}|${res()}|${bars.length}|${bars[bars.length - 1].t}|${bars[bars.length - 1].c}`;
    if (!force && key === st.key) return;
    st.key = key; st.err = null;
    const r = xscalper(bars, { vote: { ...VOTE, bars: tfb }, retest: true }), n = bars.length, sec = (t) => Math.floor(t / 1000);
    st.input = { bars, tf: tfb }; st.sigs = r.signals;
    let first = 0; try { const vr = st.chart.getVisibleRange(); if (vr && vr.from) { const f0 = vr.from * 1000; first = Math.max(0, bars.findIndex((b) => b.t >= f0) - 150); } } catch (e) {}
    const from = Math.max(first, n - 400);
    clear();
    // Alex 24 Nov: only the tags and the boxes. BLUE = buy, PURPLE = sell (vibrant web blue / purple), grey = a tag whose
    // retest failed (no trade).
    const BL = "#1f6bff", PU = "#a020f0", GR = "#8e8f94";
    const back = (id) => { try { const s = st.chart.getShapeById(id); if (s && s.sendToBack) s.sendToBack(); } catch (e) {} };
    // ATR 14 (SMA of the true range): the retest's stop is the signal close -/+ 2 of it
    const tr = bars.map((b, i) => (i ? Math.max(b.h - b.l, Math.abs(b.h - bars[i - 1].c), Math.abs(b.l - bars[i - 1].c)) : b.h - b.l));
    const atr14 = (i) => (i >= 13 ? tr.slice(i - 13, i + 1).reduce((a, b) => a + b, 0) / 14 : null);
    const txt = (t, price, text, o) => keep(st.chart.createShape({ time: t, price }, { shape: "text", text, ...LOCK, overrides: { bold: true, fontsize: 12, ...o } }));
    // A tag = the vote flipped on 5m + 15m + 1h together, with the Daily + 4H trend. "BUY 17/21": tools agreeing / voting.
    // Then the retest (5 candles): "⏳ 3" = candles left; a pullback to the close -/+ 0.3 ATR and a candle closing back in the
    // tag's direction = confirmed: a small ✓ on that candle and the trade (box) starts there, at its close. A close past the
    // stop, the next tag first, or the 5 candles running out = no trade: the tag turns grey, no box.
    // The trade runs to the next opposite vote flip (or the latest candle): the big box = entry to exit, in the trade's colour
    // when it won, the other colour when it lost; the faint box = the stop; the dashed white line joins entry and exit.
    for (const s of r.signals.filter((x) => x.i >= from)) {
      const buy = s.side === "BUY", d = buy ? 1 : -1, R = s.retest, a = atr14(s.i) || r.rows[s.i].atr || 0, t1 = sec(s.t);
      const vs = s.vote.strength.split(" ").map((x) => x.split("/").map(Number)), agree = vs.reduce((z, x) => z + x[0], 0), of = vs.reduce((z, x) => z + x[1], 0);
      const dead = R.state === "failed" || R.state === "none", ty = buy ? bars[s.i].l - 0.6 * a : bars[s.i].h + 0.6 * a;
      await txt(t1, ty, `${s.side} ${agree}/${of}`, { color: dead ? "#e6e6e6" : "#ffffff", fillBackground: true, backgroundColor: dead ? GR : buy ? BL : PU, backgroundTransparency: dead ? 30 : 0, drawBorder: false });
      if (R.state === "pending") await txt(t1, buy ? ty - 0.9 * a : ty + 0.9 * a, `⏳ ${R.deadlineI - (n - 1)}`, { color: "#1d1e22", fontsize: 10 });
      if (R.state !== "confirmed") continue;
      const ci = R.i, e = R.price, ca = atr14(ci) || a, sl = s.entry - d * 2 * a, tc = sec(bars[ci].t);
      await txt(tc, buy ? bars[ci].l - 0.6 * ca : bars[ci].h + 0.6 * ca, "✓", { color: buy ? BL : PU, fontsize: 11 });
      let xi = n - 1; for (let j = ci + 1; j < n; j++) if (r.rows[j].vote === -d) { xi = j; break; }
      const xp = bars[xi].c, won = buy ? xp >= e : xp <= e, t2 = sec(bars[Math.min(n - 1, Math.max(xi, ci + 1))].t);
      const own = buy ? "31,107,255" : "160,32,240", other = buy ? "160,32,240" : "31,107,255";
      const box = async (hi, lo, col) => { if (Math.abs(hi - lo) <= 0) return; const id = await st.chart.createMultipointShape([{ time: tc, price: hi }, { time: t2, price: lo }], { shape: "rectangle", ...LOCK, overrides: { color: col, backgroundColor: col, fillBackground: true, transparency: 80, linewidth: 1 } }); if (id != null) { st.ids.push(id); back(id); } };
      await box(Math.max(xp, e), Math.min(xp, e), `rgba(${won ? own : other},0.55)`); // the move it made
      await box(Math.max(sl, e), Math.min(sl, e), `rgba(${other},0.22)`); // the stop
      await keep(st.chart.createMultipointShape([{ time: tc, price: e }, { time: t2, price: xp }], { shape: "trend_line", ...LOCK, overrides: { linecolor: "#ffffff", linestyle: 2, linewidth: 1 } }));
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
    // the generic cursor, the same on every venue (cursor/src/page/generic.js): x/pagecursor.py calls it through the
    // extension's background (eval on the tab), so it answers in a background tab with no content script involved
    `window.__scxRun = (c) => (${genericCursor.toString()})(c || {}, { v: ${JSON.stringify(v)}, setValue: ${setValue.toString()} }).catch((e) => ({ error: String((e && e.message) || e) }));\n` +
    `if (location.hostname.endsWith("tradingview.com") || window.__scxPnlTest) { try { (${pnlPop.toString()})({ stack: ${JSON.stringify(CASHSTACK)}, agent: true }); } catch (e) {} }\n` +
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
  if (u.pathname === "/x/gta-money.zip") return new Response(GTAZIP, { headers: { "content-type": "application/zip", "content-disposition": "attachment; filename=gta-money-build-5.zip", "cache-control": "no-store" } });
  if (u.pathname === "/x/ext/version.json") return J(EXT);
  if (u.pathname === `/x/ext/${EXT.zip}`) return new Response(ZIP, { headers: { "content-type": "application/zip", "cache-control": "no-store" } });
  return null;
}
