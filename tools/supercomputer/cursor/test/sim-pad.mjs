// FULL SIMULATION of the phone controller (/pad): the daytrader worker runs locally in Miniflare, build 856 runs in Chromium
// on that local line, and a phone (touch emulation) opens /pad and drives the laptop: tap on the picture, trackpad drag + tap,
// typing, scroll, tab switch. Nothing real is touched.   node test/sim-pad.mjs
import { chromium, devices } from "playwright";
import { Miniflare, convertV4MiniflareOptions } from "miniflare";
import { workerBundle } from "./worker-bundle.mjs";
import http from "node:http";
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
const HERE = dirname(fileURLToPath(import.meta.url)), DT = join(HERE, "../../../daytrader");
const fails = []; const ok = (c, m) => { console.log(`${c ? "  ok " : "FAIL "} ${m}`); if (!c) fails.push(m); };
const tmp = mkdtempSync(join(tmpdir(), "sim-pad-")); const sleep = (ms) => new Promise((z) => setTimeout(z, ms));
const wb = await workerBundle({ build: process.env.CU_BUILD || "857" });
const mf = new Miniflare(convertV4MiniflareOptions({ modules: true, script: wb, compatibilityDate: "2026-09-15", durableObjects: { STORE: { className: "Store", useSQLite: true }, LINE: { className: "Line", useSQLite: true } }, kvNamespaces: ["KV"] }));
const BASE = (await mf.ready).href.replace(/\/$/, ""), AG = BASE + "/agent";
const srv = http.createServer((q, r) => { r.setHeader("content-type", "text/html");
  r.end(`<title>${q.url.slice(1)}</title><body style="margin:0;height:3000px"><button id=b style="position:absolute;left:300px;top:200px;width:160px;height:80px" onclick="this.dataset.n=(+this.dataset.n||0)+1;this.textContent='clicked '+this.dataset.n">BUY</button><input id=i style="position:absolute;left:300px;top:400px;width:200px;height:40px"></body>`); }).listen(0, "127.0.0.1");
await new Promise((z) => srv.once("listening", z)); const P = `http://127.0.0.1:${srv.address().port}`;
const ext = join(tmp, "ext");
execFileSync("node", [join(HERE, "../build.mjs"), ext], { env: { ...process.env, CU_BUILD: process.env.CU_BUILD || "857", CU_LINE_BASE: AG }, stdio: "ignore" });
const ctx = await chromium.launchPersistentContext(join(tmp, "profile"), { channel: "chromium", viewport: { width: 1280, height: 720 }, args: [`--disable-extensions-except=${ext}`, `--load-extension=${ext}`] });
let [sw] = ctx.serviceWorkers(); if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 });
const other = ctx.pages()[0] || (await ctx.newPage()); await other.goto(`${P}/other`);
const kr = await ctx.newPage(); await kr.goto(`${P}/kraken`); await kr.bringToFront();
for (let i = 0; i < 40 && !(await (await fetch(`${AG}/results`)).json()).live?.bg; i++) await sleep(250);
// the phone
const br = await chromium.launch(); const phone = await br.newContext({ ...devices["iPhone 13"] }); const pg = await phone.newPage();
await pg.goto(`${BASE}/pad`);
for (let i = 0; i < 40 && !(await pg.$eval("#img", (e) => e.naturalWidth > 0)); i++) await sleep(250);
ok(await pg.$eval("#img", (e) => e.naturalWidth > 0), "the phone shows a live picture of the laptop's tab");
ok(await pg.$eval("#dot", (e) => e.className.includes("on")), "connected dot is green");
ok((await pg.textContent("#tab")).includes("kraken"), `tab title shown: ${await pg.textContent("#tab")}`);
await pg.screenshot({ path: join(HERE, "../dist/shots/pad-phone.png") });
// 1. touch screen: tap on the picture where BUY is (center 380,240 in a 1280x720 page)
const tapAt = async (px, py) => { const r = await pg.$eval("#screen", (e) => { const b = e.getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; });
  const vw = await pg.evaluate(() => S.vw), vh = await pg.evaluate(() => S.vh), k = Math.min(r.w / vw, r.h / vh), ox = (r.w - vw * k) / 2, oy = (r.h - vh * k) / 2;
  await pg.touchscreen.tap(r.x + ox + px * k, r.y + oy + py * k); };
await tapAt(380, 240); await sleep(2500);
ok((await kr.textContent("#b")) === "clicked 1", `touch-screen tap clicked BUY on the laptop: "${await kr.textContent("#b")}"`);
// 2. trackpad: drag the cursor onto BUY, then tap
await pg.tap("#mPad"); await pg.evaluate(() => { S.x = 100; S.y = 100; drawCur(); });
const cdpP = await phone.newCDPSession(pg); const pad = await pg.$eval("#pad", (e) => { const b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; });
const touch = (type, x, y) => cdpP.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x, y }] });
await touch("touchStart", pad.x, pad.y); for (let i = 1; i <= 20; i++) { await touch("touchMove", pad.x + i * 5, pad.y + i * 2.5); await sleep(20); } await touch("touchEnd");
const cur = await pg.evaluate(() => [Math.round(S.x), Math.round(S.y)]);
await pg.evaluate((c) => { S.x = 380; S.y = 240; }); // put it exactly on BUY (drag speed varies by device), then a one-finger tap
await touch("touchStart", pad.x, pad.y); await touch("touchEnd"); await sleep(2500);
ok(cur[0] > 100 && cur[1] > 100, `trackpad drag moved the cursor: ${cur}`);
ok((await kr.textContent("#b")) === "clicked 2", `trackpad tap clicked at the cursor: "${await kr.textContent("#b")}"`);
// 3. typing: click the input, then Keys > Send
await pg.tap("#mTouch"); await tapAt(400, 420); await sleep(1500);
await pg.tap("#bKb"); await pg.fill("#kin", "hello alex"); await pg.tap("#kSend"); await sleep(1500);
ok((await kr.inputValue("#i")) === "hello alex", `typed into the laptop's box: "${await kr.inputValue("#i")}"`);
// 4. scroll
await pg.tap("#bDown"); await sleep(1500);
ok((await kr.evaluate(() => scrollY)) > 100, `scroll down moved the laptop's page: scrollY ${await kr.evaluate(() => scrollY)}`);
// 5. tabs: switch the laptop to the other tab
await pg.tap("#tabsBtn"); await sleep(1500); const items = await pg.$$eval("#tabs div", (d) => d.map((x) => x.textContent));
ok(items.includes("other") && items.includes("kraken"), `tab list on the phone: ${items.join(", ")}`);
await pg.locator("#tabs div", { hasText: "other" }).tap(); await sleep(2500);
ok(await other.evaluate(() => document.visibilityState === "visible"), "the phone switched the laptop to the other tab");
await pg.screenshot({ path: join(HERE, "../dist/shots/pad-phone-2.png") });
// 6. build 857: the picture is the main thing, refreshed about every half second, full screen with taps that still click
await kr.bringToFront(); await kr.evaluate(() => scrollTo(0, 0)); await sleep(1500);
const vw0 = await pg.evaluate(() => innerWidth), sw0 = await pg.$eval("#screen", (e) => e.getBoundingClientRect().width);
ok(sw0 >= vw0 - 24, `the picture is full width: ${Math.round(sw0)} of ${vw0} px`);
const n0 = await pg.evaluate(() => { window.__pics = 0; new MutationObserver(() => window.__pics++).observe(document.getElementById("img"), { attributes: true, attributeFilter: ["src"] }); return 1; });
await sleep(6000); const pics = await pg.evaluate(() => window.__pics);
ok(pics >= 9, `refresh: ${pics} pictures in 6 s (${(6 / Math.max(1, pics)).toFixed(2)} s each), shown as "${await pg.textContent("#rate")}"`);
await pg.tap("#fullBtn"); await sleep(600);
const fs = await pg.evaluate(() => { const r = document.getElementById("screen").getBoundingClientRect(); return { full: S.full, rot: S.rot, w: r.width, h: r.height, vw: innerWidth, vh: innerHeight }; });
ok(fs.full && fs.rot && Math.round(fs.w) === fs.vw && Math.round(fs.h) === fs.vh, `full screen: the picture fills the phone, turned sideways (${JSON.stringify(fs)})`);
await pg.screenshot({ path: join(HERE, "../dist/shots/pad-phone-full.png") });
const before = await kr.textContent("#b");
const pt = await pg.evaluate(([px, py]) => { const g = geom(), lx = g.ox + px * g.k, ly = g.oy + py * g.k; return { x: g.r.right - ly, y: g.r.top + lx }; }, [380, 240]);
await pg.touchscreen.tap(pt.x, pt.y); await sleep(2500);
ok((await kr.textContent("#b")) !== before && /clicked/.test(await kr.textContent("#b")), `a tap on the full-screen picture clicked BUY on the laptop: "${await kr.textContent("#b")}"`);
await pg.tap("#exitFull"); await sleep(400);
ok(!(await pg.evaluate(() => S.full)), "exit full screen");
// whatever tab is in front, a full-screen YouTube too
const yt = await ctx.newPage(); await yt.goto(`${P}/youtube`); await yt.bringToFront(); await yt.click("#b").catch(() => {}); await yt.evaluate(() => document.documentElement.requestFullscreen().catch(() => {}));
ok(await (async () => { for (let i = 0; i < 20; i++) { if ((await pg.textContent("#tab")).includes("youtube")) return true; await sleep(300); } return false; })(), `the phone shows the tab in front: "${await pg.textContent("#tab")}" (full screen: ${await yt.evaluate(() => !!document.fullscreenElement)})`);
// 7. no picture: Chrome closed -> the phone says why
await ctx.close();
ok(await (async () => { for (let i = 0; i < 80; i++) { if (!(await pg.$eval("#why", (e) => e.classList.contains("off"))) && /not connected/.test(await pg.textContent("#whyT"))) return true; await sleep(500); } return false; })(), `Chrome closed: "${await pg.textContent("#whyT")} ${await pg.textContent("#whyS")}"`);
await pg.screenshot({ path: join(HERE, "../dist/shots/pad-phone-nolaptop.png") });
await br.close(); srv.close(); await mf.dispose(); rmSync(tmp, { recursive: true, force: true });
console.log(fails.length ? `\n${fails.length} FAILED` : "\nALL OK"); process.exit(fails.length ? 1 : 0);
