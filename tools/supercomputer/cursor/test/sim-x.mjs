// FULL SIMULATION of Supercomputer X build 857's served page agent, X Scalper on the chart and the popup. Nothing real is
// touched: the daytrader worker's own code runs in Miniflare on 127.0.0.1, the extension in Chromium on that local line, the
// "trading" pages are stand-in charts on 127.0.0.1 (which the local worker lists as a trading host) and the YouTube
// stand-in is on localhost (not a trading host).   node test/sim-x.mjs
//  1. v1 published: both chart tabs run v1 (GTA timer + X Scalper drawn with the chart's own tools), YouTube untouched
//  2. v2 published on the worker, no extension reload: the background chart tabs reload by themselves and run v2;
//     YouTube stays in front the whole time
//  3. v3 with a chart tab in front and quiet on: swapped in place (no reload)
//  4. every timeframe 1m..monthly: redrawn on the chart's own candles, and from public candles (aggregated when the
//     source lacks the interval) on a chart that gives none
//  5. the popup: build, line, quiet, chart switch, pad link, trading windows, P&L; the chart switch removes the drawing
import { chromium } from "playwright";
import { Miniflare, convertV4MiniflareOptions } from "miniflare";
import http from "node:http";
import net from "node:net";
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync, readFileSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { workerBundle, DO } from "./worker-bundle.mjs";
import { xscalper } from "../../pine/xscalper.js";
const HERE = dirname(fileURLToPath(import.meta.url)), SHOTS = process.argv[2] || join(HERE, "../dist/shots"); mkdirSync(SHOTS, { recursive: true });
const BUILD = process.env.CU_BUILD || "857";
const fails = []; const ok = (c, m) => { console.log(`${c ? "  ok " : "FAIL "} ${m}`); if (!c) fails.push(m); };
const sleep = (ms) => new Promise((z) => setTimeout(z, ms));
const until = async (f, ms = 20000, step = 250) => { const t = Date.now(); for (;;) { try { const v = await f(); if (v) return v; } catch {} if (Date.now() - t > ms) return null; await sleep(step); } };
const tmp = mkdtempSync(join(tmpdir(), "sim-x-"));
const free = () => new Promise((z) => { const s = net.createServer().listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => z(p)); }); });
const PORT = await free(), wb = await workerBundle({ build: BUILD });
const opts = (v) => convertV4MiniflareOptions({ modules: true, script: wb, compatibilityDate: "2026-09-15", durableObjects: DO, kvNamespaces: ["KV"], port: PORT, host: "127.0.0.1", bindings: { X_MATCHES: "127.0.0.1", X_AGENT_V: String(v) } });
const mf = new Miniflare(opts(1)); const BASE = (await mf.ready).href.replace(/\/$/, ""), AG = BASE + "/agent";
const STANDIN = readFileSync(join(HERE, "chart-standin.html"), "utf8");
const srv = http.createServer((q, r) => { r.setHeader("content-type", "text/html");
  if (q.url.startsWith("/chart")) return r.end(STANDIN);
  r.end(`<title>youtube</title><body style="background:#000;color:#fff"><h1>YouTube stand-in (full screen on the TV)</h1></body>`); }).listen(0, "127.0.0.1");
await new Promise((z) => srv.once("listening", z)); const P = srv.address().port;
const ext = join(tmp, "ext");
execFileSync("node", [join(HERE, "../build.mjs"), ext, "--test"], { env: { ...process.env, CU_BUILD: BUILD, CU_LINE_BASE: AG }, stdio: "ignore" });
const ctx = await chromium.launchPersistentContext(join(tmp, "profile"), { channel: "chromium", viewport: { width: 1280, height: 760 }, args: [`--disable-extensions-except=${ext}`, `--load-extension=${ext}`] });
let [sw] = ctx.serviceWorkers(); if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 });
const extId = new URL(sw.url()).host;
const cmd = async (c, wait = 20) => (await (await fetch(`${AG}/cmd?wait=${wait}`, { method: "POST", body: JSON.stringify({ host: "bg", ttl: 30, ...c }) })).json()).result || {};
const A = ctx.pages()[0] || (await ctx.newPage()); await A.goto(`http://127.0.0.1:${P}/chart?sym=BTC`);
const B = await ctx.newPage(); await B.goto(`http://127.0.0.1:${P}/chart?sym=ETH`);
const Y = await ctx.newPage(); await Y.goto(`http://localhost:${P}/youtube`); await Y.bringToFront();
const front = async () => (await cmd({ type: "bg", api: "tabs.query", args: [{ active: true }] })).result?.[0]?.title;
const v = (pg) => pg.evaluate(() => window.__scxV).catch(() => null);
await until(async () => (await (await fetch(`${AG}/results`)).json()).live?.bg);
ok(extId === JSON.parse(readFileSync(join(HERE, "../ext-key.json"), "utf8")).id, `fixed extension id from the manifest key: ${extId}`);
await sw.evaluate(() => { self.__simMark = "same-core"; });

// THE VOTE VERSION on the chart (agent v20): what the agent drew, checked against the shared module run here on the very
// candles the agent used (the chart's + the 5m/15m/1h/4h/1D it fetched), plus an independent check of the Daily+4H gate
const VOPT = (tf) => ({ vote: { tfs: [5, 15, 60], rule: "majority", d4h: "gate", bars: tf }, retest: true });
const GREY = "#8e8f94", secOf = (t) => Math.floor(t / 1000);
const view = (pg) => pg.evaluate(() => { const s = window.__scxChartState; return s && s.input && { key: s.key, err: s.err, bars: s.input.bars, tf: s.input.tf,
  shapes: [...window.__shapes.values()].map((x) => ({ shape: x.o.shape, text: x.o.text, pts: x.pts, bg: x.o.overrides && x.o.overrides.backgroundColor, sym: x.sym })) }; });
function checkDrawing(V) {
  const bars = V.bars, n = bars.length, r = xscalper(bars, VOPT(V.tf)), sigs = r.signals.filter((s) => s.i >= n - 400), bad = [];
  const C = bars[n - 1].t - bars[n - 2].t, dirAt = (tb, tfMin, t) => { const rows = xscalper(tb).rows; let j = -1; while (j + 1 < tb.length && tb[j + 1].t + tfMin * 60000 <= t + C) j++; return j >= 0 ? rows[j].dir : 0; };
  const texts = V.shapes.filter((x) => x.shape === "text"), rects = V.shapes.filter((x) => x.shape === "rectangle"), lines = V.shapes.filter((x) => x.shape === "trend_line");
  const tags = texts.filter((x) => /^(BUY|SELL) \d+\/\d+$/.test(x.text)), st = {};
  for (const s of sigs) {
    const R = s.retest, t = secOf(s.t), tag = tags.find((x) => x.pts[0].time === t); st[R.state] = (st[R.state] || 0) + 1;
    const sum = s.vote.strength.split(" ").reduce((z, x) => z + +x.split("/")[0], 0);
    if (!tag || tag.text !== `${s.side} ${sum}/21`) bad.push(`tag ${t}: ${tag && tag.text} want ${s.side} ${sum}/21`);
    const d = s.side === "BUY" ? 1 : -1; if (dirAt(V.tf[240], 240, s.t) !== d || dirAt(V.tf[1440], 1440, s.t) !== d) bad.push(`tag ${t} against the Daily+4H trend`);
    const dead = R.state === "failed" || R.state === "none";
    if (tag && dead !== (tag.bg === GREY)) bad.push(`tag ${t} ${R.state} but colour ${tag.bg}`);
    const cd = texts.filter((x) => x.pts[0].time === t && /^⏳ \d$/.test(x.text));
    if (R.state === "pending" ? cd.length !== 1 || cd[0].text !== `⏳ ${R.deadlineI - (n - 1)}` : cd.length) bad.push(`countdown ${t}: ${cd.map((x) => x.text)} (${R.state})`);
    const tc = R.state === "confirmed" ? secOf(bars[R.i].t) : null, ticks = texts.filter((x) => x.text === "✓" && x.pts[0].time === tc), boxes = rects.filter((x) => x.pts[0].time === tc);
    if (R.state === "confirmed" && (ticks.length !== 1 || boxes.length !== 2 || lines.filter((x) => x.pts[0].time === tc).length !== 1)) bad.push(`confirmed ${t}: ✓ ${ticks.length}, boxes ${boxes.length} at the confirmation candle`);
  }
  const conf = st.confirmed || 0, want = sigs.length + (st.pending || 0) + 4 * conf;
  if (V.shapes.length !== want || rects.length !== 2 * conf) bad.push(`${V.shapes.length} shapes, want ${want} (nothing else on the chart)`);
  const ungated = xscalper(bars, { vote: { tfs: [5, 15, 60], rule: "majority", d4h: "none", bars: V.tf } }).signals.filter((s) => s.i >= n - 400).length;
  return { ok: !bad.length, bad: bad.slice(0, 4), sigs, st, ungated, n, text: tags.map((x) => x.text) };
}

// 1. v1
ok(await until(async () => (await v(A)) === 1 && (await v(B)) === 1, 40000), "v1: both chart tabs run the served agent v1");
ok(await A.evaluate(() => !!document.getElementById("sc-time")), "v1: the GTA timer is on the trading tab");
ok((await Y.evaluate(() => window.__scxV)) === undefined && !(await Y.evaluate(() => !!document.getElementById("sc-time"))), "v1: nothing injected into YouTube");
const shapesOf = (pg) => pg.evaluate(() => { const k = {}; for (const s of window.__shapes.values()) k[s.o.shape] = (k[s.o.shape] || 0) + 1; return k; });
const drawnOk = await until(async () => { const k = await shapesOf(A); return k.rectangle > 0 && !k.polyline ? k : null; }, 20000);
ok(!!drawnOk, `X Scalper drawn with the chart's own tools: ${JSON.stringify(drawnOk)}`);
// the same signals as the shared module on the same candles: gated tags only, vote strength, retest marks, nothing else
const V1 = await view(A), c1 = checkDrawing(V1), k1 = await shapesOf(A);
ok(c1.ok && c1.sigs.length > 0, `vote version drawn: ${c1.sigs.length} gated tags of ${c1.ungated} ungated vote flips (${c1.text.join(", ")}), retest ${JSON.stringify(c1.st)} ${c1.bad.join("; ")}`);
ok(!k1.arrow_up && !k1.arrow_down && !k1.polyline, `no arrows, no clouds: ${JSON.stringify(k1)}`);
const asked = await A.evaluate(() => window.__hlAsked.slice());
ok(["5m", "15m", "1h", "4h", "1d"].every((iv) => asked.includes("BTC " + iv)), `the vote timeframes fetched for the chart's symbol: ${[...new Set(asked)].join(", ")}`);
const badge = await A.evaluate(() => document.getElementById("scx-last")?.textContent || "");
ok(!badge, `clean look: no badge over the chart`);
ok((await front()) === "youtube", "YouTube is in front after v1");
await A.evaluate(() => { window.__noReload = 1; });

// 2. v2 published, nothing touched on the laptop: the core sees it by itself (30 s check in the test build)
await mf.setOptions(opts(2));
const t2 = Date.now();
ok(await until(async () => (await v(A)) === 2 && (await v(B)) === 2, 75000, 500), `v2 published on the worker: both chart tabs run v2 in ${Math.round((Date.now() - t2) / 1000)} s, no extension reload`);
ok((await A.evaluate(() => window.__noReload)) === undefined, "v2: the background chart tab was reloaded by the core");
ok((await front()) === "youtube" && (await Y.evaluate(() => document.visibilityState)) === "visible", "v2: YouTube stayed in front");
ok((await sw.evaluate(() => self.__simMark)) === "same-core", "v2: the extension's core was never reloaded (same service worker)");
const pong = await cmd({ type: "ping" });
ok(pong.agent === 2 && pong.build === BUILD && pong.name === "Supercomputer X", `the line reports it: ${JSON.stringify({ build: pong.build, agent: pong.agent })}`);

// 3. v3 with a chart tab in front (quiet on): swapped in place
await B.bringToFront(); await B.evaluate(() => { window.__noReload = 1; });
await mf.setOptions(opts(3)); await cmd({ type: "agent", check: true });
ok(await until(async () => (await v(B)) === 3 && (await v(A)) === 3, 30000), "v3: both tabs on v3");
ok((await B.evaluate(() => window.__noReload)) === 1, "v3: the chart tab in front was swapped in place, not reloaded (quiet on)");
ok(await until(async () => ((await shapesOf(B)).text || 0) > 0), "v3: the drawing is back on the swapped tab");
await Y.bringToFront();

// 3b. the retest, walked candle by candle on the ETH chart (in the background, YouTube in front): the chart is cut back to
// the moment a tag printed, then given its next candles
const VB = await view(B), cb = checkDrawing(VB);
ok(cb.ok, `ETH chart drawn right: ${cb.sigs.length} tags, retest ${JSON.stringify(cb.st)} ${cb.bad.join("; ")}`);
const cs = cb.sigs.find((s) => s.retest.state === "confirmed" && s.retest.i - s.i >= 3), fs_ = cb.sigs.find((s) => s.retest.state === "failed") || cb.sigs.find((s) => s.retest.state === "none");
ok(!!cs && !!fs_, `the ETH chart has a tag confirmed ${cs && cs.retest.i - cs.i} candles later and one that ${fs_ && fs_.retest.state === "none" ? "ran away" : "failed"}`);
const stateAt = async (len, fire, want, ms = 15000) => { await B.evaluate(([x, f]) => window.__cut(x, f), [len, fire]);
  return until(async () => { const V = await view(B); if (!V || V.bars.length !== len) return null; const c = checkDrawing(V); return c.ok && want(V, c) ? c : null; }, ms); };
const tagOf = (V, s) => V.shapes.find((x) => x.shape === "text" && x.pts[0].time === secOf(s.t) && /^(BUY|SELL)/.test(x.text)) || {};
const cdOf = (V, s) => (V.shapes.find((x) => x.shape === "text" && x.pts[0].time === secOf(s.t) && /^⏳/.test(x.text)) || {}).text;
if (cs) {
  ok(!!(await stateAt(cs.i + 1, true, (V) => cdOf(V, cs) === "⏳ 5" && tagOf(V, cs).bg !== GREY)), `${cs.side} tag printed: "⏳ 5", no box yet`);
  ok(!!(await stateAt(cs.i + 3, false, (V) => cdOf(V, cs) === "⏳ 3", 40000)), `two candles later (found by the agent's own poll): "⏳ 3"`);
  ok(!!(await stateAt(cs.retest.i + 1, true, (V) => { const t = secOf(VB.bars[cs.retest.i].t); return !cdOf(V, cs) && V.shapes.some((x) => x.text === "✓" && x.pts[0].time === t) && V.shapes.filter((x) => x.shape === "rectangle" && x.pts[0].time === t).length === 2; })),
    `confirmed: the countdown is gone, a ✓ on the confirmation candle and the box starts there`);
}
if (fs_) {
  const end = fs_.retest.state === "failed" ? fs_.retest.i + 1 : fs_.retest.deadlineI + 1;
  ok(!!(await stateAt(fs_.i + 1, true, (V) => cdOf(V, fs_) === "⏳ 5")), `${fs_.side} tag printed: "⏳ 5"`);
  ok(!!(await stateAt(end, true, (V) => tagOf(V, fs_).bg === GREY && !cdOf(V, fs_) && !V.shapes.some((x) => x.shape === "rectangle" && x.pts[0].time >= secOf(fs_.t) && x.pts[0].time <= secOf(VB.bars[end - 1].t)))),
    `${fs_.retest.state}: the tag greys out, no box`);
}
await B.evaluate(() => window.__cut(null, true));
ok(await until(async () => { const V = await view(B); return V && V.bars.length === VB.bars.length && checkDrawing(V).ok; }), "ETH chart back to all its candles, drawn right");
ok((await front()) === "youtube", "YouTube stayed in front through the retest walk");

// 4. every timeframe, on the chart's own candles
const TFS = ["1", "5", "15", "60", "240", "1D", "1W", "1M"];
for (const r of TFS) {
  await A.evaluate((x) => window.__setRes(x), r);
  const got = await until(async () => { const V = await view(A); if (!V || !V.key.includes(`|${r}|`)) return null; const c = checkDrawing(V); return c.ok ? c : null; }, 15000);
  ok(!!got, `timeframe ${r}: redrawn from the chart's candles, vote version: ${got && got.sigs.length} tags ${got && JSON.stringify(got.st)}`);
}
{ const asked = await A.evaluate(() => window.__hlAsked.slice()), cnt = (iv) => asked.filter((x) => x === "BTC " + iv).length;
  ok(cnt("1d") === 1 && cnt("4h") === 1 && cnt("1h") <= 2, `cached per symbol and timeframe: after ${TFS.length} redraws Hyperliquid was asked 1d x${cnt("1d")}, 4h x${cnt("4h")}, 1h x${cnt("1h")}, 5m x${cnt("5m")}`); }
await A.evaluate(() => window.__setRes("15"));
// symbol change: old drawing removed, new one for the new symbol
await A.evaluate(() => window.__setSymbol("SOL"));
ok(await until(async () => A.evaluate(() => { const all = [...window.__shapes.values()]; return all.length > 0 && all.every((s) => /SOL/.test(s.sym)); })) && checkDrawing(await view(A)).ok, "symbol change: redrawn for SOL (vote version), nothing left from BTC");
// a chart with no data of its own: public candles at each timeframe (aggregated when the source has no such interval)
const N = await ctx.newPage(); await N.goto(`http://127.0.0.1:${P}/chart?sym=BTC&noexport=1&res=45`); await Y.bringToFront();
const want = [["45", "15m"], ["1", "1m"], ["180", "1h"], ["240", "4h"], ["1D", "1d"], ["2D", "1d"], ["1W", "1w"], ["1M", "1M"]];
for (const [r, iv] of want) {
  if (r !== "45") await N.evaluate((x) => window.__setRes(x), r);
  const got = await until(async () => { const st = await N.evaluate(() => { const s = window.__scxChartState; return s && { key: s.key, src: s.src, n: s.drawn }; }); return st && st.key.includes(`|${r}|`) && !st.err ? st : null; }, 20000);
  ok(!!got && got.src.startsWith(`hyperliquid ${iv}`), `public candles, timeframe ${r}: ${got && got.src}`);
}
ok((await front()) === "youtube", "YouTube still in front after all redraws");

// 5. the popup
await (await fetch(`${BASE}/pnl`, { method: "POST", body: JSON.stringify({ tv: { equity: 100250, realized: 200, unrealized: 50, positions: ["BTCUSD Long 1"] } }) })).text();
const pop = await ctx.newPage(); await pop.setViewportSize({ width: 348, height: 560 }); await pop.goto(`chrome-extension://${extId}/popup.html`);
await until(() => pop.evaluate(() => /connected/.test(document.getElementById("lineTxt").textContent) && /250/.test(document.getElementById("pnl").textContent)), 15000);
const P1 = await pop.evaluate(() => ({ build: document.getElementById("build").textContent, line: document.getElementById("lineDot").className, quiet: document.getElementById("quiet").checked, chart: document.getElementById("chart").checked, pad: document.getElementById("pad").href, win: document.querySelectorAll("#win .row").length, pnl: document.getElementById("pnl").textContent, agent: document.getElementById("agent").textContent }));
ok(P1.build === `build ${BUILD}` && P1.line.includes("on") && P1.quiet && P1.chart && P1.agent === "v3", `popup: ${P1.build}, line green, quiet on, chart on, page agent ${P1.agent}`);
ok(P1.pad === `${BASE}/pad` && P1.win === 2 && /\+\$250\.00/.test(P1.pnl) && /BTCUSD Long/.test(P1.pnl), `popup: crypto + Nasdaq windows, P&L ${P1.pnl.slice(0, 60)}…, pad link ${P1.pad}`);
await pop.screenshot({ path: join(SHOTS, "popup-857.png") });
await pop.click("#chart");
ok(await until(async () => (await A.evaluate(() => window.__shapes.size)) === 0 && !(await A.evaluate(() => !!document.getElementById("scx-last")))), "chart switch off in the popup: the drawing is gone");
await pop.click("#chart");
ok(await until(async () => (await A.evaluate(() => window.__shapes.size)) > 0), "chart switch on again: drawn again");
await pop.close();
await A.bringToFront(); await sleep(800); await A.screenshot({ path: join(SHOTS, "x-scalper-standin.png") });
// the line drops: the popup turns red
await mf.dispose();
const pop2 = await ctx.newPage(); await pop2.goto(`chrome-extension://${extId}/popup.html`);
ok(await until(() => pop2.evaluate(() => document.getElementById("lineDot").className === "dot" && /offline/.test(document.getElementById("lineTxt").textContent)), 20000), "line down: the popup shows it red, offline");
await ctx.close(); srv.close(); rmSync(tmp, { recursive: true, force: true });
console.log(fails.length ? `\n${fails.length} FAILED` : "\nALL OK"); process.exit(fails.length ? 1 : 0);
