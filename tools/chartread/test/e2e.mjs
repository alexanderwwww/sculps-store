// Full simulation: the unpacked extension in Chromium on real chart pages. Captures, detects, reads live candles,
// checks the panel and the numbers, and saves screenshots.   node test/e2e.mjs EXT_DIR SHOTS_DIR [only]
// Default: the test copy of the extension gets "<all_urls>" so a read can be started from the service worker.
// CR_PERMS=real: the extension keeps the manifest's real permissions (activeTab, no page hosts) and every read starts the way his does:
// the toolbar button is pressed (Chrome DevTools Protocol Extensions.triggerAction on the tab), which is what grants activeTab. Before
// each press the test proves the page is NOT reachable without it.
import { chromium } from "playwright"; import fs from "node:fs"; import path from "node:path"; import os from "node:os"; import { createRequire } from "node:module";
const CR = createRequire(import.meta.url)("../ext/engine.js");
const [, , EXT0, SHOTS = "/tmp/cr-shots", ONLY] = process.argv;
fs.mkdirSync(SHOTS, { recursive: true });
const EXT = fs.mkdtempSync(path.join(os.tmpdir(), "cr ext ")); fs.cpSync(EXT0, EXT, { recursive: true });
const REAL = process.env.CR_PERMS === "real";
const man = JSON.parse(fs.readFileSync(path.join(EXT, "manifest.json")));
if (!REAL) { man.host_permissions.push("<all_urls>"); fs.writeFileSync(path.join(EXT, "manifest.json"), JSON.stringify(man)); }
else if (man.host_permissions.some(h => /all_urls|^\*:|tradingview|kraken|hyperliquid\.xyz\/\*$/.test(h) && !/api\./.test(h)) || !man.permissions.includes("activeTab")) { console.log("FAIL the release manifest asks for page hosts"); process.exit(1); }
const prof = fs.mkdtempSync(path.join(os.tmpdir(), "cr-prof-"));
const ctx = await chromium.launchPersistentContext(prof, { channel: "chromium", headless: true, viewport: { width: 1440, height: 900 },
  args: [`--disable-extensions-except=${EXT}`, `--load-extension=${EXT}`, ...(REAL ? ["--enable-unsafe-extension-debugging", "--remote-debugging-port=0"] : [])] });
let [sw] = ctx.serviceWorkers(); if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 });
// the browser's DevTools endpoint (real-permission mode): the toolbar press is Extensions.triggerAction on the tab
let cdp = null;
if (REAL) {
  const [port, wsPath] = fs.readFileSync(path.join(prof, "DevToolsActivePort"), "utf8").split("\n");
  const ws = new WebSocket(`ws://127.0.0.1:${port}${wsPath}`); await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let n = 0; const waits = new Map(); ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && waits.has(m.id)) { waits.get(m.id)(m); waits.delete(m.id); } };
  cdp = (method, params = {}) => new Promise(r => { const id = ++n; waits.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
  console.log(`real permissions: ${JSON.stringify(man.permissions)}, page hosts none (host_permissions are the data APIs only)`);
}
const EXT_ID = new URL(sw.url()).host;
async function press(page) {   // his click on the chartread button, on this tab
  const t = await cdp("Target.getTargets", { filter: [{ type: "tab" }] });
  const tab = t.result.targetInfos.filter(x => x.type === "tab" && x.url === page.url()).pop();
  if (!tab) throw new Error("no tab target for " + page.url());
  const r = await cdp("Extensions.triggerAction", { id: EXT_ID, targetId: tab.targetId }); if (r.error) throw new Error("triggerAction: " + r.error.message);
}
// without the press the page must be out of reach (otherwise this run would not prove the activeTab path)
const reachable = page => sw.evaluate(async () => { const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true }); try { await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: () => 1 }); return true; } catch (e) { return false; } });
const results = []; let fails = 0;
const ok = (c, m) => { if (!c) fails++; console.log((c ? "  ok  " : "  FAIL ") + m); return c; };

async function readOnAgain(fr) { return snap(fr); }
async function readOn(page, drag, shotName) {
  await page.bringToFront();
  if (REAL) {
    if (!page.__pressed) ok(!(await reachable(page)), "before the press the extension cannot reach this page (real permissions: activeTab only)");
    page.__pressed = true; await press(page);
  } else await sw.evaluate(async u => { const tabs = await chrome.tabs.query({}); const t = tabs.find(x => x.url === u) || tabs.find(x => x.active); await self.chartread.read(t); }, page.url());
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
      return JSON.parse(JSON.stringify({ analysis, label, tf, N, votes, memErr, ctx, selection, levels, crt, trends, group, stale, lastT, clock, acct, sel, asked: l.asked, live: l.live, own: l.own, fallback: l.fallback, htfErr: l.htfErr, srcId: l.spec && l.spec.id,
        usedTail: (l.used || []).slice(-400).map(b => [b.t, b.o, b.h, b.l, b.c]), after: (l.after || []).map(b => [b.t, b.o, b.h, b.l, b.c]), how: document.querySelector(".read .how")?.textContent, error: l.error, matches: found ? found.matches.map(m => ({ corr: m.corr, label: m.series.label, tf: m.series.tf, tEnd: m.tEnd })) : [], scanned: found && found.scanned })); }),
    state: await fr.evaluate(() => ({ text: window.__chartread.state.text, tf: window.__chartread.state.tf, venue: window.__chartread.state.venue, how: window.__chartread.state.tfHow, sm: window.__chartread.state.sm && JSON.parse(JSON.stringify({ ...window.__chartread.state.sm, plot: undefined, times: undefined })) })),
    top: await fr.evaluate(() => { const e = document.querySelector(".read"); if (!e) return null; const r = e.getBoundingClientRect();
      const hw = e.querySelector(".how");
      // v7: the source line is a short summary of at most 2 lines (not clipped), the full wording one tap away in .full
      const hs = hw && hw.querySelector("summary"), lh = hs && parseFloat(getComputedStyle(hs).lineHeight);
      return { howLines: hs ? Math.round(hs.getBoundingClientRect().height / lh) : null, howClip: hs ? hs.scrollHeight > hs.clientHeight + 1 || getComputedStyle(hs).textOverflow === "ellipsis" : null,
        howShort: hs && hs.textContent, howFullText: hw && hw.querySelector(".full")?.textContent, howText: hw && hw.textContent, nm: e.querySelector(".nm")?.textContent,
        bottom: r.bottom, vh: innerHeight, px: e.querySelector(".px")?.textContent, chips: e.querySelectorAll(".tr .chip").length, sw: e.querySelector(".sw")?.textContent, n3: [...e.querySelectorAll(".n3 > div")].map(d => d.textContent), fee: e.querySelector(".fee")?.textContent,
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
// the chart's own candles, read by the test itself from the chart object (any frame): [t ms, o, h, l, c]
async function chartBars(page) {
  for (const f of page.frames()) {
    const b = await f.evaluate(() => { const api = [window.TradingViewApi, window.tradingViewApi].find(a => a && typeof a.activeChart === "function"); if (!api) return null;
      const out = []; api.activeChart().getSeries().data().each((i, v) => { out.push([v[0] * 1000, v[1], v[2], v[3], v[4]]); return false; }); return { res: api.activeChart().resolution(), bars: out }; }).catch(() => null);
    if (b && b.bars.length) return b;
  }
  return null;
}
// TradingView's REAL candles of another resolution (240 = the 4h range candle, 60 = the 1h one on 1m charts, 1D = its daily): the same
// symbol opened at that interval in another tab, the chart's own bars read by the test
async function tvRes(symbolUrl, res = "240") {
  const p = await ctx.newPage(); try { await p.goto(symbolUrl.replace(/interval=\w+/, "interval=" + res), { waitUntil: "domcontentloaded", timeout: 45000 }); } catch (_) {}
  const okRes = b => b && (b.res === res || (res === "1D" && b.res === "D"));
  let b = null; for (let i = 0; i < 20 && !okRes(b); i++) { await p.waitForTimeout(1500); b = await chartBars(p); }
  await p.close(); return okRes(b) ? b.bars : null;
}
const tv4h = (u, ref) => tvRes(u, ref === "1h" ? "60" : "240");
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
  // VWAP within 0.05 ATR of another line is merged into it and named on it ("Day open / VWAP"): both count
  if (["5m", "15m", "1h"].includes(r.state.tf)) ok(lv.some(l => /Prior day high/.test(l.name)) && lv.some(l => /VWAP/.test(l.name) || (l.also || []).includes("VWAP")), "prior day high/low and VWAP among the levels: " + lv.filter(l => /VWAP/.test(l.name) || (l.also || []).length).map(l => l.name + (l.also ? " / " + l.also.join(" / ") : "")).join(", "));
  if (["5m", "15m", "30m", "1h"].includes(r.state.tf)) ok(r.last.crt && r.ui.crt, "CRT: " + (r.ui.crt || "missing"));
  ok(r.ui.trendChips >= 4, `trend across ${r.ui.trendChips} timeframes: ${(r.last.trends || []).map(t => t.tf + " " + t.text).join(", ")}${Object.keys(r.last.htfErr || {}).length ? " · fetch errors " + JSON.stringify(r.last.htfErr) : ""}`);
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
    if (want.clock === "cme" && c.ref === "1h") ok(c.clock === "cme" && /:00$/.test(nyH), `CRT range on the CME 1h (1m chart): starts ${nyH} New York (${c.rng})`);
    else if (want.clock === "cme") ok(c.clock === "cme" && ["18:00", "22:00", "02:00", "06:00", "10:00", "14:00"].includes(nyH), `CRT range on CME session 4h: starts ${nyH} New York (${c.rng})`);
    else ok(c.clock === "utc" && c.t0 % (4 * 36e5) === 0 && r.own4h && Math.abs(r.own4h.h - c.hi) < 1e-9 && Math.abs(r.own4h.l - c.lo) < 1e-9,
      `CRT range = ${want.venue4h}'s own 4h candle ${new Date(c.t0).toISOString()}: ${c.lo}-${c.hi} vs its candle ${r.own4h && r.own4h.l}-${r.own4h && r.own4h.h} (${c.rng})`);
  }
  // v4: the match count, checked against an independent brute force over the same memory (every position, exact Pearson)
  if (want.brute && r.last.sel && r.last.sel.length) {
    const b = brute(r.last.sel), E = r.last.matches.length, B = Math.min(40, b.length), tol = Math.max(1, Math.round(0.1 * B));
    ok((B === 0) === (E === 0) && Math.abs(E - B) <= tol && r.last.votes.n === E, `his market: ${E} aligned matches at 90%+, independent brute force finds ${b.length} (${b.raw} raw positions, best ${b.best.toFixed(3)})${E < 8 ? " — under 8 here; how often 8+ happens is coverage.mjs's claim" : ""}`);
  }
  // v5: TradingView's own candles. Every candle the read used inside the chart's range = the chart's own bar (read here by the test);
  // the forming candle moves after the press, so the closed ones are compared, the forming one only for time
  if (want.own && r.chart) {
    const cb = new Map(r.chart.bars.map(v => [v[0], v])), lastChart = r.chart.bars[r.chart.bars.length - 1][0], first = r.chart.bars[0][0];
    let n = 0, miss = 0, worst = 0, sum = 0;
    for (const b of [...r.last.usedTail, ...r.last.after]) { if (b[0] < first) continue; const v = cb.get(b[0]); if (!v) { miss++; continue; } if (b[0] >= Math.min(lastChart, r.last.lastT)) continue;
      n++; const e = Math.max(...[1, 2, 3, 4].map(k => Math.abs(b[k] - v[k]))); worst = Math.max(worst, e); sum += e; }
    r.ownErr = { n, worst, mean: n ? sum / n : NaN };
    ok(r.last.own && /^TradingView's own/.test(r.last.label) && n >= 100 && miss === 0 && worst === 0,
      `every read candle = TradingView's own bar: ${n} closed candles compared, max point error ${worst}, mean ${(sum / (n || 1)).toFixed(3)}, ${miss} not on the chart (label: ${r.last.label.slice(0, 90)})`);
    ok(r.last.analysis.price === r.last.usedTail[r.last.usedTail.length - 1][4], `price ${r.last.analysis.price} = the chart's candle close at the press`);
  }
  // v6: prior day high/low and day open = TradingView's OWN daily candle (the same symbol opened at 1D in another tab, read by the test)
  if (want.own && r.real1d && /m$/.test(r.state.tf)) {
    const lv = n => (r.last.levels || []).find(l => l.name === n), D = r.real1d; let k = -1; for (let i = 0; i < D.length; i++) if (D[i][0] <= r.last.lastT) k = i;
    const P = D[k - 1], T = D[k], ph = lv("Prior day high"), pl = lv("Prior day low"), po = lv("Day open");
    r.dayErr = P && T && ph && pl && po ? { h: Math.abs(ph.price - P[2]), l: Math.abs(pl.price - P[3]), o: Math.abs(po.price - T[1]) } : null;
    ok(r.dayErr && r.dayErr.h === 0 && r.dayErr.l === 0 && r.dayErr.o === 0, `prior day ${pl && pl.price}-${ph && ph.price}, day open ${po && po.price} = TradingView's own daily candles ${P && P[3]}-${P && P[2]}, open ${T && T[1]} (${ph && ph.note})`);
  } else if (want.own && /m$/.test(r.state.tf)) ok(false, "TradingView's 1D chart did not load for the day-level check");
  if (want.nm) ok(r.top && r.top.nm === want.nm, `card name ${r.top && r.top.nm} (want ${want.nm})`);
  if (want.own && r.state.sm && r.state.sm.delay) ok(/min delayed/.test(r.last.label) && r.top && r.top.howShort.includes("min delayed"), `delayed feed said on the short line: ${r.top && r.top.howShort}`);
  if (r.top && r.top.howText) ok(r.top.howLines >= 1 && r.top.howLines <= 2 && !r.top.howClip && r.top.howFullText.includes(r.last.label), `source line ${r.top.howLines} line(s), not clipped, full wording one tap away: "${r.top.howShort}"`);
  if (want.own && r.real4h && r.last.crt) {
    const c = r.last.crt, b = r.real4h.find(v => v[0] === c.t0);
    r.crtErr = b ? Math.max(Math.abs(b[2] - c.hi), Math.abs(b[3] - c.lo)) : null;
    ok(b && r.crtErr === 0, `CRT range = TradingView's real 4h candle ${new Date(c.t0).toISOString()}: ${c.lo}-${c.hi} vs its own ${b && b[3]}-${b && b[2]} (${c.rng})`);
  } else if (want.own && r.last.crt) ok(false, "TradingView's 4h chart did not load for the CRT check");
  // the range's real span: it ends at its last candle's close (a halt day ends it early), never past it
  if (r.last.crt && r.last.usedTail.length) {
    const c = r.last.crt, grid = CR.bucketEnd(c.t0, CR.TF_MS[c.ref], c.clock), inR = r.last.usedTail.filter(b => b[0] >= c.t0 && b[0] < grid);
    if (inR.length && inR[0][0] === c.t0) ok(c.t1 === inR[inR.length - 1][0] + TFm && c.t1 <= grid, `range ${c.rng}: ends at its last candle's close ${new Date(inR[inR.length - 1][0] + TFm).toISOString()} (grid end ${new Date(grid).toISOString()})`);
  }
  // a past selection says its date in the card itself
  if (r.last && r.last.live === false) ok(tp && /last candle \d{1,2} [A-Z][a-z]{2} \d\d:\d\d Athens/.test(tp.px), "past selection, date in the card: " + (tp && tp.px));
  if (want.notOwn) ok(!new RegExp(want.notOwn).test((tp && tp.sw || "") + r.ui.crt + (r.ui.cards || []).join()) && want.label.test(r.last.label), `source named truly: "${tp && tp.sw && tp.sw.slice(-60)}" (${r.last.label})`);
  // the source shown on screen is the source the candles came from
  ok(!r.last.how || (r.last.how.includes(r.last.label.slice(0, 40))), "source shown = source used: " + (r.last.how || "").slice(0, 120));
  if (want.group) ok(r.last.group === want.group && r.ui.cards.some(h => h.startsWith(`Tested on unseen ${want.group} charts · `) && /fees$/.test(h)), `tested numbers for ${want.group} shown`);
  if (want.label) ok(want.label.test(r.last.label), "data source: " + r.last.label);
  ok(r.ui.sel, `selection read (${r.state.sm && r.state.sm.mode}): ${r.last.selection && r.last.selection.n} candles, crop ${r.ui.cropImg}`);
  if (want.mode) ok(r.state.sm.mode === want.mode, `rectangle mapped by: ${r.state.sm.mode}${r.state.sm.fit ? ` (fit ${(-r.state.sm.fit.r * 100).toFixed(2)}%, ${r.state.sm.fit.n} candles read off the screen)` : ""}`);
  console.log("  ..  selection " + (r.last.selection ? `${new Date(r.last.selection.t0).toISOString()} -> ${new Date(r.last.selection.t1).toISOString()} (${r.last.selection.n})` : "-"));
  results.push({ name, score: a.score, call: a.call.side, reason: a.call.reason, sym: r.state.text, tf: r.state.tf, how: r.state.how, mode: r.state.sm && r.state.sm.mode, fit: r.state.sm && r.state.sm.fit, src: r.last.label, matches: r.last.matches.length,
    corr: r.last.matches.slice(0, 6).map(m => +m.corr.toFixed(3)), sel: r.last.selection && [r.last.selection.t0, r.last.selection.t1, r.last.selection.n], crt: r.ui.crt, ownErr: r.ownErr, crtErr: r.crtErr, dayErr: r.dayErr, crtRange: r.last.crt && [r.last.crt.t0, r.last.crt.lo, r.last.crt.hi] });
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
  ["tradingview-btc-1h", "https://www.tradingview.com/chart/?symbol=BINANCE%3ABTCUSDT&interval=60", { symbol: /BTCUSDT/, tf: "1h", drag: [560, 180, 1000, 700], mode: "mapped", group: "BTC", own: true }],
  ["tradingview-nq", "https://www.tradingview.com/chart/?symbol=CME_MINI%3ANQ1!&interval=15", { symbol: /NQ1!/, tf: "15m", drag: [300, 160, 640, 720], mode: "mapped", group: "NQ", clock: "cme", dollar: /per 1 MNQ/, own: true }],
  ["tradingview-gold", "https://www.tradingview.com/chart/?symbol=COMEX%3AGC1!&interval=15", { symbol: /GC1!/, tf: "15m", drag: [420, 160, 900, 720], mode: "mapped", group: "GOLD", clock: "cme", dollar: /per 1 MGC/, own: true }],
  ["tradingview-nq-1m", "https://www.tradingview.com/chart/?symbol=CME_MINI%3ANQ1!&interval=1", { symbol: /NQ1!/, tf: "1m", mode: "mapped", group: "NQ", clock: "cme", dollar: /per 1 MNQ/, own: true, nm: "NQ", staleSim: true }],
  ["tradingview-mnq-5m", "https://www.tradingview.com/chart/?symbol=CME_MINI%3AMNQ1!&interval=5", { symbol: /MNQ1!/, tf: "5m", drag: [300, 160, 900, 720], mode: "mapped", group: "NQ", clock: "cme", dollar: /per 1 MNQ/, own: true, nm: "MNQ" }],
  ["tradingview-gold-1m", "https://www.tradingview.com/chart/?symbol=COMEX%3AGC1!&interval=1", { symbol: /GC1!/, tf: "1m", mode: "mapped", group: "GOLD", clock: "cme", dollar: /per 1 MGC/, own: true, nm: "GC" }],
  ["binance-btc-1d", "https://www.binance.com/en/trade/BTC_USDT?type=spot", { symbol: /BTC_USDT/, tf: "1d", drag: [560, 260, 1010, 620], mode: "pixels", group: "BTC", prep: binanceTf("1d") }],
  ["binance-btc-15m", "https://www.binance.com/en/trade/BTC_USDT?type=spot", { symbol: /BTC_USDT/, tf: "15m", drag: [700, 240, 1010, 620], mode: "pixels", group: "BTC", prep: binanceTf("15m") }],
  ["hyperliquid-xyz100-15m", "https://app.hyperliquid.xyz/trade/xyz:XYZ100", { symbol: /XYZ100/, tf: "15m", drag: [300, 300, 800, 700], mode: "mapped", group: "NQ", brute: true, label: /xyz:XYZ100/, prep: setRes("15"), clock: "utc", venue4h: "Hyperliquid", coin: "xyz:XYZ100", fresh247: true, dollar: /per 1 MNQ/, storm: true }],
  ["hyperliquid-btc", "https://app.hyperliquid.xyz/trade/BTC", { symbol: /^BTC$/, mode: "mapped", fresh247: true }],
  ["kraken-btc", "https://pro.kraken.com/app/trade/btc-usd", { symbol: /btc-usd/i, drag: [150, 250, 700, 600], mode: "mapped", label: /^Binance/, notOwn: "Kraken's own" }],
  ["kraken-prop-xyz100", "https://pro.kraken.com/app/trade/btc-usd", { symbol: /xyz100/i, tf: "15m", label: /Hyperliquid xyz:XYZ100/, drag: [150, 250, 700, 600], mode: "mapped", group: "NQ", brute: true, clock: "utc", venue4h: "Kraken Prop (Hyperliquid xyz)", coin: "xyz:XYZ100", fresh247: true, account: "krakenprop", dollar: /per 1 XYZ100/,
    prep: async page => propStandIn("/prop/account/TEST/trade/xyz100-usd", `${n0(await hlMid("xyz:XYZ100"))} | XYZ100 Kraken Prop`)(page) }],
  ["kraken-prop-gold", "https://pro.kraken.com/app/trade/btc-usd", { symbol: /gold/i, tf: "15m", label: /Hyperliquid xyz:GOLD/, mode: "mapped", group: "GOLD", clock: "utc", venue4h: "Kraken Prop (Hyperliquid xyz)", coin: "xyz:GOLD", fresh247: true,
    prep: async page => propStandIn("/prop/account/TEST/trade/gold-usd", `${n0(await hlMid("xyz:GOLD"))} | GOLD Kraken Prop`)(page) }],
  ["gmgn-token", "https://gmgn.ai/sol/token/JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN", { symbol: /^JUP/, either: true }],
];
const REAL_CASES = /^(tradingview-nq|tradingview-nq-1m|tradingview-gold|hyperliquid-xyz100-15m|kraken-prop-xyz100|kraken-btc)$/;
// CR_DAY=1: the day-level proof matrix only, NQ1! / MNQ1! / GC1! on 1m, 5m and 15m (each against TradingView's own 1D)
if (process.env.CR_DAY) { cases.length = 0;
  for (const [sym, ex, nm, g, usd] of [["NQ1!", "CME_MINI", "NQ", "NQ", /per 1 MNQ/], ["MNQ1!", "CME_MINI", "MNQ", "NQ", /per 1 MNQ/], ["GC1!", "COMEX", "GC", "GOLD", /per 1 MGC/]])
    for (const iv of ["1", "5", "15"]) cases.push([`day-${nm}-${iv}m`, `https://www.tradingview.com/chart/?symbol=${ex}%3A${encodeURIComponent(sym)}&interval=${iv}`, { symbol: new RegExp(sym.replace("!", "!")), tf: iv + "m", mode: "mapped", group: g, clock: "cme", dollar: usd, own: true, nm }]); }
let ran = 0;
for (const [name, url, want] of cases) {
  if (ONLY && !name.includes(ONLY)) continue;
  if (REAL && !ONLY && !process.env.CR_DAY && !REAL_CASES.test(name)) continue;
  ran++;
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
  // the chart can be mid-reload for a moment (Hyperliquid refreshes its bars): ask again before calling the edge unknown
  if (r.state && r.state.sm && r.state.sm.pane && want.drag) for (let k = 0; k < 4 && !(r.chartT && r.chartT[0] != null); k++) { if (k) await page.waitForTimeout(1500); r.chartT = await chartTimes(page, r.state.sm.pane, [want.drag[0], want.drag[2]]); }
  if (want.coin && r.last && r.last.crt) r.own4h = await hl4h(want.coin, r.last.crt.t0);
  if (want.own && r.last) { r.chart = await chartBars(page); if (r.last.crt) r.real4h = await tv4h(url, r.last.crt.ref); if (/m$/.test(r.last.tf)) r.real1d = await tvRes(url, "1D"); }
  if (want.either && r.state && !r.state.tf) want.ask = true; else if (want.either) delete want.tf;
  check(name, r, want);
  if (want.staleSim && r.fr && r.last) {
    // the chart stops updating (simulated: its own candles and last candle cut 2 h back, the market open): stale + NO TRADE, as on Hyperliquid
    await r.fr.evaluate(() => { const st = window.__chartread.state, sm = st.sm, cut = sm.own.bars[sm.own.bars.length - 1].t - 2 * 36e5;
      sm.own.bars = sm.own.bars.filter(b => b.t <= cut); sm.lastBar = sm.own.bars[sm.own.bars.length - 1].t; sm.lastClose = sm.own.bars[sm.own.bars.length - 1].c; sm.market = "market"; st.sm = { ...sm }; window.__chartread.run(); });
    await r.fr.waitForFunction(() => window.__chartread.last && (window.__chartread.last.analysis || window.__chartread.last.error), null, { timeout: 90000 }).catch(() => {});
    const s2 = await r.fr.evaluate(() => { const l = window.__chartread.last; return { stale: l.stale, side: l.analysis && l.analysis.call.side, why: l.analysis && l.analysis.call.reason, warn: [...document.querySelectorAll(".warn")].map(e => e.textContent).join(" | "), err: l.error }; });
    ok(s2.stale && s2.stale.own && s2.side === "NO TRADE" && /stopped/.test(s2.why) && /stopped updating/.test(s2.warn), `stopped chart: ${s2.warn || s2.err} · ${s2.side}: ${s2.why}`);
    await page.screenshot({ path: path.join(SHOTS, name + "-stale.png") });
  }
  if (want.storm && r.fr && r.last && r.last.analysis) {
    // v7: Hyperliquid answers 429 to everything (the panel's own requests, at the relay). ~3.5 s (the v6 inspector's storm): the backoff
    // outlasts it and the read is fresh. For good: the read goes on from the candles saved by the read above, stale, NO TRADE, said.
    const storm = async ms => { await r.fr.evaluate(ms => { const c = window.__chartread.ctx, orig = c.__orig || (c.__orig = c.rpc), until = Date.now() + ms; window.__cr429 = 0;
        c.rpc = (m, a) => m === "fetch" && /hyperliquid/.test(a.url) && Date.now() < until ? (window.__cr429++, Promise.reject(new Error("api.hyperliquid.xyz answered 429"))) : orig(m, a); window.__chartread.run(); }, ms);
      const t0 = Date.now(); await r.fr.waitForFunction(() => window.__chartread.last && (window.__chartread.last.analysis || window.__chartread.last.error), null, { timeout: 90000 }).catch(() => {});
      return { secs: (Date.now() - t0) / 1000, ...(await r.fr.evaluate(() => { const l = window.__chartread.last; return { n429: window.__cr429, cached: l.cached, stale: !!l.stale, lastT: l.lastT, side: l.analysis && l.analysis.call.side, why: l.analysis && l.analysis.call.reason, err: l.error,
        warn: [...document.querySelectorAll(".warn")].map(e => e.textContent).join(" | "), short: document.querySelector(".read .how summary")?.textContent, levels: (l.levels || []).length }; })) }; };
    const s1 = await storm(3500);
    ok(s1.n429 >= 3 && !s1.err && !s1.cached && !s1.stale && s1.levels >= 4, `429 for 3.5 s (${s1.n429} refused): the backoff outlasts it, fresh read in ${s1.secs.toFixed(1)} s ${s1.err || ""}`);
    const s2 = await storm(1e9);
    ok(!s2.err && s2.cached && s2.stale && s2.side === "NO TRADE" && /^No call on saved candles/.test(s2.why) && /did not answer just now/.test(s2.warn) && /saved copy/.test(s2.short) && s2.levels >= 4 && s2.lastT >= r.last.lastT,
      `429 on every try (${s2.n429} refused, ${s2.secs.toFixed(1)} s): read from the saved candles, stale, ${s2.side}: ${s2.why || s2.err} · "${s2.short}"`);
    await page.waitForTimeout(2000); await page.screenshot({ path: path.join(SHOTS, name + "-429.png") });
    await r.fr.evaluate(() => { const c = window.__chartread.ctx; if (c.__orig) c.rpc = c.__orig; });
  }
  if (/prop/.test(name)) ok(/\/prop\/account\/TEST\/trade\//.test(page.url()) && /Kraken Prop/.test(await page.title()), "Kraken Prop address and title on the tab: " + page.url());
  await page.screenshot({ path: path.join(SHOTS, name + ".png") });
  if (r.fr && /^(tradingview-nq|binance-btc-1d|hyperliquid-xyz100-15m|kraken-prop-xyz100)$/.test(name)) {   // the whole panel, unscrolled: a tall window
    await page.setViewportSize({ width: 1440, height: 3600 }); await page.waitForTimeout(3000);
    await page.locator("#chartread-panel").screenshot({ path: path.join(SHOTS, `panel-full-${name}.png`) }).catch(e => console.log("  ..  " + e.message));
  }
  await page.close();
}
// a run that reads nothing proves nothing (CR_DAY=1 CR_PERMS=real once ran 0 cases and printed ALL OK)
ok(ran > 0 || (!REAL && ["typed", "update"].includes(ONLY)), `${ran} chart case(s) run`);
if (!REAL && (!ONLY || ONLY === "typed")) {
  // no symbol on the page: the box. Type GOLD, switch to 4h.
  console.log("\ntyped symbol on a page with no chart");
  const page = await ctx.newPage(); await page.goto("https://example.com/"); const r = await readOn(page);
  ok(r.fr && /Type a symbol/.test(await r.fr.textContent("#out")), "asks for a symbol when the page has none");
  await r.fr.fill(".search input", "GOLD"); await r.fr.press(".search input", "Enter");
  await r.fr.waitForFunction(() => window.__chartread.last && window.__chartread.state.text === "GOLD", null, { timeout: 60000 });
  ok(await r.fr.evaluate(() => !!(window.__chartread.last.asked && document.querySelector(".ask") && !window.__chartread.state.tf)), "no timeframe anywhere: it ASKS (chips) instead of assuming one");
  await page.screenshot({ path: path.join(SHOTS, "typed-ask.png") });
  await r.fr.click(".seg button[data-tf='4h']"); await r.fr.waitForFunction(() => window.__chartread.last && window.__chartread.last.tf === "4h", null, { timeout: 60000 }).catch(() => {});
  const l = await r.fr.evaluate(() => { const x = window.__chartread.last; return JSON.parse(JSON.stringify({ tf: x.tf, label: x.label, src: x.spec && x.spec.src, id: x.spec && x.spec.id, fallback: x.fallback, shown: document.querySelector(".read .how")?.textContent || "", call: x.analysis && x.analysis.call, score: x.analysis && x.analysis.score })); });
  // GC=F first; Hyperliquid xyz:GOLD is the declared fallback when Yahoo refuses (429). Fails only on another source, an undeclared
  // fallback, or a screen that names a different source from the one used.
  const primary = l.src === "yahoo" && l.id === "GC=F", declared = l.src === "hl" && l.id === "xyz:GOLD" && l.fallback && l.fallback.from === "GC=F" && /GC=F/.test(l.label);
  ok(l.tf === "4h" && (primary || declared) && l.shown.includes(l.label.slice(0, 40)) && l.shown.includes(l.id),
    `GOLD 4h read from ${l.id}${declared ? ` (declared fallback: ${l.fallback.why})` : ""}; on screen: "${l.shown.slice(0, 110)}"; score ${l.score}, call ${l.call && l.call.side}`);
  if (l.call && l.call.dollar) ok(/MGC/.test(l.call.dollar.per), `risk shown per 1 MGC: $${l.call.dollar.usd.toFixed(0)}`);
  await page.screenshot({ path: path.join(SHOTS, "typed-gold.png") }); await page.close();
}
if (!REAL && (!ONLY || ONLY === "update")) {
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
fs.writeFileSync(path.join(SHOTS, REAL ? "results-real.json" : "results.json"), JSON.stringify(results, null, 1));
await ctx.close(); fs.rmSync(prof, { recursive: true, force: true }); fs.rmSync(EXT, { recursive: true, force: true });
console.log(`\n${fails ? "FAILED " + fails : "ALL OK"}`); process.exit(fails ? 1 : 0);
