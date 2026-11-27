// Full simulation: the unpacked extension in Chromium on real chart pages. Captures, detects, reads live candles,
// checks the panel and the numbers, and saves screenshots.   node test/e2e.mjs EXT_DIR SHOTS_DIR [only]
// The test copy of the extension gets "<all_urls>" because Playwright cannot press the toolbar button (that press is what
// grants activeTab to the real one); everything else is the release code.
import { chromium } from "playwright"; import fs from "node:fs"; import path from "node:path"; import os from "node:os"; import { createRequire } from "node:module";
const CR = createRequire(import.meta.url)("../ext/engine.js");
const [, , EXT0, SHOTS = "/tmp/cr-shots", ONLY] = process.argv;
fs.mkdirSync(SHOTS, { recursive: true });
const EXT = fs.mkdtempSync(path.join(os.tmpdir(), "cr ext ")); fs.cpSync(EXT0, EXT, { recursive: true });
const man = JSON.parse(fs.readFileSync(path.join(EXT, "manifest.json"))); man.host_permissions.push("<all_urls>"); fs.writeFileSync(path.join(EXT, "manifest.json"), JSON.stringify(man));
const prof = fs.mkdtempSync(path.join(os.tmpdir(), "cr-prof-"));
const ctx = await chromium.launchPersistentContext(prof, { channel: "chromium", headless: true, viewport: { width: 1440, height: 900 },
  args: [`--disable-extensions-except=${EXT}`, `--load-extension=${EXT}`] });
let [sw] = ctx.serviceWorkers(); if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 });
const results = []; let fails = 0;
const ok = (c, m) => { if (!c) fails++; console.log((c ? "  ok  " : "  FAIL ") + m); return c; };

async function readOnAgain(fr) { return snap(fr); }
async function readOn(page, drag, shotName) {
  await page.bringToFront();
  await sw.evaluate(async u => { const tabs = await chrome.tabs.query({}); const t = tabs.find(x => x.url === u) || tabs.find(x => x.active); await self.chartread.read(t); }, page.url());
  // the screenshot tool: a real mouse drag (down, move, up) over the frozen frame, or Enter for the whole screen
  await page.waitForSelector("#chartread-select", { state: "attached", timeout: 15000 });
  await page.waitForTimeout(700);
  if (drag) {
    const [x0, y0, x1, y1] = drag; await page.mouse.move(x0, y0); await page.mouse.down();
    for (let k = 1; k <= 12; k++) await page.mouse.move(x0 + (x1 - x0) * k / 12, y0 + (y1 - y0) * k / 12);
    if (shotName) await page.screenshot({ path: path.join(SHOTS, shotName) });
    await page.mouse.up();
  } else await page.keyboard.press("Enter");
  let fr = null; for (let i = 0; i < 40 && !fr; i++) { fr = page.frames().find(f => f.url().includes("panel.html")); if (!fr) await page.waitForTimeout(250); }
  if (!fr) return { error: "panel did not open" };
  await fr.waitForFunction(() => window.__chartread && (window.__chartread.last || document.querySelector(".err")), null, { timeout: 90000 }).catch(() => {});
  await page.waitForTimeout(1600);
  return snap(fr);
}
async function snap(fr) {
  return { fr, last: await fr.evaluate(() => { const l = window.__chartread.last; if (!l) return null;
      const { analysis, label, tf, N, votes, found, memErr, ctx, selection, levels, crt, trends, group, stale, lastT, clock, acct, sel } = l;
      return JSON.parse(JSON.stringify({ analysis, label, tf, N, votes, memErr, ctx, selection, levels, crt, trends, group, stale, lastT, clock, acct, sel, asked: l.asked, error: l.error, matches: found ? found.matches.map(m => ({ corr: m.corr, label: m.series.label, tf: m.series.tf, tEnd: m.tEnd })) : [], scanned: found && found.scanned })); }),
    state: await fr.evaluate(() => ({ text: window.__chartread.state.text, tf: window.__chartread.state.tf, venue: window.__chartread.state.venue, how: window.__chartread.state.tfHow, sm: window.__chartread.state.sm && JSON.parse(JSON.stringify({ ...window.__chartread.state.sm, plot: undefined, times: undefined })) })),
    top: await fr.evaluate(() => { const e = document.querySelector(".read"); if (!e) return null; const r = e.getBoundingClientRect();
      return { bottom: r.bottom, vh: innerHeight, px: e.querySelector(".px")?.textContent, chips: e.querySelectorAll(".tr .chip").length, sw: e.querySelector(".sw")?.textContent, n3: [...e.querySelectorAll(".n3 > div")].map(d => d.textContent), fee: e.querySelector(".fee")?.textContent,
        first: document.querySelector("#out").firstElementChild === e || [...document.querySelectorAll("#out > *")].findIndex(x => x === e) <= 2 }; }),
    ui: await fr.evaluate(() => ({ big: document.querySelector(".big")?.textContent, lbl: document.querySelector(".lbl")?.textContent, side: document.querySelector(".call .side")?.textContent,
      factors: document.querySelectorAll(".f").length, foot: document.querySelector(".foot")?.textContent, brand: document.querySelector(".brand small")?.textContent, rec: document.querySelector(".rec")?.textContent,
      mem: [...document.querySelectorAll(".card h3")].find(h => h.textContent === "Pattern memory")?.parentElement.textContent,
      matches: [...document.querySelectorAll(".m .l")].map(e => e.textContent), overlays: document.querySelectorAll(".m svg path[stroke='#0a84ff']").length, proj: !!document.querySelector("svg.proj, .proj .draw, .band"),
      cards: [...document.querySelectorAll(".card h3")].map(h => h.textContent), levels: document.querySelectorAll(".lv2").length, trendChips: document.querySelectorAll(".read .tr .chip").length,
      why: document.querySelector(".call .why")?.textContent, meta: document.querySelector(".meta")?.textContent, crt: document.querySelector(".crt")?.textContent, facts: document.querySelector(".facts")?.textContent,
      sel: [...document.querySelectorAll(".card h3")].some(h => /Your selection/.test(h.textContent)),
      cropImg: (() => { const i = document.querySelector(".shot img"); return i ? [i.naturalWidth, i.naturalHeight] : null; })(), stateSm: window.__chartread.state.sm, img: !!document.querySelector(".shot img[src^='data:image']"), err: document.querySelector(".err")?.textContent })) };
}
// the memory the extension ships, for the independent match count
let IX = null;
function brute(sel, H = 50, minCorr = 0.9, K = 40) {
  if (!IX) { const b = fs.readFileSync(path.join(EXT0, "memory", "mem.bin")); IX = CR.memIndex({ bin: b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), meta: JSON.parse(fs.readFileSync(path.join(EXT0, "memory", "mem.json"))) }); }
  const ix = IX, N = sel.length, q = sel.map(x => Math.log(x.c)), mu = q.reduce((s, x) => s + x, 0) / N, sd = Math.sqrt(q.reduce((s, x) => s + (x - mu) ** 2, 0) / N), qz = q.map(x => (x - mu) / sd), tq = sel[N - 1].t / 1000;
  const hits = []; let best = -1;
  ix.meta.blocks.forEach(([si, st, len], bi) => { const bar = CR.TF_MS[ix.meta.series[si].tf] / 1000;
    for (let s = st; s <= st + len - N - H; s++) { if (ix.t[s + N - 1 + H] + bar > tq) break;
      let m = 0; for (let j = 0; j < N; j++) m += ix.c[s + j]; m /= N; let v = 0, d = 0; for (let j = 0; j < N; j++) { const x = ix.c[s + j] - m; v += x * x; d += x * qz[j]; }
      if (!(v > 0)) continue; const corr = d / Math.sqrt(v / N) / N; if (corr > best) best = corr; if (corr >= minCorr) hits.push({ s, block: bi, corr, tf: ix.meta.series[si].tf, tEnd: ix.t[s + N - 1] * 1000 }); } });
  hits.sort((a, b) => b.corr - a.corr); const out = [];
  for (const x of hits) { const span = N / 2 * CR.TF_MS[x.tf]; if (out.some(y => (y.block === x.block && Math.abs(y.s - x.s) < N / 2) || (y.tf === x.tf && Math.abs(y.tEnd - x.tEnd) < span))) continue; out.push(x); if (out.length >= K) break; }
  out.raw = hits.length; out.best = best; return out;
}
// the chart's own time under two screen x's, asked of the chart object by the test itself (pane from the shell's probe)
async function chartTimes(page, pane, xs) {
  for (const f of page.frames()) {
    const t = await f.evaluate(([xs]) => { const api = [window.TradingViewApi, window.tradingViewApi].find(a => a && typeof a.activeChart === "function"); if (!api) return null;
      const ts = api.activeChart().getTimeScale(); return xs.map(x => { const v = ts.coordinateToTime(x); return v == null ? null : v * 1000; }); }, [xs.map(x => x - pane.left)]).catch(() => null);
    if (t) return t;
  }
  return null;
}
const hl4h = async (coin, t0) => { const r = await fetch("https://api.hyperliquid.xyz/info", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ type: "candleSnapshot", req: { coin, interval: "4h", startTime: t0 - 1 } }) }); const j = await r.json(); const c = j.find(x => x.t === t0); return c ? { h: +c.h, l: +c.l } : null; };
function check(name, r, want) {
  console.log(`\n${name}`);
  if (!ok(!r.error, "panel opened " + (r.error || ""))) return;
  ok(r.ui.img, "screenshot of the chart is in the panel");
  if (want.symbol) ok(want.symbol.test(r.state.text), `symbol detected: "${r.state.text}" (venue ${r.state.venue})`);
  if (want.tf) ok(r.state.tf === want.tf, `timeframe detected: ${r.state.tf} (${r.state.how})`);
  if (want.ask) { ok(r.last && r.last.asked && /Which timeframe/.test(r.ui.cards.join()), `no timeframe on the page: the panel ASKS (${r.last && r.last.asked})`); results.push({ name, asked: true }); return; }
  if (!ok(r.last && r.last.analysis, "read computed from live candles " + (r.ui.err || ""))) return;
  const a = r.last.analysis;
  ok(Number.isInteger(a.score) && a.score >= 0 && a.score <= 100 && r.ui.big === String(a.score), `score ${a.score} "${r.ui.lbl}" shown`);
  ok(a.factors.length === 8 && r.ui.factors >= 8, "8 score factors shown");
  ok(!r.ui.proj, "no projected path drawn (Alex: do not draw the chart movement)");
  ok(Math.abs(50 + a.factors.reduce((s, f) => s + f.pts, 0) - a.score) <= 0.51 || a.score === 0 || a.score === 100, "points add up to the score");
  ok(a.price > 0 && a.atr > 0 && a.rsi > 0, `price ${a.price} ATR ${a.atr.toFixed(3)} RSI ${a.rsi.toFixed(1)} from ${r.last.label}`);
  ok(["LONG", "SHORT", "NO TRADE"].includes(r.ui.side) && r.ui.why && r.ui.why.length < 260, `call: ${r.ui.side} — ${r.ui.why}`);
  ok(r.ui.side !== "NO TRADE" || /^No call/.test(r.ui.why), "NO TRADE says why in one line");
  ok(/build \d+ · engine \d+/.test(r.ui.brand) && /read, not advice/.test(r.ui.foot), `version on screen: ${r.ui.brand}`);
  ok(/Your calls/.test(r.ui.rec), "call record line: " + r.ui.rec);
  // usefulness: levels with distances, CRT state, trend across timeframes, what the matches did
  const lv = r.last.levels || [];
  ok(r.ui.levels >= 4 && lv.every(l => isFinite(l.dist) && isFinite(l.pct)), `levels to watch: ${lv.map(l => `${l.name} ${l.price.toFixed(2)} (${l.dist >= 0 ? "+" : ""}${l.dist.toFixed(2)})`).slice(0, 6).join(", ")}`);
  if (["5m", "15m", "1h"].includes(r.state.tf)) ok(lv.some(l => /Prior day high/.test(l.name)) && lv.some(l => /VWAP/.test(l.name)), "prior day high/low and VWAP among the levels");
  if (["5m", "15m", "30m", "1h"].includes(r.state.tf)) ok(r.last.crt && r.ui.crt, "CRT: " + (r.ui.crt || "missing"));
  ok(r.ui.trendChips >= 4, `trend across ${r.ui.trendChips} timeframes: ${(r.last.trends || []).map(t => t.tf + " " + t.text).join(", ")}`);
  if (want.mem !== false) {
    ok(!r.last.memErr && r.last.scanned > 100000, `memory searched: ${r.last.scanned} positions for his ${r.last.N} candles ${r.last.memErr || ""}`);
    const ms = r.last.matches;
    ok(ms.every(m => m.corr >= 0.9), `every aligned match correlates >= 0.9 (${ms.length} found, ${ms.slice(0, 6).map(m => m.corr.toFixed(3)).join(" ")})`);
    ok(ms.length ? r.ui.overlays === Math.min(6, ms.length) && r.ui.matches.every(t => /aligned/.test(t)) : r.ui.matches.every(t => /closest, under 90%/.test(t)), `matches drawn over his candles: ${r.ui.overlays} · ${r.ui.matches.slice(0, 2).join(" | ")}`);
    if (ms.length) ok(r.ui.facts && /of \d+ up/.test(r.ui.facts), "what the matches did next: " + r.ui.facts);
  }
  // v4: what he uses is at the top, on one screen (no scroll): price, trend 5m-1D, the CRT sweep state, the 3 nearest levels with points and $
  const tp = r.top;
  ok(tp && tp.first && tp.bottom <= tp.vh && tp.chips >= 5 && /\d/.test(tp.px) && tp.n3.length === 3 && tp.n3.every(t => /pts/.test(t)),
    `the read on top, no scroll (bottom ${tp && Math.round(tp.bottom)} of ${tp && tp.vh} px): ${tp && tp.px} · ${tp && tp.chips} trend chips · ${tp && tp.n3.join(" | ")}`);
  if (["5m", "15m", "30m", "1h"].includes(r.state.tf)) ok(tp && /Swept|No sweep/.test(tp.sw) && /Athens (4h|day)/.test(tp.sw) && /(back inside: (yes|no)|price inside the range)/.test(tp.sw), "CRT state on top: " + (tp && tp.sw));
  if (want.dollar) ok(tp && tp.n3.every(t => want.dollar.test(t)), `$ per contract on the 3 nearest levels (${want.dollar})`);
  ok(tp && /FundedNext MNQ|Bulenox MNQ|Hyperliquid|Kraken Prop/.test(tp.fee), "his account and its round trip: " + (tp && tp.fee));
  // v4: fresh data, or FAIL. Against the chart's own last candle when the page has a chart object, else against the clock (24/7 markets)
  const TFm = CR.TF_MS[r.state.tf];
  ok(!r.last.stale, "data is not stale" + (r.last.stale ? `: stops ${new Date(r.last.stale.since).toISOString()}` : ""));
  // not older than the chart's own last candle (stale = FAIL); at most one candle newer (a delayed TradingView feed, e.g. CME_MINI_DL)
  if (r.state.sm && r.state.sm.lastBar) ok(r.last.lastT >= r.state.sm.lastBar && r.last.lastT - r.state.sm.lastBar <= TFm, `last candle ${new Date(r.last.lastT).toISOString()} vs the chart's own last candle ${new Date(r.state.sm.lastBar).toISOString()}`);
  else if (want.fresh247) ok(Date.now() - r.last.lastT <= 2 * TFm, `last candle ${new Date(r.last.lastT).toISOString()} within 2 candles of now`);
  // v4: the rectangle against the chart's OWN time under the drag edges (read here, by the test, from the chart object)
  if (want.drag && r.state.sm && r.state.sm.mode === "mapped" && r.chartT) {
    const [e0, e1] = r.chartT, s0 = r.last.selection.t0, s1 = r.last.selection.t1;
    ok(e0 != null && Math.abs(s0 - e0) < TFm && (e1 == null || e1 > r.last.lastT ? Math.abs(s1 - r.last.lastT) <= TFm : Math.abs(s1 - e1) < TFm),
      `selection ${new Date(s0).toISOString()} -> ${new Date(s1).toISOString()} = the chart's time under the drag ${e0 && new Date(e0).toISOString()} -> ${e1 == null || e1 > r.last.lastT ? "right of the last candle (live edge)" : new Date(e1).toISOString()}`);
  }
  // v4: the CRT range is the venue's own 4h candle
  if (want.clock && r.last.crt) {
    const c = r.last.crt, nyH = new Intl.DateTimeFormat("en-GB", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(c.t0);
    if (want.clock === "cme") ok(c.clock === "cme" && ["18:00", "22:00", "02:00", "06:00", "10:00", "14:00"].includes(nyH), `CRT range on CME session 4h: starts ${nyH} New York (${c.rng})`);
    else ok(c.clock === "utc" && c.t0 % (4 * 36e5) === 0 && r.own4h && Math.abs(r.own4h.h - c.hi) < 1e-9 && Math.abs(r.own4h.l - c.lo) < 1e-9,
      `CRT range = ${want.venue4h}'s own 4h candle ${new Date(c.t0).toISOString()}: ${c.lo}-${c.hi} vs its candle ${r.own4h && r.own4h.l}-${r.own4h && r.own4h.h} (${c.rng})`);
  }
  // v4: the match count, checked against an independent brute force over the same memory (every position, exact Pearson)
  if (want.brute && r.last.sel && r.last.sel.length) {
    const b = brute(r.last.sel), E = r.last.matches.length, B = Math.min(40, b.length), tol = Math.max(1, Math.round(0.1 * B));
    ok((B === 0) === (E === 0) && Math.abs(E - B) <= tol && r.last.votes.n === E, `his market: ${E} aligned matches at 90%+, independent brute force finds ${b.length} (${b.raw} raw positions, best ${b.best.toFixed(3)})${E < 8 ? " — under 8 here; how often 8+ happens is coverage.mjs's claim" : ""}`);
  }
  if (want.group) ok(r.last.group === want.group && r.ui.cards.some(h => h.startsWith(`Tested on unseen ${want.group} charts · `) && /fees$/.test(h)), `tested numbers for ${want.group} shown`);
  if (want.label) ok(want.label.test(r.last.label), "data source: " + r.last.label);
  ok(r.ui.sel, `selection read (${r.state.sm && r.state.sm.mode}): ${r.last.selection && r.last.selection.n} candles, crop ${r.ui.cropImg}`);
  if (want.mode) ok(r.state.sm.mode === want.mode, `rectangle mapped by: ${r.state.sm.mode}${r.state.sm.fit ? ` (fit ${(-r.state.sm.fit.r * 100).toFixed(2)}%, ${r.state.sm.fit.n} candles read off the screen)` : ""}`);
  console.log("  ..  selection " + (r.last.selection ? `${new Date(r.last.selection.t0).toISOString()} -> ${new Date(r.last.selection.t1).toISOString()} (${r.last.selection.n})` : "-"));
  results.push({ name, score: a.score, call: a.call.side, reason: a.call.reason, sym: r.state.text, tf: r.state.tf, how: r.state.how, mode: r.state.sm && r.state.sm.mode, fit: r.state.sm && r.state.sm.fit, src: r.last.label, matches: r.last.matches.length,
    corr: r.last.matches.slice(0, 6).map(m => +m.corr.toFixed(3)), sel: r.last.selection && [r.last.selection.t0, r.last.selection.t1, r.last.selection.n], crt: r.ui.crt });
  return r;
}
// the charting library (Hyperliquid, Kraken) lives in an iframe: set its timeframe the way his click does
const setRes = res => async page => { for (const f of page.frames()) { const okk = await f.evaluate(r => { const a = window.tradingViewApi; if (!a) return false; a.activeChart().setResolution(r); return true; }, res).catch(() => false); if (okk) { await page.waitForTimeout(5000); return; } } console.log("  ..  no chart object to set " + res); };
const binanceTf = id => async page => { await page.click(`[id='${id}']`).catch(e => console.log("  ..  " + e.message.split("\n")[0])); await page.waitForTimeout(5000); };
// Kraken Prop needs his login (signed out, its app leaves for id.kraken.com). Stand-in: Kraken's real trade app with its real chart
// library, at his Prop address and with his tab title, the chart set to 15m the way he would.
const propStandIn = (path, title) => async page => {
  // his real Prop tab keeps its own title ("26,018 | XYZ100 Kraken Prop"); Kraken Pro's app would retitle the tab on every tick, so hold it
  await page.evaluate(([p, t]) => { history.replaceState(null, "", p); document.title = t;
    new MutationObserver(() => { if (document.title !== t) document.title = t; }).observe(document.querySelector("title") || document.head, { childList: true, subtree: true, characterData: true }); }, [path, title]);
  await setRes("15")(page);
};
const hlMid = async coin => { const r = await fetch("https://api.hyperliquid.xyz/info", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ type: "allMids", dex: "xyz" }) }); const j = await r.json(); return +j[coin]; };
const n0 = x => x.toLocaleString("en-US", { maximumFractionDigits: 1 });
const cases = [
  ["tradingview-btc-1h", "https://www.tradingview.com/chart/?symbol=BINANCE%3ABTCUSDT&interval=60", { symbol: /BTCUSDT/, tf: "1h", drag: [560, 180, 1000, 700], mode: "mapped", group: "BTC" }],
  ["tradingview-nq", "https://www.tradingview.com/chart/?symbol=CME_MINI%3ANQ1!&interval=15", { symbol: /NQ1!/, tf: "15m", drag: [300, 160, 640, 720], mode: "mapped", group: "NQ", clock: "cme", dollar: /per 1 MNQ/ }],
  ["tradingview-gold", "https://www.tradingview.com/chart/?symbol=COMEX%3AGC1!&interval=15", { symbol: /GC1!/, tf: "15m", drag: [420, 160, 900, 720], mode: "mapped", group: "GOLD", clock: "cme", dollar: /per 1 MGC/ }],
  ["binance-btc-1d", "https://www.binance.com/en/trade/BTC_USDT?type=spot", { symbol: /BTC_USDT/, tf: "1d", drag: [560, 260, 1010, 620], mode: "pixels", group: "BTC", prep: binanceTf("1d") }],
  ["binance-btc-15m", "https://www.binance.com/en/trade/BTC_USDT?type=spot", { symbol: /BTC_USDT/, tf: "15m", drag: [700, 240, 1010, 620], mode: "pixels", group: "BTC", prep: binanceTf("15m") }],
  ["hyperliquid-xyz100-15m", "https://app.hyperliquid.xyz/trade/xyz:XYZ100", { symbol: /XYZ100/, tf: "15m", drag: [300, 300, 800, 700], mode: "mapped", group: "NQ", brute: true, label: /xyz:XYZ100/, prep: setRes("15"), clock: "utc", venue4h: "Hyperliquid", coin: "xyz:XYZ100", fresh247: true, dollar: /per 1 MNQ/ }],
  ["hyperliquid-btc", "https://app.hyperliquid.xyz/trade/BTC", { symbol: /^BTC$/, mode: "mapped", fresh247: true }],
  ["kraken-btc", "https://pro.kraken.com/app/trade/btc-usd", { symbol: /btc-usd/i, drag: [150, 250, 700, 600], mode: "mapped" }],
  ["kraken-prop-xyz100", "https://pro.kraken.com/app/trade/btc-usd", { symbol: /xyz100/i, tf: "15m", label: /Hyperliquid xyz:XYZ100/, drag: [150, 250, 700, 600], mode: "mapped", group: "NQ", brute: true, clock: "utc", venue4h: "Kraken Prop (Hyperliquid xyz)", coin: "xyz:XYZ100", fresh247: true, account: "krakenprop", dollar: /per 1 XYZ100/,
    prep: async page => propStandIn("/prop/account/TEST/trade/xyz100-usd", `${n0(await hlMid("xyz:XYZ100"))} | XYZ100 Kraken Prop`)(page) }],
  ["kraken-prop-gold", "https://pro.kraken.com/app/trade/btc-usd", { symbol: /gold/i, tf: "15m", label: /Hyperliquid xyz:GOLD/, mode: "mapped", group: "GOLD", clock: "utc", venue4h: "Kraken Prop (Hyperliquid xyz)", coin: "xyz:GOLD", fresh247: true,
    prep: async page => propStandIn("/prop/account/TEST/trade/gold-usd", `${n0(await hlMid("xyz:GOLD"))} | GOLD Kraken Prop`)(page) }],
  ["gmgn-token", "https://gmgn.ai/sol/token/JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN", { symbol: /^JUP/, either: true }],
];
for (const [name, url, want] of cases) {
  if (ONLY && !name.includes(ONLY)) continue;
  const page = await ctx.newPage();
  try { await page.goto(url, { waitUntil: "domcontentloaded", timeout: 45000 }); } catch (e) { console.log(`\n${name}\n  ..  page did not load (${e.message.split("\n")[0]}), reading anyway`); }
  await page.waitForTimeout(9000);
  if (/tradingview\.com/.test(url)) await page.keyboard.press("Escape").catch(() => {});   // TradingView's sale pop-up, so the screenshots show the chart
  if (want.prep) await want.prep(page);
  if (want.title) await page.evaluate(t => { document.title = t; }, want.title);
  await page.waitForTimeout(600);
  let r = await readOn(page, want.drag, want.drag ? `select-${name}.png` : null);
  if (r.fr && want.account) {   // he picks his account in the panel: the read re-costs on it, and the choice is kept
    await r.fr.selectOption(".acct select", want.account); await r.fr.waitForFunction(a => window.__chartread.last && window.__chartread.last.acct && window.__chartread.last.acct.id === a, want.account, { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(1500); r = { ...r, ...(await (async () => { const x = await readOnAgain(r.fr); return x; })()) };
    ok(r.last && r.last.acct && r.last.acct.id === want.account && /Kraken Prop fees/.test(r.ui.cards.join()), `account switched to ${want.account}: fee line "${r.top && r.top.fee}", table "${r.ui.cards.find(c => /Tested/.test(c))}"`);
  }
  if (r.state && r.state.sm && r.state.sm.pane && want.drag) r.chartT = await chartTimes(page, r.state.sm.pane, [want.drag[0], want.drag[2]]);
  if (want.coin && r.last && r.last.crt) r.own4h = await hl4h(want.coin, r.last.crt.t0);
  if (want.either && r.state && !r.state.tf) want.ask = true; else if (want.either) delete want.tf;
  check(name, r, want);
  if (/prop/.test(name)) ok(/\/prop\/account\/TEST\/trade\//.test(page.url()) && /Kraken Prop/.test(await page.title()), "Kraken Prop address and title on the tab: " + page.url());
  await page.screenshot({ path: path.join(SHOTS, name + ".png") });
  if (r.fr && /^(tradingview-nq|binance-btc-1d|hyperliquid-xyz100-15m|kraken-prop-xyz100)$/.test(name)) {   // the whole panel, unscrolled: a tall window
    await page.setViewportSize({ width: 1440, height: 3600 }); await page.waitForTimeout(3000);
    await page.locator("#chartread-panel").screenshot({ path: path.join(SHOTS, `panel-full-${name}.png`) }).catch(e => console.log("  ..  " + e.message));
  }
  await page.close();
}
if (!ONLY || ONLY === "typed") {
  // no symbol on the page: the box. Type GOLD, switch to 4h.
  console.log("\ntyped symbol on a page with no chart");
  const page = await ctx.newPage(); await page.goto("https://example.com/"); const r = await readOn(page);
  ok(r.fr && /Type a symbol/.test(await r.fr.textContent("#out")), "asks for a symbol when the page has none");
  await r.fr.fill(".search input", "GOLD"); await r.fr.press(".search input", "Enter");
  await r.fr.waitForFunction(() => window.__chartread.last && window.__chartread.state.text === "GOLD", null, { timeout: 60000 });
  ok(await r.fr.evaluate(() => !!(window.__chartread.last.asked && document.querySelector(".ask") && !window.__chartread.state.tf)), "no timeframe anywhere: it ASKS (chips) instead of assuming one");
  await page.screenshot({ path: path.join(SHOTS, "typed-ask.png") });
  await r.fr.click(".seg button[data-tf='4h']"); await r.fr.waitForFunction(() => window.__chartread.last && window.__chartread.last.tf === "4h", null, { timeout: 60000 }).catch(() => {});
  const l = await r.fr.evaluate(() => JSON.parse(JSON.stringify({ tf: window.__chartread.last.tf, label: window.__chartread.last.label, call: window.__chartread.last.analysis && window.__chartread.last.analysis.call, score: window.__chartread.last.analysis && window.__chartread.last.analysis.score })));
  ok(l.tf === "4h" && /GC=F/.test(l.label), `GOLD 4h read from ${l.label}, score ${l.score}, call ${l.call && l.call.side}`);
  if (l.call && l.call.dollar) ok(/MGC/.test(l.call.dollar.per), `risk shown per 1 MGC: $${l.call.dollar.usd.toFixed(0)}`);
  await page.screenshot({ path: path.join(SHOTS, "typed-gold.png") }); await page.close();
}
if (!ONLY || ONLY === "update") {
  // a newer engine published on the worker replaces the bundled one at the next read, no re-install
  console.log("\nengine update without re-install");
  const code = fs.readFileSync(path.join(EXT, "engine.js"), "utf8").replace(/const ENGINE_BUILD = \d+;/, "const ENGINE_BUILD = 99;");
  await sw.evaluate(async c => { await chrome.storage.local.set({ "upd.checked": Date.now(), engine: { build: 99, code: c } }); }, code);
  const page = await ctx.newPage(); await page.goto("https://www.tradingview.com/chart/?symbol=BINANCE%3AETHUSDT&interval=240", { waitUntil: "domcontentloaded" }); await page.waitForTimeout(6000);
  const r = await readOn(page); ok(r.ui && /engine 99/.test(r.ui.brand) && r.last && r.last.analysis, "panel runs the published engine: " + (r.ui && r.ui.brand));
  const calls = await sw.evaluate(async () => (await chrome.storage.local.get("data.calls"))["data.calls"] || []);
  ok(Array.isArray(calls), `call record kept in local storage: ${calls.length} call(s): ${calls.map(c => `${c.name} ${c.tf} ${c.side} ${c.result}`).join(", ")}`);
  await sw.evaluate(async () => chrome.storage.local.remove(["engine", "upd.checked"])); await page.close();
}
fs.writeFileSync(path.join(SHOTS, "results.json"), JSON.stringify(results, null, 1));
await ctx.close(); fs.rmSync(prof, { recursive: true, force: true }); fs.rmSync(EXT, { recursive: true, force: true });
console.log(`\n${fails ? "FAILED " + fails : "ALL OK"}`); process.exit(fails ? 1 : 0);
