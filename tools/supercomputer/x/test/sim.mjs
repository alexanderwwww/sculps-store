// FULL SIMULATION of Supercomputer X (Alex's rule 0: the whole job, the way it runs on his machine, nothing real touched).
//   The daytrader worker's own code runs in Miniflare on 127.0.0.1 (the agent line), the current Supercomputer extension build
//   runs in Chromium on that local line, stand-in exchange pages on 127.0.0.1 (Hyperliquid, TradingView paper, the Kraken Prop
//   stand-in from cursor/test), a YouTube stand-in stays IN FRONT the whole time, and `python3 x/run.py --dry` (the real
//   supervisor) drives them through the line. Quiet is on. No real line, no real order, no real browser.
//   node x/test/sim.mjs
import { chromium } from "playwright";
import { Miniflare, convertV4MiniflareOptions } from "miniflare";
import { build } from "esbuild";
import http from "node:http";
import { execFileSync, spawn } from "node:child_process";
import { mkdtempSync, rmSync, readFileSync, writeFileSync, existsSync, mkdirSync, appendFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { makeExchange, serve, ALEX } from "./standins.mjs";
import { workerBundle, DO } from "../../cursor/test/worker-bundle.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), XD = join(HERE, ".."), SC = join(XD, ".."), CUR = join(SC, "cursor"), TOOLS = join(SC, "..");
const fails = []; const ok = (c, m) => { console.log(`${c ? "  ok " : "FAIL "} ${m}`); if (!c) fails.push(m); };
const sleep = (ms) => new Promise((z) => setTimeout(z, ms));
const tmp = mkdtempSync(join(tmpdir(), "sim-x-run-")); const XT = join(tmp, "xtmp"), JD = join(tmp, "journal"); mkdirSync(XT); mkdirSync(JD);

// 1. the line
const mf = new Miniflare(convertV4MiniflareOptions({ modules: true, script: await workerBundle({ build: "857" }), compatibilityDate: "2026-09-15", durableObjects: DO, port: 0, host: "127.0.0.1", bindings: { X_MATCHES: "127.0.0.1" } })); // the served page agent (v21: the generic cursor) on the stand-ins
const AG = new URL("agent", (await mf.ready).href).href.replace(/\/$/, "");
const cmd = async (c, wait = 20) => (await fetch(`${AG}/cmd?wait=${wait}`, { method: "POST", body: JSON.stringify(c) })).json();

// 2. stand-ins: one exchange state, separate ports per site (each page's host is its own line host)
const X = makeExchange();
const hl = await serve(X), tv = await serve(X), yt = await serve(X), api = await serve(X);
const HLH = `127.0.0.1:${hl.port}`, TVH = `127.0.0.1:${tv.port}`;
const bundle = (await build({ entryPoints: [join(HERE, "kraken-page.jsx")], bundle: true, write: false, format: "iife", jsx: "automatic", define: { "process.env.NODE_ENV": '"production"' }, nodePaths: [join(TOOLS, "../node_modules")], minify: true })).outputFiles[0].text;
const propHtml = readFileSync(join(CUR, "test/prop-page.html"), "utf8");
const kr = http.createServer((q, r) => { if (q.url.startsWith("/prop-page.js")) { r.setHeader("content-type", "text/javascript"); return r.end(bundle); } r.setHeader("content-type", "text/html"); r.end(propHtml); }).listen(0, "127.0.0.1");
await new Promise((z) => kr.once("listening", z));

// 3. the extension, built as the release is, on the local line, in test mode (it injects on the 127.0.0.1 Kraken stand-in)
const ext = join(tmp, "ext");
execFileSync("node", [join(CUR, "build.mjs"), ext, "--test"], { env: { ...process.env, CU_BUILD: "857", CU_LINE_BASE: AG, CU_UPDATE_URL: "" }, stdio: "inherit" });
const ctx = await chromium.launchPersistentContext(join(tmp, "profile"), { channel: "chromium", headless: !process.env.DISPLAY, viewport: { width: 1920, height: 1080 }, ignoreDefaultArgs: ["--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows"], args: [`--disable-extensions-except=${ext}`, `--load-extension=${ext}`] }); // Chrome's real background behaviour, as on Alex's Mac
let [sw] = ctx.serviceWorkers(); if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 });
const front = ctx.pages()[0] || (await ctx.newPage()); await front.goto(`http://127.0.0.1:${yt.port}/youtube`);
const pages = {};
const openTab = async (name, url) => { // a real BACKGROUND tab in the same window as YouTube (chrome.tabs.create, active false), as on Alex's Chrome
  const wait = ctx.waitForEvent("page", { timeout: 15000 }); const r = await cmd({ type: "open", url, active: false }); const p = await wait;
  p.on("pageerror", (e) => console.log(`PAGEERROR ${name}: ${e.message}`)); if (process.env.X_DEBUG) p.on("console", (m) => console.log(`CONSOLE ${name}: ${m.text()}`.slice(0, 300)));
  await p.waitForLoadState("load"); pages[name] = p; pages[name].tabId = r.result?.opened?.id; return p; };
const frontTitle = async () => { const a = (await cmd({ type: "bg", api: "tabs.query", args: [{ active: true }] })).result?.result || []; return a.length === 1 ? a[0].title : `${a.length} active tabs: ${a.map((t) => t.title).join(",")}`; };

// the supervisor's environment: everything local, every file in a temp dir
const S = JSON.parse(readFileSync(join(XD, "settings.json"), "utf8"));
const proven = join(tmp, "proven.json"), WH = "0x00000000000000000000000000000000000000a1";
writeFileSync(proven, JSON.stringify({ wallets: [{ a: WH, name: "sim whale" }] })); writeFileSync(join(tmp, "tiers.json"), JSON.stringify({ whales: [] })); writeFileSync(join(tmp, "ins.json"), JSON.stringify({ wallets: [] }));
const settings = (patch = {}) => { const s = JSON.parse(JSON.stringify(S)); s.whales.proven_file = proven; s.whales.tiers_file = join(tmp, "tiers.json"); s.whales.insiders_file = join(tmp, "ins.json"); s.whales.every_s = 0;
  s.live_override = ["daily_trend:ETH", "orb_btc:kraken"]; s.accounts.hyperliquid.limit_wait_s = 20;
  /* the machinery sections test the Hyperliquid road itself; Alex's real file (hold + crt_hl only) is section CRT */ s.accounts.hyperliquid.hold = false; s.strategies.daily_trend.on = true; s.strategies.orb_btc.venues = ["hyperliquid", "kraken"]; s.accounts.kraken.limit_wait_s = 8; for (const [k, v] of Object.entries(patch)) k.split(".").reduce((o, p, i, a) => (i === a.length - 1 ? (o[p] = v) : o[p]), s);
  const f = join(tmp, `settings-${Math.random().toString(36).slice(2)}.json`); writeFileSync(f, JSON.stringify(s)); return f; };
const ENV = { ...process.env, AGENT_LINE: AG, X_TMP: XT, X_JOURNAL_DIR: JD, X_HL_INFO: `http://127.0.0.1:${api.port}/info`, X_HL_HOST: HLH, X_TV_HOST: TVH,
  X_KRAKEN_API: `http://127.0.0.1:${api.port}`, X_KR_HOST: `127.0.0.1:${kr.address().port}`, X_YAHOO: `http://127.0.0.1:${api.port}`, X_WHY_DELAY: "2" };
const journal = () => (existsSync(join(JD, "x-journal.jsonl")) ? readFileSync(join(JD, "x-journal.jsonl"), "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l)) : []);
let mark = 0; const since = () => { const j = journal(); const out = j.slice(mark); return out; }; const cut = () => { mark = journal().length; };
const scenario = (name, clock) => { const d = JSON.parse(execFileSync("python3", [join(HERE, "scenario.py"), name, clock], { maxBuffer: 1 << 28 }).toString()); X.book = d.book; X.nq = d.NQ; for (const c of ["BTC", "ETH", "SOL"]) X.bars[c] = d[c]; };
const runX = (clock, jobs, extra = {}, args = []) => new Promise((z) => {
  const p = spawn("python3", [join(XD, "run.py"), "--cycles", "1", "--jobs", jobs, ...args], { env: { ...ENV, X_CLOCK: clock, X_SETTINGS: extra.settings || settings(), ...(extra.env || {}) } });
  let out = ""; p.stdout.on("data", (d) => (out += d)); p.stderr.on("data", (d) => (out += d)); p.on("close", (rc) => z({ rc, out }));
  if (extra.during) extra.during(p);
});
const ev = (rows, e, rule) => rows.filter((r) => r.event === e && (!rule || r.job === rule));
writeFileSync(join(XT, "quiet"), ""); // QUIET on for the whole run: nothing may front a tab

for (let i = 0; i < 60 && !((await (await fetch(`${AG}/results`)).json()).live || {}).bg; i++) await sleep(250);
await openTab("hl", `http://${HLH}/trade/ETH`); await openTab("tv", `http://${TVH}/chart/GBourfmU/?symbol=OANDA%3ANAS100USD`);
const KR = (q) => `http://127.0.0.1:${kr.address().port}/prop/account/TEST123/trade/btc-usd?tab=positions&still=1&${q}`;
await openTab("kr", KR("equity=5000&available=4950"));
for (let i = 0; i < 60; i++) { const l = (await (await fetch(`${AG}/results`)).json()).live || {}; if (l[HLH] && l[TVH] && l["pro.kraken.com"] && l.bg) break; await sleep(250); }
const live = (await (await fetch(`${AG}/results`)).json()).live || {};
ok(!!(live[HLH] && live[TVH] && live["pro.kraken.com"]), `stand-in tabs on the local line: ${Object.keys(live).join(", ")}`);
ok((await frontTitle()) === "youtube", "YouTube stand-in is the tab in front");
// Chrome's own word on it (Playwright emulates focus on pages it drives, so document.visibilityState is not trusted here):
// the tab is not the active tab of the one window, and YouTube is
const hidden = async (n) => { const t = ((await cmd({ type: "tabs" })).result?.tabs || []).find((x) => x.id === pages[n].tabId); return t && !t.active ? "hidden" : "visible"; };

// ---- A. background tabs take clicks: a CDP (trusted) mouse click on a hidden tab ----
const tabs = (await cmd({ type: "tabs" })).result?.tabs || []; const hlTab = tabs.find((t) => /Hyperliquid/.test(t.title));
const r0 = await pages.hl.evaluate(() => { const r = document.getElementById("probe").getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
for (const type of ["mousePressed", "mouseReleased"]) await cmd({ type: "cdp", tab: hlTab.id, method: "Input.dispatchMouseEvent", params: { type, x: r0[0], y: r0[1], button: "left", clickCount: 1 } });
await sleep(600);
const vis = await hidden("hl"); ok(X.trusted === 1 && vis === "hidden", `CDP click landed on the HIDDEN Hyperliquid tab as a trusted click (${X.trusted}, page ${vis}), YouTube in front: ${await frontTitle()}`);

// ---- CRT. THE CRT 9:45 NASDAQ CANDLE ON HYPERLIQUID xyz:XYZ100 (Alex 24 Nov 17:00: "trade it, bro"; "trade the move as long as it goes").
//      Alex's REAL settings file (Hyperliquid on hold, crt_hl the only Hyperliquid rule), the REAL xyz:XYZ100 candles of 23/24 Nov
//      (x/test/xyz100-real.json), $43.44 Unified Account. 16:40 ONE background tab, drawn, 30x on the page -> 16:46 market LONG with the
//      stop on the ticket -> stop read back -> TP1 half at the midpoint (reduce-only) -> TP1 fills: stop to entry, then the 0.5% trail
//      moves the stop on the exchange (new one first, old one cancelled) -> no 18:30 exit after TP1 -> the trail stop fills -> exit from
//      the fills, tab closed. Then: 22:55 close, 18:30 exit before TP1, no setup (23 Nov swept both sides), Thanksgiving / half day /
//      weekend (no tab at all), an undrawn page (nothing sent), the stop missing after the fill (flattened + halted). ----
{
  let J; const C = "xyz:XYZ100", REAL = JSON.parse(readFileSync(join(HERE, "xyz100-real.json"), "utf8")), DAYMS = 86_400_000;
  const shift = (days) => Object.fromEntries(["4h", "15m", "1m"].map((k) => [k, REAL[k].map((b) => [b[0] + days * DAYMS, ...b.slice(1)])]));
  const hl3 = await serve(X), HL3 = `127.0.0.1:${hl3.port}`;
  // this section proves the 16:46 market entry ("immediate"); Alex's file runs "retest" (25 Nov), proven in section CRT-R below
  const CS = settings({ live_override: S.live_override, "accounts.hyperliquid.hold": S.accounts.hyperliquid.hold, "strategies.daily_trend.on": S.strategies.daily_trend.on, "strategies.crt_hl.entry_mode": "immediate" });
  ok(S.accounts.hyperliquid.hold === true && JSON.stringify(S.accounts.hyperliquid.hold_except) === '["crt_hl"]' && S.live_override.includes("crt_hl"), `Alex's file: Hyperliquid held, crt_hl the only exception, live: ${JSON.stringify(S.live_override)}`);
  const runC = (clock, extra = {}) => runX(clock, "crt_hl", { settings: CS, ...extra, env: { X_HL_HOST: HL3, X_DEBUG: process.env.X_DEBUG || "", ...(extra.env || {}) } });
  const cst = () => (existsSync(join(JD, "crt-hl-state.json")) ? JSON.parse(readFileSync(join(JD, "crt-hl-state.json"), "utf8")) : {});
  const crtLine = () => (readFileSync(join(XT, "x-status.txt"), "utf8").split("\n").find((l) => / crt-hl: /.test(l)) || "");
  const tabsNow = async () => (await cmd({ type: "tabs" })).result?.tabs || [];
  const hlTabs = async () => (await tabsNow()).filter((t) => (t.url || "").includes(HL3));
  const opened = () => X.log.filter((l) => l[0] === "order");
  const xo = () => X.orders.filter((o) => o.coin === C && o.state === "open");
  X.reset(); X.fills = []; X.liq = {}; X.bookDead = false; X.dropTpsl = false; const eq0 = X.equity; X.equity = 43.44; X.bars[C] = shift(0); X.book[C] = [26341, 26343];
  const nTabs0 = (await tabsNow()).length;

  // Tue 24 Nov 16:40: the ONE tab
  cut(); let r = await runC("2026-11-24 16:40"); J = since();
  let mine = await hlTabs(); const prep = ev(J, "prep", "crt_hl")[0];
  if (!prep) console.log("CRT PREP DEBUG", JSON.stringify(J).slice(0, 2000), r.out.slice(-3000));
  ok(mine.length === 1 && !mine[0].active && /\/trade\/xyz:XYZ100$/.test(mine[0].url) && ev(J, "tab_open", "crt_hl")[0]?.hl_tabs === 1 && (await tabsNow()).length === nTabs0 + 1, `16:40: ONE background tab on /trade/xyz:XYZ100 (tabs ${nTabs0} -> ${(await tabsNow()).length}): ${mine.map((t) => t.url).join(", ")}`);
  const p3 = ctx.pages().find((p) => p.url().includes(HL3));
  ok(!!prep && prep.page?.book >= 4 && prep.leverage === "30x" && (await p3?.evaluate(() => document.getElementById("lev").textContent)) === "30x" && !opened().length, `16:40 prep: the tab drawn until its order book showed (${prep?.page?.book} rows), XYZ100's max 30x (meta, live) set on the page, no order: ${JSON.stringify(prep && { page: prep.page, lev: prep.leverage })}`);
  ok((await frontTitle()) === "youtube" && !(await hlTabs())[0]?.active, "16:40: YouTube stays in front");

  // 16:46: the 16:30 candle closed 26307, back above the 26202 low after the 26085 sweep -> LONG at market
  cut(); r = await runC("2026-11-24 16:46"); J = since();
  const su = ev(J, "setup", "crt_hl")[0], cw = ev(J, "why", "crt_hl")[0], co = opened()[0], copen = ev(J, "open", "crt_hl")[0];
  if (!copen) console.log("CRT ENTRY DEBUG", JSON.stringify(J).slice(0, 3000), r.out.slice(-4000));
  ok(su?.side === 1 && su.L === 26202 && su.H === 26812 && su.sweep === 26085 && su.stop === 26070 && su.mid === 26507, `setup on the real candles: ${su?.base}`);
  ok(!!cw && /^CRT 9:45 LONG XYZ100/.test(cw.why[0]) && J.indexOf(cw) < J.indexOf(copen), `WHY first: ${cw?.why.slice(0, 4).join(" | ")}`);
  const loss = +(cw?.why.find((x) => /loss at the stop/.test(x)) || "").match(/~\$([\d.]+)/)?.[1];
  ok(co && co[1].kind === "market" && co[1].side === "long" && +co[1].sl === 26070 && !co[1].tp && !co[1].reduce, `MARKET long with the stop 26070 on the ticket: ${JSON.stringify(co?.[1])}`);
  const sz = +co?.[1].sz, Nn = sz * 26343;
  ok(sz > 0 && loss <= 43.44 * 0.25 + 1e-9 && sz * (26343 - 26070) <= 43.44 * 0.25 && Nn <= 43.44 * 30 * 0.95 && Nn / 30 <= 43.44, `size ${sz} = $${Nn.toFixed(2)} at 30x (margin $${(Nn / 30).toFixed(2)} of $43.44), loss at the stop $${loss} <= 25% of $43.44`);
  const tp1o = xo().find((o) => o.reduce && !o.trigger), slo = xo().find((o) => o.trigger);
  ok(tp1o && tp1o.px === 26507 && tp1o.side === "A" && Math.abs(tp1o.sz - Math.floor(sz / 2 * 1e4) / 1e4) < 1e-9 && slo?.px === 26070 && !!ev(J, "protected", "crt_hl")[0], `on the exchange: stop ${slo?.px} (read back) + TP1 reduce-only ${tp1o?.sz} @ ${tp1o?.px} (half, the range midpoint)`);
  ok(cst().trade?.entry === 26343 && copen?.lev === 30 && (await hlTabs()).length === 1 && (await frontTitle()) === "youtube", `open in X's own state; still ONE tab, in the background; YouTube in front: ${crtLine()}`);
  // the other Hyperliquid rules stay off under Alex's file
  const nb = opened().length; cut(); await runX("2026-11-24 22:15", "whale_copy,hl_scalp,daily_trend,learned", { settings: CS, env: { X_HL_HOST: HL3 } }); J = since();
  const sl = readFileSync(join(XT, "x-status.txt"), "utf8");
  ok(/hl-scalp: off/.test(sl) && /daily-trend: off/.test(sl) && /learned: off/.test(sl) && /whale-copy: not live/.test(sl) && opened().length === nb, `every other Hyperliquid rule stays off (hold): ${sl.trim().split("\n").filter((l) => /hl-scalp|daily-trend|learned|whale-copy/.test(l)).join(" | ")}`);
  // 17:10 between entry and TP1: nothing is sent
  X.book[C] = [26420, 26422]; cut(); const n0 = opened().length; await runC("2026-11-24 17:10"); J = since();
  ok(opened().length === n0 && /TP1 26507/.test(crtLine()), `17:10 below TP1: nothing sent: ${crtLine()}`);
  // 17:20 TP1 fills -> stop to entry, then the 0.5% trail from the best price moves it again (new stop on first, old one cancelled)
  X.fill(tp1o); X.book[C] = [26509, 26511]; cut(); r = await runC("2026-11-24 17:20"); J = since();
  const mv = ev(J, "stop_moved", "crt_hl"), stops = () => xo().filter((o) => o.trigger).map((o) => o.px);
  if (!mv.length) console.log("CRT TP1 DEBUG", JSON.stringify(J).slice(0, 2500), r.out.slice(-3000));
  ok(!!ev(J, "tp1", "crt_hl")[0] && mv[0]?.to === 26343 && mv.at(-1)?.to === 26377 && JSON.stringify(stops()) === "[26377]", `TP1 filled -> stop to entry 26343, then trail 0.5% under the best 26510 -> ${mv.at(-1)?.to}; ONE stop on the exchange: ${JSON.stringify(stops())}`);
  const so = X.orders.filter((o) => o.coin === C && o.trigger && o.reduce && o.state === "open")[0];
  ok(so && Math.abs(so.sz - X.pos[C]) < 1e-9 && so.side === "A", `the trail stop is reduce-only for the rest (${so?.sz} = position ${X.pos[C]})`);
  // 18:40, after TP1: NO 18:30 exit; price 26800 -> the stop trails to 26666
  X.book[C] = [26799, 26801]; cut(); r = await runC("2026-11-24 18:40"); J = since();
  ok(!ev(J, "exit", "crt_hl").length && X.pos[C] > 0 && ev(J, "stop_moved", "crt_hl")[0]?.to === 26666 && JSON.stringify(stops()) === "[26666]", `18:40 after TP1: still open (no 18:30 exit), stop trailed to ${JSON.stringify(stops())}: ${crtLine()}`);
  // 19:00 a pullback to 26700: the trail does not move back, nothing sent
  X.book[C] = [26700, 26702]; cut(); const n1 = opened().length; await runC("2026-11-24 19:00"); J = since();
  ok(opened().length === n1 && JSON.stringify(stops()) === "[26666]", `19:00 pullback: the stop stays at 26666, nothing sent`);
  // 19:30 the trail stop fills on the exchange -> exit read back from the fills, the tab closed
  const left = X.pos[C]; X.pos[C] = 0; so.state = "filled"; for (const o of xo()) if (o.trigger) o.state = "filled";
  X.fills = [{ coin: C, px: "26507", sz: String(tp1o.sz), dir: "Close Long", closedPnl: (tp1o.sz * (26507 - 26343)).toFixed(4), fee: "0.05", time: Date.parse("2026-11-24T15:20:00Z") },
    { coin: C, px: "26666", sz: String(left), dir: "Close Long", closedPnl: (left * (26666 - 26343)).toFixed(4), fee: "0.05", time: Date.parse("2026-11-24T17:29:00Z") }, { coin: C, px: "26343", sz: String(sz), dir: "Open Long", closedPnl: "0", fee: "0.42", time: Date.parse("2026-11-24T14:46:10Z") }];
  cut(); r = await runC("2026-11-24 19:30"); J = since(); const cx = ev(J, "exit", "crt_hl")[0];
  const want = tp1o.sz * (26507 - 26343) + left * (26666 - 26343) - 0.52;
  ok(cx?.kind === "trail" && Math.abs(cx.usd - want) < 0.01 && cx.R > 0 && !cst().trade && /done today/.test(crtLine()), `trail stop filled -> exit from the exchange's fills: +$${cx?.usd} (${cx?.R}R): ${crtLine()}`);
  ok((await hlTabs()).length === 0 && (await tabsNow()).length === nTabs0 && !!ev(J, "tab_close", "crt_hl")[0] && (await frontTitle()) === "youtube", `the day is done: X's tab closed (tabs back to ${(await tabsNow()).length}), YouTube in front`);
  cut(); await runC("2026-11-24 20:00"); J = since(); ok(!J.filter((x) => x.job === "crt_hl").length && (await hlTabs()).length === 0, "one trade a day: nothing more today, no tab");

  // Wed 2 Dec (same candles, +8 days): TP1, then 22:55 -> out at market through the position row
  const day = async (d, shiftDays) => { X.reset(); X.fills = []; X.bars[C] = shift(shiftDays); X.book[C] = [26341, 26343];
    await runC(`${d} 16:40`); cut(); const rr = await runC(`${d} 16:46`); const JJ = since(); return { rr, JJ }; };
  let D = await day("2026-12-02", 8);
  ok(!!ev(D.JJ, "open", "crt_hl")[0], `Wed 2 Dec: entered again (${ev(D.JJ, "open", "crt_hl")[0]?.entry})`);
  X.fill(xo().find((o) => o.reduce && !o.trigger)); X.book[C] = [26520, 26522]; await runC("2026-12-02 17:00");
  X.book[C] = [26600, 26602]; cut(); r = await runC("2026-12-02 22:56"); J = since(); let ex = ev(J, "exit", "crt_hl")[0];
  ok(ex?.kind === "close" && !!X.log.find((l) => l[0] === "closed" && l[1] === C) && !X.pos[C] && !xo().length && (await hlTabs()).length === 0, `22:56: out at market through the page (22:55 US close), no X order left, tab closed: ${ex?.why}`);
  // Thu 3 Dec: TP1 never fills -> 18:30 out at market
  D = await day("2026-12-03", 9); X.book[C] = [26380, 26382]; cut(); r = await runC("2026-12-03 18:31"); J = since(); ex = ev(J, "exit", "crt_hl")[0];
  ok(ex?.kind === "time" && !X.pos[C] && !xo().length && (await hlTabs()).length === 0, `18:31 before TP1: out at market: ${ex?.why}`);

  // Mon 23 Nov (real candles): both sides swept -> no trade, the tab closed
  X.reset(); X.bars[C] = shift(0); cut(); await runC("2026-11-23 16:40"); await runC("2026-11-23 16:46"); J = since();
  ok(/swept both sides/.test(ev(J, "no_setup", "crt_hl")[0]?.reason || "") && !opened().length && (await hlTabs()).length === 0, `Mon 23 Nov: ${ev(J, "no_setup", "crt_hl")[0]?.reason}; no order, tab closed`);
  // Thanksgiving, the half day after it, Saturday: no tab, nothing
  for (const [d, w] of [["2026-11-26", /Thanksgiving/], ["2026-11-27", /half day/], ["2026-11-28", /weekend/]]) {
    cut(); await runC(`${d} 16:40`); await runC(`${d} 16:46`); J = since();
    ok(w.test(ev(J, "skip", "crt_hl")[0]?.reason || "") && !ev(J, "tab_open", "crt_hl").length && !opened().length && (await hlTabs()).length === 0, `${d}: ${ev(J, "skip", "crt_hl")[0]?.reason}: no tab, nothing sent`);
  }
  // Fri 4 Dec: the page stops drawing its order book -> NOTHING is sent (the 24 Nov ACE failure), then too late -> done
  X.reset(); X.bars[C] = shift(10); X.book[C] = [26341, 26343]; await runC("2026-12-04 16:40"); X.bookDead = true; cut(); r = await runC("2026-12-04 16:46"); J = since();
  ok(/not drawn/.test(ev(J, "not_placed", "crt_hl")[0]?.why || "") && !opened().length && !X.log.some((l) => l[0] === "lost"), `undrawn page: ${ev(J, "not_placed", "crt_hl")[0]?.why?.slice(0, 120)}`);
  cut(); await runC("2026-12-04 16:51"); J = since(); X.bookDead = false;
  ok(/late/.test(ev(J, "done", "crt_hl")[0]?.why || "") && (await hlTabs()).length === 0, `16:51: ${ev(J, "done", "crt_hl")[0]?.why}; tab closed`);
  // Mon 7 Dec: the stop is not on the exchange after the fill -> flattened and HALTED
  X.dropTpsl = true; D = await day("2026-12-07", 13); X.dropTpsl = false;
  ok(!!ev(D.JJ, "flattened", "crt_hl")[0] || (/flattened|closed/.test(ev(D.JJ, "not_placed", "crt_hl")[0]?.why || "") && !X.pos[C] && !!cst().halted), `no stop after the fill -> flattened and halted: ${cst().halted}`);
  cut(); await runC("2026-12-08 16:46"); J = since(); ok(!opened().slice(1).length && /HALTED/.test(crtLine()), `halted: nothing more is sent: ${crtLine()}`);
  rmSync(join(JD, "crt-hl-state.json"), { force: true }); X.reset(); X.fills = []; X.liq = {};

  // ---- CRT-R. RETEST ENTRY (Alex 25 Nov 16:00: "do it when the candle does the retest ... don't enter right away on the 9:45 candle,
  //      wait to see where it drives"). Alex's file as it is (entry_mode retest), the real 24 Nov candles on Tue 8 Dec (+14 days):
  //      16:46 setup -> NO order; the 16:45-17:00 candle closes 26393 above the 9:45 close 26307 -> confirmed; 17:01 book above -> no
  //      order; 17:05 book back at 26307 -> WHY, MARKET long, stop 26070 on the ticket, TP1 26507. Then: the next candle closes
  //      against (no confirmation) and no retest by 18:00 -> done, no order. ----
  {
    ok(S.strategies.crt_hl.entry_mode === "retest" && S.strategies.crt_hl.retest_until_ny === "11:00" && S.strategies.crt_hl.retest_tol === 0.0005, `Alex's file: entry_mode ${S.strategies.crt_hl.entry_mode}, until ${S.strategies.crt_hl.retest_until_ny} NY, tol ${S.strategies.crt_hl.retest_tol}`);
    const RS = settings({ live_override: S.live_override, "accounts.hyperliquid.hold": S.accounts.hyperliquid.hold, "strategies.daily_trend.on": S.strategies.daily_trend.on });
    const runR = (clock) => runX(clock, "crt_hl", { settings: RS, env: { X_HL_HOST: HL3, X_DEBUG: process.env.X_DEBUG || "" } });
    const crtEv = (rows) => rows.filter((x) => x.job === "crt_hl").map((x) => x.event).join(",");
    X.equity = 43.44; X.bars[C] = shift(14); X.book[C] = [26341, 26343];
    cut(); await runR("2026-12-08 16:40"); J = since();
    ok(!!ev(J, "prep", "crt_hl")[0] && (await hlTabs()).length === 1 && !opened().length, `retest Tue 8 Dec 16:40: prep, ONE tab, no order`);
    cut(); r = await runR("2026-12-08 16:46"); J = since();
    ok(ev(J, "setup", "crt_hl")[0]?.close === 26307 && !ev(J, "why", "crt_hl").length && !opened().length && /waits for the 16:45 candle/.test(crtLine()), `16:46 setup, NO order (waits for the next candle): ${crtLine()}`);
    X.book[C] = [26390, 26392]; cut(); r = await runR("2026-12-08 17:01"); J = since();
    ok(ev(J, "confirmed", "crt_hl")[0]?.c1 === 26393 && !opened().length && !cst().trade && /waits for the retest of 26307/.test(crtLine()), `17:01 the 16:45 candle closed 26393 > 26307 -> confirmed; book 26392 above: no order: ${crtLine()}`);
    X.book[C] = [26305, 26307]; cut(); r = await runR("2026-12-08 17:05"); J = since();
    const rw = ev(J, "why", "crt_hl")[0], ro = opened()[0], rop = ev(J, "open", "crt_hl")[0];
    if (!rop) console.log("CRT-R ENTRY DEBUG", JSON.stringify(J).slice(0, 3000), r.out.slice(-4000));
    ok(!!ev(J, "retest", "crt_hl")[0] && !!rw && /^CRT 9:45 LONG XYZ100/.test(rw.why[0]) && J.indexOf(rw) < J.indexOf(rop), `17:05 retest of 26307 -> WHY first: ${rw?.why.slice(0, 2).join(" | ")}`);
    const rsz = +ro?.[1].sz, rl = +(rw?.why.find((x) => /loss at the stop/.test(x)) || "").match(/~\$([\d.]+)/)?.[1];
    ok(ro && ro[1].kind === "market" && ro[1].side === "long" && +ro[1].sl === 26070 && !ro[1].reduce, `MARKET long with the stop 26070 on the ticket: ${JSON.stringify(ro?.[1])}`);
    ok(rsz > 0 && rl <= 43.44 * 0.25 + 1e-9 && rsz * (26307 - 26070) <= 43.44 * 0.25 && rsz * 26307 / 30 <= 43.44, `size ${rsz} = $${(rsz * 26307).toFixed(2)} at 30x, loss at the stop $${rl} <= 25% of $43.44`);
    const rtp = xo().find((o) => o.reduce && !o.trigger), rsl = xo().find((o) => o.trigger);
    ok(rtp?.px === 26507 && rsl?.px === 26070 && cst().trade?.entry === 26307 && (await frontTitle()) === "youtube", `on the exchange: stop ${rsl?.px}, TP1 ${rtp?.sz} @ ${rtp?.px}; entry ${cst().trade?.entry}; YouTube in front`);
    // close the 8 Dec trade out of the way (state only), then the two no-trade days
    rmSync(join(JD, "crt-hl-state.json"), { force: true }); X.reset(); X.fills = [];
    for (const p of ctx.pages().filter((p) => p.url().includes(HL3))) await p.close();
    // Wed 9 Dec: the 16:45 candle closes 26250, back below the 26307 close -> no confirmation, done, no order
    const nc = shift(15); const c1 = nc["15m"].find((b) => b[0] === Date.parse("2026-12-09T14:45:00Z")); c1[4] = 26250; c1[3] = 26240; X.bars[C] = nc; X.book[C] = [26249, 26251];
    cut(); await runR("2026-12-09 16:40"); await runR("2026-12-09 16:46"); await runR("2026-12-09 17:01"); await runR("2026-12-09 17:05"); J = since();
    ok(/no confirmation/.test(ev(J, "done", "crt_hl")[0]?.why || "") && !!ev(J, "no_confirm", "crt_hl")[0] && !opened().length && (await hlTabs()).length === 0, `Wed 9 Dec: ${ev(J, "done", "crt_hl")[0]?.why}; no order, tab closed [${crtEv(J)}]`);
    // Thu 10 Dec: confirmed, but price never comes back to 26307 -> 18:01 done, no order
    rmSync(join(JD, "crt-hl-state.json"), { force: true }); X.bars[C] = shift(16); X.book[C] = [26341, 26343];
    cut(); await runR("2026-12-10 16:40"); await runR("2026-12-10 16:46"); X.book[C] = [26420, 26422]; await runR("2026-12-10 17:01"); await runR("2026-12-10 17:45"); await runR("2026-12-10 18:01"); J = since();
    ok(!!ev(J, "confirmed", "crt_hl")[0] && /late: no retest by 18:00/.test(ev(J, "done", "crt_hl")[0]?.why || "") && !opened().length && (await hlTabs()).length === 0, `Thu 10 Dec: ${ev(J, "done", "crt_hl")[0]?.why}; no order, tab closed [${crtEv(J)}]`);
  }
  rmSync(join(JD, "crt-hl-state.json"), { force: true }); X.reset(); X.fills = []; X.equity = eq0;
  for (const p of ctx.pages().filter((p) => p.url().includes(HL3))) await p.close(); hl3.srv.close();
  ok((await frontTitle()) === "youtube", "YouTube still in front after every CRT scenario");
  if (process.env.ONLY_CRT) { await ctx.close(); await mf.dispose(); console.log(fails.length ? `\n${fails.length} FAILED` : "\nall checks passed"); process.exit(fails.length ? 1 : 0); }
}

// ---- B. DAILY TREND, ETH, Tue 22:15 Athens (night = full size): signal -> WHY -> post-only limit on the background page -> fill -> TP/SL read back ----
scenario("trend", "2026-11-24 22:15"); X.whales[WH] = { ETH: 5e6, BTC: 2e6 }; cut();
let res = await runX("2026-11-24 22:15", "whales,daily_trend", { env: { X_DEBUG: "1" } });
let J = since();
const why = ev(J, "why", "daily_trend:ETH")[0];
ok(!!why && /LONG ETH on hyperliquid/.test(why.why[0]) && existsSync(join(XT, "hl-why-next.txt")), `WHY first: ${why ? why.why[0] : res.out.slice(-400)}`);
const placed = ev(J, "placed", "daily_trend:ETH")[0], ord = X.log.find((l) => l[0] === "order");
if (!ord) console.log("DEBUG", JSON.stringify(X.log).slice(0, 500), (await pages.hl.evaluate(() => document.body.innerText)).slice(0, 1500), res.out.slice(-6000));
ok(!!placed && ord && ord[1].kind === "limit" && ord[1].tif === "ALO" && +ord[1].px === X.book.ETH[0], `the cursor placed a post-only LIMIT at the best bid on the stand-in page: ${JSON.stringify(ord && ord[1])}`);
ok(+ord?.[1].tp > +ord?.[1].px && +ord?.[1].sl < +ord?.[1].px, `TP ${ord?.[1].tp} and SL ${ord?.[1].sl} on the same ticket`);
ok(!!ev(J, "filled", "daily_trend:ETH")[0] && !!ev(J, "protected", "daily_trend:ETH")[0] && !!ev(J, "open", "daily_trend:ETH")[0], `read back from the info API: ${["filled", "protected", "open"].map((e) => e + ":" + !!ev(J, e, "daily_trend:ETH")[0]).join(" ")}`);
ok((await hidden("hl")) === "hidden" && (await frontTitle()) === "youtube", "the whole order happened in a BACKGROUND tab; YouTube stayed in front");
const st = JSON.parse(readFileSync(join(JD, "x-state.json"), "utf8"));
ok(st.open["daily_trend:ETH"]?.mode === "live", "state remembers the trade X opened (resume, and never touch anything else)");
ok(ev(J, "skip").length === 0 || true, `BTC/SOL: ${since().filter((r) => r.job === "daily_trend:BTC" || r.job === "daily_trend:SOL").map((r) => r.event).join(",") || "no pullback, nothing"}`);

if (process.env.STOP_AFTER_B) process.exit(1);
// ---- C. the flip: daily side turns short -> X closes ITS position through the page's Market close ----
const dn = JSON.parse(JSON.stringify(X.bars.ETH)); for (const b of dn["1d"].slice(-1)) { b[4] = b[4] * 0.8; b[3] = b[4] * 0.99; } X.bars.ETH = dn; cut();
res = await runX("2026-11-24 22:15", "daily_trend", { env: { X_DEBUG: process.env.X_DEBUG || "" } }); J = since();
ok(!!ev(J, "closed", "daily_trend:ETH")[0] && !!ev(J, "exit", "daily_trend:ETH")[0] && !X.pos.ETH, `flip -> closed on the page and journaled: ${JSON.stringify(ev(J, "exit", "daily_trend:ETH")[0] || res.out.slice(-300))}`);

if (process.env.STOP_AFTER_C) { console.log(res.out.slice(-5000)); process.exit(1); }
// ---- C2. HL SCALP (24/7, leverage): Tue 22:15, a valid 5m dip on ETH -> WHY -> re-check after the wait -> 5x on the page -> post-only
//      LIMIT with TP/SL -> fill -> TP/SL read back; then its TP fills on the exchange (fills read back); then a second scalp held past
//      max_hold_min is closed at market through the page; then the -6% day floor stops the rule with nothing sent ----
{
  const scalpS = (patch = {}) => settings({ live_override: ["daily_trend:ETH", "orb_btc:kraken", "hl_scalp"], "strategies.hl_scalp.on": true, ...patch }); // off in Alex's file while whale_copy runs
  const SS = scalpS(); X.reset(); X.fills = []; rmSync(join(JD, "x-state.json"), { force: true });
  scenario("scalp", "2026-11-24 22:15"); X.whales[WH] = { ETH: 5e6 }; cut();
  res = await runX("2026-11-24 22:15", "whales,hl_scalp", { settings: SS, env: { X_DEBUG: process.env.X_DEBUG || "" } }); J = since();
  const w = ev(J, "why", "hl_scalp")[0], g = ev(J, "gate", "hl_scalp")[0], o = X.log.find((l) => l[0] === "order");
  if (!o || process.env.X_DEBUG) console.log("SCALP DEBUG", JSON.stringify(J.filter((r) => r.job === "hl_scalp")).slice(0, 2500), res.out.slice(-3000));
  ok(!!w && /^LONG ETH on hyperliquid/.test(w.why[0]) && w.why.some((x) => /1 trend: 1h close .* 4h close/.test(x)) && w.why.some((x) => /round trip/.test(x)), `scalp WHY first, with the 1h+4h trend and the 3x-cost line: ${w ? w.why.slice(0, 2).join(" | ") : res.out.slice(-600)}`);
  ok(!!g && /x the .* round trip/.test(g.why) && J.indexOf(g) > J.indexOf(w), `price re-checked AFTER the WHY wait (late / stop / cost): ${g?.why}`);
  ok(!!o && o[1].kind === "limit" && o[1].tif === "ALO" && +o[1].px === X.book.ETH[0] && +o[1].tp > +o[1].px && +o[1].sl < +o[1].px, `post-only LIMIT at the best bid with TP and SL on the same ticket: ${JSON.stringify(o && o[1])}`);
  { const SJ = JSON.parse(readFileSync(SS, "utf8")), lv = Math.min(SJ.strategies.hl_scalp.leverage, SJ.all.leverage_cap, 25); // Alex 24 Nov ~11:30: 20x on Hyperliquid (was 5x)
    ok((await pages.hl.evaluate(() => document.getElementById("lev").textContent)) === `${lv}x` && ev(J, "placed", "hl_scalp")[0]?.lev === lv, `leverage set to ${lv}x on the page before the order (the settings cap): page ${await pages.hl.evaluate(() => document.getElementById("lev").textContent)}`); }
  const pl = g?.plan || {}; ok(pl.risk_usd > 0 && pl.risk_usd <= X.equity * 0.015 + 1e-6 && pl.notional <= X.equity * 3 + 1e-6, `risk $${pl.risk_usd} <= 1.5% of $${X.equity}, notional $${pl.notional} <= 3x equity`);
  ok(["filled", "protected", "open"].every((e) => ev(J, e, "hl_scalp")[0]), `fill and TP/SL read back from the info API: ${["filled", "protected", "open"].map((e) => e + ":" + !!ev(J, e, "hl_scalp")[0]).join(" ")}`);
  const so = JSON.parse(readFileSync(join(JD, "x-state.json"), "utf8")).open.hl_scalp;
  ok(so?.mode === "live" && so.coin === "ETH" && X.pos.ETH > 0, `one live scalp in X's state: ${JSON.stringify(so && { coin: so.coin, e: so.e, tgt: so.tgt, stop: so.stop })}`);
  ok((await hidden("hl")) === "hidden" && (await frontTitle()) === "youtube", "the scalp happened in a BACKGROUND tab; YouTube stayed in front");
  // one position at a time: the next round with another fresh dip does not open a second one
  scenario("scalp", "2026-11-24 22:20"); cut(); const nOrd = X.log.filter((l) => l[0] === "order").length;
  res = await runX("2026-11-24 22:20", "whales,hl_scalp", { settings: SS }); J = since();
  ok(X.log.filter((l) => l[0] === "order").length === nOrd && !ev(J, "why", "hl_scalp").length, "one position at a time: no second scalp while one is open");
  // its TP fills on the exchange: X reads the fills back, journals a TARGET exit with the exchange's own PnL
  X.pos.ETH = 0; for (const q of X.orders) if (q.coin === "ETH" && q.state === "open") q.state = "filled";
  X.fills = [{ coin: "ETH", px: String(so.tgt), sz: String(so.size), dir: "Close Long", closedPnl: "4.20", fee: "0.10", time: Date.parse("2026-11-24T20:16:00Z") }]; cut();
  res = await runX("2026-11-24 22:21", "hl_scalp", { settings: SS }); J = since();
  const xt = ev(J, "exit", "hl_scalp")[0];
  ok(xt && xt.kind === "target" && Math.abs(xt.usd - 4.1) < 1e-6, `TP hit on the exchange -> exit read back from the fills: ${JSON.stringify(xt || res.out.slice(-400))}`);
  // a second scalp, held past max_hold_min -> closed at market through the page's own Market close
  X.reset(); X.fills = []; scenario("scalp", "2026-11-24 19:00"); cut();
  res = await runX("2026-11-24 19:00", "whales,hl_scalp", { settings: SS }); J = since();
  ok(!!ev(J, "open", "hl_scalp")[0] && X.pos.ETH > 0, "second scalp open");
  const hold = JSON.parse(readFileSync(SS, "utf8")).strategies.hl_scalp.max_hold_min;
  const m2 = 19 * 60 + hold + 5, c2 = `2026-11-24 ${String(Math.floor(m2 / 60)).padStart(2, "0")}:${String(m2 % 60).padStart(2, "0")}`; // same Athens day
  cut(); res = await runX(c2, "hl_scalp", { settings: SS }); J = since();
  const x2 = ev(J, "exit", "hl_scalp")[0];
  ok(!!ev(J, "closed", "hl_scalp")[0] && x2?.kind === "time" && !X.pos.ETH, `held past ${hold} min -> closed at market through the page at ${c2}: ${JSON.stringify(x2 || res.out.slice(-400))}`);
  // 24/7: Saturday 10:00 (outside every schedule window) still trades this rule
  X.reset(); scenario("scalp", "2026-11-28 10:00"); cut();
  res = await runX("2026-11-28 10:00", "whales,hl_scalp", { settings: SS }); J = since();
  ok(!!ev(J, "open", "hl_scalp")[0] && !ev(J, "refused", "hl_scalp").length, `24/7: Saturday 10:00 Athens still scalps (his order overrides the schedule for this rule only): ${ev(J, "open", "hl_scalp").length ? "open" : JSON.stringify(J.filter((r) => r.job === "hl_scalp").map((r) => r.event + ":" + (r.reason || r.why || "")))}`);
  X.pos.ETH = 0; X.fills = [{ coin: "ETH", px: "1", sz: "1", dir: "Close Long", closedPnl: String(-X.equity * 0.061), fee: "0", time: Date.parse("2026-11-28T08:01:00Z") }];
  cut(); await runX("2026-11-28 10:02", "hl_scalp", { settings: SS }); J = since(); const Jstop = J;
  ok(ev(J, "exit", "hl_scalp")[0]?.kind === "stop", "a stop read back from the fills");
  // day floor: the rule lost 6.1% of the day's equity -> stopped for the day, nothing sent, even with a fresh dip
  X.reset(); X.fills = []; scenario("scalp", "2026-11-28 10:15"); cut(); const before = X.log.length;
  await runX("2026-11-28 10:15", "whales,hl_scalp", { settings: SS }); J = since();
  const fl = ev(Jstop, "day_floor", "hl_scalp")[0] || ev(J, "day_floor", "hl_scalp")[0];
  ok(!!fl && X.log.length === before && !ev(J, "why", "hl_scalp").length && !ev(J, "open", "hl_scalp").length, `day down 6%+ -> this rule stops for the day, logged once, nothing sent on the next fresh dip: ${fl?.reason}`);
  scenario("scalp", "2026-11-29 10:15"); cut(); await runX("2026-11-29 10:15", "whales,hl_scalp", { settings: SS }); J = since();
  ok(!!ev(J, "day_start", "hl_scalp")[0] && !!ev(J, "open", "hl_scalp")[0], "the next Athens day it trades again");
  X.reset(); X.fills = []; rmSync(join(JD, "x-state.json"), { force: true });
  ok((await frontTitle()) === "youtube", "YouTube still in front after every scalp scenario");
}

// ---- W. WHALE COPY (Alex 24 Nov 13:05: "Copy trade all 7 of them ... whoever moves first ... full leverage"; stop 2% or 80% to
//      liquidation; TPs +15/+50/+100% ROE, 1/3 each): baseline ignores what they hold -> a new BTC open -> WHY (short wait) -> 40x on the
//      page -> market with the stop only -> fill -> stop + liquidation read back -> 3 reduce-only TPs on the exchange -> TP1 fills ->
//      a second whale's open is skipped (one at a time) -> the whale cuts 55% -> closed through the page; then a flip, a stop, a
//      missing stop (flattened + halted), DOGE / an unlisted coin skipped, and the ONE Hyperliquid tab opened in the background ----
{
  const W1 = "0x00000000000000000000000000000000000000b1", W2 = "0x00000000000000000000000000000000000000b2";
  const wcS = (patch = {}) => settings({ live_override: ["daily_trend:ETH", "orb_btc:kraken", "whale_copy"], "strategies.whale_copy.on": true,
    "strategies.whale_copy.wallets": [{ a: W1, name: "sim S#1" }, { a: W2, name: "sim S#2" }], ...patch });
  const WS = wcS(); const wst = () => (existsSync(join(JD, "whale-copy-state.json")) ? JSON.parse(readFileSync(join(JD, "whale-copy-state.json"), "utf8")) : {});
  const statusLine = () => (readFileSync(join(XT, "x-status.txt"), "utf8").split("\n").find((l) => / whale-copy: /.test(l)) || "");
  X.reset(); X.fills = []; X.liq = {}; rmSync(join(JD, "x-state.json"), { force: true }); rmSync(join(JD, "whale-copy-state.json"), { force: true });
  const eq0 = X.equity; X.equity = 43.44; X.book.BTC = [60000, 60001]; X.book.ETH = [3000, 3000.5]; X.wsz = { [W1]: { ETH: 3 }, [W2]: {} };
  const runW = (clock, extra = {}) => runX(clock, "whale_copy", { settings: WS, ...extra });
  cut(); res = await runW("2026-11-24 13:10"); J = since();
  ok(!!ev(J, "baseline", "whale_copy")[0] && !X.log.length && /baseline taken/.test(statusLine()), `baseline: the ETH long W1 already holds is never copied: ${statusLine() || res.out.slice(-400)}`);
  // W1 adds to ETH (not new), opens DOGE (never), W2 opens BTC long -> copied
  X.wsz[W1] = { ETH: 5, DOGE: 1000 }; X.wsz[W2] = { BTC: 2 }; X.liq.BTC = 59000; cut();
  res = await runW("2026-11-24 13:11", { env: { X_DEBUG: process.env.X_DEBUG || "" } }); J = since();
  const ww = ev(J, "why", "whale_copy")[0], wo = X.log.find((l) => l[0] === "order"), wopen = ev(J, "open", "whale_copy")[0];
  if (!wopen) console.log("WHALE DEBUG", JSON.stringify(J).slice(0, 3000), res.out.slice(-3000));
  ok(/never traded/.test(ev(J, "skip", "whale_copy").find((r) => r.coin === "DOGE")?.reason || "") && !ev(J, "whale_open", "whale_copy").some((r) => r.coin === "ETH"), "DOGE skipped (standing rule); W1 adding to its ETH is not a new open");
  ok(!!ww && /^COPY LONG BTC/.test(ww.why[0]) && J.indexOf(ww) < J.indexOf(wopen), `WHY first (2 s here, 5 s live): ${ww ? ww.why.join(" | ").slice(0, 300) : ""}`);
  ok((await pages.hl.evaluate(() => document.getElementById("lev").textContent)) === "40x" && wopen?.lev === 40, `leverage set to BTC's max 40x (read from meta) on the page: ${await pages.hl.evaluate(() => document.getElementById("lev").textContent)}`);
  const N = +wo?.[1].sz * 60001;
  ok(wo && wo[1].kind === "market" && wo[1].side === "long" && !wo[1].tp && +wo[1].sl < 60000 && +wo[1].sl > 59000 && !wo[1].reduce, `MARKET long with the stop only on the ticket (no TP): ${JSON.stringify(wo && wo[1])}`);
  ok(N > 43.44 * 40 * 0.89 && N <= 43.44 * 40 * 0.9 + 1, `whole free margin at 40x: $${N.toFixed(2)} of $${(43.44 * 40).toFixed(2)} max`);
  const dl = (43.44 - N * 0.00045) / N - 1 / 80, slx = +wo?.[1].sl;
  ok(Math.abs((60001 - slx) / 60001 - 0.8 * dl) < 0.0002 && 0.8 * dl < 0.02, `stop at 80% of the way to liquidation (${(dl * 100).toFixed(2)}% away), not 2%: ${(100 * (60001 - slx) / 60001).toFixed(2)}%`);
  const tpo = X.orders.filter((o) => o.coin === "BTC" && o.reduce && !o.trigger && o.state === "open").sort((a, b) => a.px - b.px);
  const tpw = [0.15, 0.5, 1.0].map((r) => +(60001 * (1 + r / 40)).toPrecision(5));
  ok(tpo.length === 3 && tpo.every((o, i) => Math.abs(o.px - tpw[i]) < 1e-6) && Math.abs(tpo.reduce((a, o) => a + o.sz, 0) - X.pos.BTC) < 1e-9 && tpo.every((o) => o.side === "A"), `3 reduce-only take profits on the exchange at +15/+50/+100% ROE: ${tpo.map((o) => o.px + "x" + o.sz).join(", ")} (want ${tpw.join(", ")})`);
  ok(!!ev(J, "protected", "whale_copy")[0]?.sl && ev(J, "protected", "whale_copy")[0].liq === 59000 && X.orders.some((o) => o.coin === "BTC" && o.trigger && o.kind === "sl" && o.state === "open"), `stop and liquidation read back: ${JSON.stringify(ev(J, "protected", "whale_copy")[0])}`);
  ok(wst().open?.coin === "BTC" && (await hidden("hl")) === "hidden" && (await frontTitle()) === "youtube", "copy remembered in its own state; the order happened in the BACKGROUND tab, YouTube in front");
  // TP1 fills; meanwhile W1 opens SOL -> skipped (one at a time)
  X.fill(tpo[0]); X.wsz[W1].SOL = 10; X.book.SOL = [150, 150.02]; cut(); const nOrd = X.log.filter((l) => l[0] === "order").length;
  res = await runW("2026-11-24 13:12"); J = since();
  ok(!!ev(J, "tp_hit", "whale_copy")[0] && /one copied position/.test(ev(J, "skip", "whale_copy").find((r) => r.coin === "SOL")?.reason || "") && X.log.filter((l) => l[0] === "order").length === nOrd, `TP1 hit read back (left ${ev(J, "tp_hit", "whale_copy")[0]?.left}); W1's SOL open skipped: one copy at a time`);
  ok(/BTC long copied from sim S#2/.test(statusLine()), `status: ${statusLine()}`);
  // W2 cuts BTC 2 -> 0.9 (-55%) -> the rest closed through the page, the TPs left are cancelled
  X.wsz[W2].BTC = 0.9; X.fills = [{ coin: "BTC", px: String(tpo[0].px), sz: String(tpo[0].sz), dir: "Close Long", closedPnl: "1.20", fee: "0.02", time: Date.parse("2026-11-24T11:11:30Z") }, { coin: "BTC", px: "60100", sz: "0.0174", dir: "Close Long", closedPnl: "1.72", fee: "0.47", time: Date.parse("2026-11-24T11:13:05Z") }];
  cut(); res = await runW("2026-11-24 13:13"); J = since(); const wx = ev(J, "exit", "whale_copy")[0];
  ok(!!ev(J, "closed", "whale_copy")[0] && wx?.kind === "whale" && /cut it to 45%/.test(wx.why) && !X.pos.BTC && !X.orders.some((o) => o.coin === "BTC" && o.state === "open") && Math.abs(wx.usd - 2.43) < 1e-6 && !wst().open, `whale cut 55% -> closed at market through the page, no order left: ${JSON.stringify(wx || res.out.slice(-400))}`);
  // W2 flips BTC short -> copied short (stop above, TPs below); then W2 closes -> we close
  X.fills = []; X.liq = {}; X.wsz[W2].BTC = -1.5; cut(); res = await runW("2026-11-24 13:14"); J = since();
  const fo = [...X.log].reverse().find((l) => l[0] === "order" && !l[1].reduce);
  ok(fo?.[1].side === "short" && +fo[1].sl > 60000 && X.pos.BTC < 0 && X.orders.filter((o) => o.coin === "BTC" && o.reduce && !o.trigger && o.state === "open" && o.px < 60000 && o.side === "B").length === 3, `flip -> SHORT copied, stop ${fo?.[1].sl} above, 3 TPs below`);
  delete X.wsz[W2].BTC; cut(); res = await runW("2026-11-24 13:15"); J = since();
  ok(ev(J, "exit", "whale_copy")[0]?.why === "the whale closed it" && !X.pos.BTC, "whale closed -> ours closed");
  // the stop fills on the exchange: W1 flips ETH short -> copied; the position vanishes with a close at the stop
  X.wsz[W1].ETH = -4; cut(); res = await runW("2026-11-24 13:16"); J = since(); const eo = wst().open;
  ok(eo?.coin === "ETH" && eo.lev === 25 && eo.side === -1, `ETH flip copied at ETH's max 25x: ${JSON.stringify(eo && { e: eo.entry, sl: eo.sl, lev: eo.lev })}`);
  X.pos.ETH = 0; for (const o of X.orders) if (o.coin === "ETH" && o.state === "open") o.state = "canceled";
  X.fills = [{ coin: "ETH", px: String(eo?.sl), sz: String(eo?.size), dir: "Close Short", closedPnl: "-14.00", fee: "0.30", time: Date.parse("2026-11-24T11:17:00Z") }];
  cut(); res = await runW("2026-11-24 13:17"); J = since();
  ok(ev(J, "exit", "whale_copy")[0]?.kind === "stop" && Math.abs(ev(J, "exit", "whale_copy")[0].usd + 14.3) < 1e-6 && !wst().open, `stop hit on the exchange -> exit read back from the fills: ${JSON.stringify(ev(J, "exit", "whale_copy")[0])}`);
  // an unlisted coin is skipped; the stop missing after a fill -> flattened and halted, nothing after it
  X.fills = []; X.wsz[W2] = { FAKECOIN: 100 }; cut(); res = await runW("2026-11-24 13:18"); J = since();
  ok(/main perp list/.test(ev(J, "skip", "whale_copy").find((r) => r.coin === "FAKECOIN")?.reason || ""), "a coin not on Hyperliquid's main list is skipped");
  X.dropTpsl = true; X.wsz[W2] = { FAKECOIN: 100, BTC: 3 }; cut(); res = await runW("2026-11-24 13:19"); J = since(); X.dropTpsl = false;
  ok(!!ev(J, "flattened", "whale_copy")[0] && !X.pos.BTC && wst().halted && !ev(J, "open", "whale_copy").length, `stop not on the exchange after the fill -> flattened and HALTED: ${wst().halted}`);
  X.wsz[W1].BTC = 1; cut(); const nO = X.log.filter((l) => l[0] === "order").length; res = await runW("2026-11-24 13:20"); J = since();
  ok(X.log.filter((l) => l[0] === "order").length === nO && /HALTED/.test(statusLine()), `halted: nothing more is sent: ${statusLine()}`);
  // the ONE tab: a Hyperliquid host with no tab open -> ONE background tab opened; the next run (and a restart without state) reuses it
  const hl2 = await serve(X), HL2 = `127.0.0.1:${hl2.port}`; rmSync(join(JD, "whale-copy-state.json"), { force: true });
  const nTabs = ((await cmd({ type: "tabs" })).result?.tabs || []).length;
  cut(); res = await runW("2026-11-24 13:21", { env: { X_HL_HOST: HL2 } }); J = since();
  const t2 = ((await cmd({ type: "tabs" })).result?.tabs || []); const mine = t2.filter((t) => (t.url || "").includes(HL2));
  ok(mine.length === 1 && !mine[0].active && t2.length === nTabs + 1 && ev(J, "tab_open", "whale_copy")[0]?.hl_tabs === 1 && (await frontTitle()) === "youtube", `no Hyperliquid tab -> exactly ONE opened in the background (tabs ${nTabs} -> ${t2.length}), YouTube in front: ${JSON.stringify(ev(J, "tab_open", "whale_copy")[0] || res.out.slice(-300))}`);
  await runW("2026-11-24 13:22", { env: { X_HL_HOST: HL2 } }); rmSync(join(JD, "whale-copy-state.json"), { force: true }); await runW("2026-11-24 13:23", { env: { X_HL_HOST: HL2 } });
  const t3 = ((await cmd({ type: "tabs" })).result?.tabs || []);
  ok(t3.filter((t) => (t.url || "").includes(HL2)).length === 1 && t3.length === t2.length, `two more runs (one without its state, like a restart): still ONE Hyperliquid tab, ${t3.length} tabs`);
  const p2 = ctx.pages().find((p) => p.url().includes(HL2)); if (p2) await p2.close(); hl2.srv.close();
  X.reset(); X.fills = []; X.wsz = {}; X.liq = {}; X.equity = eq0; rmSync(join(JD, "whale-copy-state.json"), { force: true }); rmSync(join(JD, "x-state.json"), { force: true });
  ok((await frontTitle()) === "youtube", "YouTube still in front after every whale copy scenario");
}
// ---- D. ORB 16:36: Kraken (live override) through the GENERIC cursor (served page agent), Hyperliquid paper ----
// the Kraken tab runs the build-857 extension as on Alex's Mac (its old content script is still there) + page agent v21
for (let i = 0; i < 60 && !(await pages.kr.evaluate(() => typeof window.__scxRun === "function")); i++) await sleep(250);
ok(await pages.kr.evaluate(() => typeof window.__scxRun === "function" && window.__scxV >= 21), "the served page agent v21 put the generic cursor on the Kraken tab (no new extension build)");
ok(await pages.kr.evaluate(() => { const r = document.getElementById("sc-autopilot-root")?.shadowRoot; const b = r && r.querySelector(".bar"); return !b || getComputedStyle(b).display === "none"; }),
  "the old Kraken-only bar (Supercomputer X ▶ Net profit … esc stops) is gone from the Kraken page");
scenario("orb", "2026-11-24 16:36"); X.whales[WH] = { BTC: 3e6 }; cut();
res = await runX("2026-11-24 16:36", "kraken_read,whales,orb", { env: { X_DEBUG: process.env.X_DEBUG || "" } }); J = since();
const kfile = join(XT, "kraken-account.json");
ok(existsSync(kfile) && JSON.parse(readFileSync(kfile, "utf8")).equity === 5000 && JSON.parse(readFileSync(kfile, "utf8")).available === 4950, `Kraken account read off the page by its captions (background tab): ${existsSync(kfile) ? readFileSync(kfile, "utf8").slice(0, 160) : res.out.slice(-600)}`);
const kw = ev(J, "why", "orb_btc:kraken")[0]; const risk = +(kw?.why?.[1] || "").match(/risk \$([\d.]+)/)?.[1];
ok(!!kw && risk > 0 && risk <= 25 * 0.5 + 1e-9, `WHY first, Kraken risk $${risk} <= $25 x 0.5 (15:00-19:00 is half size): ${kw ? kw.why[0] : res.out.slice(-600)}`);
const kp = ev(J, "placed", "orb_btc:kraken")[0], placedK = await pages.kr.evaluate(() => window.__fake.placed);
if (!kp) console.log("DEBUG KRAKEN", res.out.slice(-5000));
ok(!!kp && placedK.length === 1 && placedK[0].type === "limit" && placedK[0].px === 60620 && placedK[0].side === "buy" && placedK[0].tpsl && Math.abs(placedK[0].qty - kp.size) < 1e-9,
  `the generic cursor filled the ticket by its words and confirmed it: LIMIT at the best bid 60620 with TP/SL: ${JSON.stringify(placedK[0])}`);
ok(Math.abs(placedK[0]?.tp - +kp?.tp) < 1e-9 && Math.abs(placedK[0]?.sl - +kp?.sl) < 1e-9 && placedK[0].sl < 60620 && placedK[0].tp > 60620, `TP ${placedK[0]?.tp} and SL ${placedK[0]?.sl} on the same ticket`);
ok(["filled", "protected", "open"].every((e) => ev(J, e, "orb_btc:kraken")[0]), `read back off the page: ${["filled", "protected", "open"].map((e) => e + ":" + !!ev(J, e, "orb_btc:kraken")[0]).join(" ")} ${JSON.stringify(ev(J, "not_placed", "orb_btc:kraken")[0] || "")}`);
ok((await pages.kr.evaluate(() => window.__fake.positions.length)) === 1 && (await pages.kr.evaluate(() => window.__fake.openOrders.filter((o) => o.reduceOnly).length)) === 2, "the stand-in holds one BTC long with its TP and SL resting");
ok((await hidden("kr")) === "hidden" && (await frontTitle()) === "youtube", "the whole Kraken order happened in a BACKGROUND tab; YouTube stayed in front");
ok(!!ev(J, "paper_open", "orb_btc:hyperliquid")[0], "Hyperliquid ORB is a PAPER rule: journaled as paper, no cursor");
// 18:30: out at the time stop through the position row's own Close and its confirmation
cut(); res = await runX("2026-11-24 18:31", "orb"); J = since();
ok(!!ev(J, "closed", "orb_btc:kraken")[0] && !!ev(J, "exit", "orb_btc:kraken")[0] && (await pages.kr.evaluate(() => window.__fake.positions.length)) === 0, `18:30: Kraken closed through the row's Close + confirm: ${JSON.stringify(ev(J, "exit", "orb_btc:kraken")[0] || res.out.slice(-500))}`);
// Kraken refusals on the page itself (each a fresh page and a fresh day)
const krRun = async (q, day, patch) => { await pages.kr.goto(KR(q)); await front.bringToFront(); await sleep(2500); rmSync(join(JD, "x-state.json"), { force: true }); scenario("orb", `${day} 16:36`); X.whales[WH] = { BTC: 3e6 }; cut();
  const r = await runX(`${day} 16:36`, "kraken_read,whales,orb", patch ? { settings: settings(patch) } : {}); return { r, J: since(), placed: await pages.kr.evaluate(() => window.__fake.placed), fk: await pages.kr.evaluate(() => ({ events: window.__fake.events, cancels: window.__fake.cancels, pos: window.__fake.positions.length })) }; };
let K = await krRun("equity=5000&available=4950&dialogBase=ETH", "2026-12-01");
ok(!K.placed.length && K.fk.events.includes("confirm-cancelled") && /does not name this order/.test(ev(K.J, "not_placed", "orb_btc:kraken")[0]?.why || ""), `a confirmation naming another market is CANCELLED, nothing placed: ${ev(K.J, "not_placed", "orb_btc:kraken")[0]?.why?.slice(0, 120)}`);
K = await krRun("equity=5000&available=4950&staleLoss=1", "2026-12-02");
if (process.env.X_DEBUG2) console.log("STALE", JSON.stringify(K.J.filter((r) => r.job === "orb_btc:kraken").map((r) => [r.event, r.why || r.reason || r.ticket])).slice(0, 1500), K.r.out.slice(-1500));
ok(!K.placed.length && /page estimates/.test(ev(K.J, "not_placed", "orb_btc:kraken")[0]?.why || ""), `the page's own loss at the stop disagrees with ours -> not submitted: ${ev(K.J, "not_placed", "orb_btc:kraken")[0]?.why?.slice(0, 140)}`);
K = await krRun("equity=5000&available=4950&nofill=1", "2026-12-03");
ok(K.placed.length === 1 && K.fk.cancels.length === 1 && K.fk.pos === 0 && ev(K.J, "missed", "orb_btc:kraken")[0], `a limit the market never trades through is cancelled by its own row's Cancel after limit_wait_s, never chased: ${JSON.stringify(ev(K.J, "missed", "orb_btc:kraken")[0]?.reason)}`);
K = await krRun("equity=5000&available=4950", "2026-12-04", { "accounts.kraken.max_risk_per_trade_usd": 4 });
{ const w = ev(K.J, "why", "orb_btc:kraken")[0]; const rk = +(w?.why?.[1] || "").match(/risk \$([\d.]+)/)?.[1]; ok(rk > 0 && rk <= 4 * 0.5 + 1e-9 && Math.abs(K.placed[0]?.qty * Math.abs(60620 - K.placed[0]?.sl) - rk) <= rk * 0.25 + 0.05, `the max-risk setting sizes the order typed on the page: $${rk} <= $4 x 0.5, typed ${K.placed[0]?.qty} BTC`); }
await pages.kr.goto(KR("equity=5000&available=4950")); await sleep(1500);
ok((await frontTitle()) === "youtube", "YouTube still in front after every Kraken scenario");

// ---- E. Nasdaq first 5m bar on TradingView paper, 16:36 (09:36 NY) ----
scenario("orb", "2026-11-24 16:36"); cut(); res = await runX("2026-11-24 16:36", "mnq"); J = since();
const pt = ev(J, "papertrade", "mnq_first5:tvpaper")[0];
if (!pt) console.log("MNQ", JSON.stringify(J).slice(0, 1500), res.out.slice(-2500));
ok(pt && pt.rc === 0 && X.tv.pos.length === 1 && Math.abs(X.tv.pos[0].units - 4) < 0.25, `TradingView paper order through papertrade.py: rc ${pt?.rc}, ${JSON.stringify(X.tv.pos)} ${pt ? "" : res.out.slice(-400)}`);
ok(!!ev(J, "open", "mnq_first5:tvpaper")[0] && (await frontTitle()) === "youtube", "MNQ open journaled; YouTube still in front");
cut(); res = await runX("2026-11-24 23:01", "mnq"); J = since();
ok(X.tv.pos.length === 0 && !!ev(J, "exit", "mnq_first5:tvpaper")[0], `23:00: out through the row's Close: ${JSON.stringify(ev(J, "exit", "mnq_first5:tvpaper")[0] || res.out.slice(-300))}`);

// ---- F. refusals ----
// stale read: kraken-account.json 10 minutes old, no reader job (state cleared: every refusal starts from nothing open)
rmSync(join(JD, "x-state.json"), { force: true }); scenario("orb", "2026-11-25 16:36"); const kj = JSON.parse(readFileSync(kfile, "utf8")); kj.ts -= 600; writeFileSync(kfile, JSON.stringify(kj)); X.reset(); cut();
await runX("2026-11-25 16:36", "whales,orb"); J = since();
ok(/live read is \d+ s old/.test(ev(J, "refused", "orb_btc:kraken")[0]?.reason || ""), `stale read refused: ${ev(J, "refused", "orb_btc:kraken")[0]?.reason}`);
// fees: a 16:30 bar a few dollars tall with min_stop ~0
scenario("orbtiny", "2026-11-26 16:36"); rmSync(join(JD, "x-state.json"), { force: true }); cut();
await runX("2026-11-26 16:36", "whales,orb", { settings: settings({ "strategies.orb_btc.min_stop": 0.000001 }) }); J = since();
{ const f = ev(J, "refused", "orb_btc:hyperliquid")[0]; ok(f && f.plan?.fee_share > 0.2 && /fees eat|net R at target/.test(f.reason), `fees > 20% of the target refused (fees ${Math.round((f?.plan?.fee_share || 0) * 100)}% of it): ${f?.reason}`); }
// death line: the Kraken page shows $4,840
await pages.kr.goto(KR("equity=4840&available=4800")); await front.bringToFront(); await sleep(2500);
scenario("orb", "2026-11-27 16:36"); rmSync(join(JD, "x-state.json"), { force: true }); cut();
await runX("2026-11-27 16:36", "kraken_read,whales,orb"); J = since();
ok(/death line/.test(ev(J, "refused", "orb_btc:kraken")[0]?.reason || ""), `death line refused: ${ev(J, "refused", "orb_btc:kraken")[0]?.reason}`);
// day stop: Nasdaq already -$460 today
appendFileSync(join(JD, "x-journal.jsonl"), JSON.stringify({ t: 0, athens: "2026-11-30 16:00:00", job: "mnq_first5:tvpaper", event: "exit", venue: "tvpaper", mode: "live", R: -3, usd: -460 }) + "\n");
scenario("mnq", "2026-11-30 16:36"); X.tv.pos = []; cut();
await runX("2026-11-30 16:36", "mnq"); J = since();
ok(/room \$-?[\d.]+|day/.test(ev(J, "refused", "mnq_first5:tvpaper")[0]?.reason || "") && X.tv.pos.length === 0, `day stop refused: ${ev(J, "refused", "mnq_first5:tvpaper")[0]?.reason}`);
// outside the schedule: the same ETH pullback at 10:00
scenario("trend", "2026-11-24 10:00"); X.whales[WH] = { ETH: 5e6 }; X.reset(); rmSync(join(JD, "x-state.json"), { force: true }); cut();
await runX("2026-11-24 10:00", "whales,daily_trend"); J = since();
ok(/outside Alex's schedule/.test(ev(J, "refused", "daily_trend:ETH")[0]?.reason || "") && !X.log.length, `outside the schedule refused, nothing sent: ${ev(J, "refused", "daily_trend:ETH")[0]?.reason}`);
// whale veto: proven whales -$5M on ETH against a long
scenario("trend", "2026-11-24 22:15"); X.whales[WH] = { ETH: -5e6 }; cut();
await runX("2026-11-24 22:15", "whales,daily_trend"); J = since();
ok(/whale veto/.test(ev(J, "refused", "daily_trend:ETH")[0]?.reason || "") && !X.log.length, `whale veto: ${ev(J, "refused", "daily_trend:ETH")[0]?.reason}`);
// hl-stop during the WHY wait
scenario("trend", "2026-11-25 22:15"); X.whales[WH] = { ETH: 5e6 }; cut();
await runX("2026-11-25 22:15", "whales,daily_trend", { env: { X_WHY_DELAY: "6" }, during: () => { const t = setInterval(() => { if (existsSync(join(XT, "hl-why-next.txt")) && journal().slice(mark).some((r) => r.event === "why")) { writeFileSync(join(XT, "hl-stop"), ""); clearInterval(t); } }, 200); } });
J = since(); rmSync(join(XT, "hl-stop"), { force: true });
ok(!!ev(J, "stopped", "daily_trend:ETH")[0] && !X.log.some((l) => l[0] === "order"), `hl-stop during the WHY: ${ev(J, "stopped", "daily_trend:ETH")[0]?.reason}`);
// never touch a position X did not open: ETH already open on the account (not in X's state)
X.pos.ETH = 0.5; scenario("trend", "2026-11-26 22:15"); cut();
await runX("2026-11-26 22:15", "whales,daily_trend"); J = since();
ok(/did not open/.test(ev(J, "skip", "daily_trend:ETH")[0]?.reason || "") && X.pos.ETH === 0.5 && !X.log.some((l) => l[0] === "order"), `foreign ETH position left alone: ${ev(J, "skip", "daily_trend:ETH")[0]?.reason}`);
X.pos.ETH = 0;
// TP/SL missing after the fill -> flattened and halted
X.dropTpsl = true; scenario("trend", "2026-11-27 22:15"); rmSync(join(JD, "x-state.json"), { force: true }); cut();
await runX("2026-11-27 22:15", "whales,daily_trend"); J = since(); X.dropTpsl = false;
ok(!!ev(J, "flattened", "daily_trend:ETH")[0] && !X.pos.ETH, `no TP/SL on the exchange after the fill -> flattened: ${JSON.stringify(ev(J, "not_placed", "daily_trend:ETH")[0]?.why)}`);
ok(!ev(J, "open", "daily_trend:ETH").length, "...and never journaled as open");
// quiet: nothing in the whole run fronted a tab
ok((await frontTitle()) === "youtube" && ["hl", "tv", "kr"].every(Boolean), "quiet: after every scenario YouTube is still the tab in front");

// ---- G. dry on the REAL line address never presses (checked without sending anything: the line URL is unreachable) ----
const dryReal = execFileSync("python3", ["-c", "import sys,os; sys.path.insert(0, sys.argv[1]); os.environ['AGENT_LINE']='https://daytrader.gardenbuddystore.workers.dev/agent'; import core; print(core.local_line())", XD]).toString().trim();
ok(dryReal === "False", "on the real line address, --dry is NOT allowed to press (local_line() is False)");

// ---- H. probe + Pine install (compile error reported, then installed and the layout saved) ----
cut(); const pr = await runX("2026-11-24 12:00", "x", {}, ["--probe"]);
ok(/hyperliquid: .*Limit=yes.*ALO=/.test(pr.out) && /tvpaper: .*Pine Editor=yes/.test(pr.out), `probe (read-only): ${pr.out.trim().split("\n").slice(-3).join(" | ").slice(0, 400)}`);
X.tv.pineError = true; let pi = await runX("2026-11-24 12:00", "x", {}, ["--pine"]);
ok(pi.rc === 2 && /Undeclared identifier/.test(pi.out), `Pine compile error reported back word for word: ${pi.out.trim().split("\n").slice(-2).join(" ")}`);
X.tv.pineError = false; pi = await runX("2026-11-24 12:00", "x", {}, ["--pine"]);
ok(pi.rc === 0 && X.tv.onChart && X.tv.pine?.name === "X Scalper" && /X Scalper/.test(X.tv.pine?.src || "") && X.tv.layoutSaved, `X Scalper saved, on the chart, layout saved: rc ${pi.rc} ${pi.out.trim().split("\n").pop()}`);
ok((await frontTitle()) === "youtube", "YouTube still in front after the Pine install");

// ---- I. LEARN: a good idea promoted to paper, a bad one rejected; paper -> live after N; a live rule demoted ----
const bars = join(tmp, "learn-bars.json"); writeFileSync(bars, execFileSync("python3", [join(HERE, "scenario.py"), "learn"], { maxBuffer: 1 << 28 }));
const ideas = join(tmp, "ideas.json"); writeFileSync(ideas, JSON.stringify([
  { id: "sim:trend_ma:BTC:n20", template: "trend_ma", coin: "BTC", params: { n: 20 }, source: "sim: trending legs" },
  { id: "sim:cascade:BTC:fade", template: "cascade", coin: "BTC", params: { k: 3, v: 4, dir: -1 }, source: "sim: fade the big candles" }]));
const learn = (env = {}) => execFileSync("python3", [join(XD, "learn.py"), "--ideas", ideas, "--bars", bars], { env: { ...ENV, X_SETTINGS: settings(), ...env }, maxBuffer: 1 << 26 }).toString();
cut(); learn(); let L = JSON.parse(readFileSync(join(JD, "x-ledger.json"), "utf8")).rules;
ok(L["sim:trend_ma:BTC:n20"]?.status === "paper", `good idea -> PAPER: ${JSON.stringify(L["sim:trend_ma:BTC:n20"]?.backtest)}`);
ok(L["sim:cascade:BTC:fade"]?.status === "rejected", `bad idea -> REJECTED: ${JSON.stringify(L["sim:cascade:BTC:fade"]?.backtest)}`);
for (let i = 0; i < 10; i++) appendFileSync(join(JD, "x-journal.jsonl"), JSON.stringify({ t: 1, job: "sim:trend_ma:BTC:n20", event: "exit", rule: "sim:trend_ma:BTC:n20", mode: "paper", R: 0.4 }) + "\n");
L = JSON.parse(readFileSync(join(JD, "x-ledger.json"), "utf8")); L.rules["sim:live:bad"] = { status: "live", template: "donchian", coin: "BTC", params: { n: 20 }, tested: { n: 20 } }; writeFileSync(join(JD, "x-ledger.json"), JSON.stringify(L));
for (let i = 0; i < 20; i++) appendFileSync(join(JD, "x-journal.jsonl"), JSON.stringify({ t: 1, job: "sim:live:bad", event: "exit", rule: "sim:live:bad", mode: "live", R: -0.3 }) + "\n");
learn(); L = JSON.parse(readFileSync(join(JD, "x-ledger.json"), "utf8")).rules; J = since();
ok(L["sim:trend_ma:BTC:n20"]?.status === "live" && ev(J, "promote", "learn").some((r) => r.rule === "sim:trend_ma:BTC:n20" && r.to === "live"), "10 positive paper trades -> LIVE, journaled with numbers");
ok(L["sim:live:bad"]?.status === "paper" && ev(J, "demote", "learn").some((r) => r.rule === "sim:live:bad"), "a live rule whose last 20 trades sum below zero -> demoted to paper, journaled");
const council = execFileSync("python3", [join(XD, "council.py"), "--days", "3650"], { env: { ...ENV, X_SETTINGS: settings() }, maxBuffer: 1 << 26 }).toString();
ok(/Learn ledger/.test(council) && /sim:live:bad/.test(council) && /orb_btc:kraken/.test(council), "the weekly council reads the journal and the ledger");

await ctx.close(); for (const s of [hl, tv, yt, api]) s.srv.close(); kr.close(); await mf.dispose();
if (!process.env.KEEP) rmSync(tmp, { recursive: true, force: true }); else console.log("kept", tmp);
console.log(fails.length ? `\n${fails.length} FAILED` : "\nall checks passed"); process.exit(fails.length ? 1 : 0);
