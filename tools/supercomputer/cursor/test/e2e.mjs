// End to end: the BUILT extension in Playwright's Chromium, the office stand-in running the REAL amethystus Link, and the
// local stand-in Kraken Prop page (test/prop-page.jsx). Drives CHIEF decisions through to fake fills, Esc mid-way,
// refusals, Stop and Stop-and-close, and takes screenshots of every cursor state.   node test/e2e.mjs <extDir> <shotsDir>
import { chromium } from "playwright";
import { build } from "esbuild";
import http from "node:http";
import { readFileSync, mkdirSync, rmSync, existsSync } from "node:fs";
import { join, dirname, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url)); const TOOLS = join(HERE, "../../..");
const [ext, shots] = process.argv.slice(2); mkdirSync(shots, { recursive: true });
const bundle = (await build({ entryPoints: [join(HERE, "prop-page.jsx")], bundle: true, write: false, format: "iife", jsx: "automatic", define: { "process.env.NODE_ENV": '"production"' }, nodePaths: [join(TOOLS, "../node_modules")], minify: true })).outputFiles[0].text;
const hands = (await build({ stdin: { contents: `import * as H from "./src/page/hands.js"; import * as R from "./src/page/read.js"; window.__hands = { ...H, ...R };`, resolveDir: join(HERE, ".."), loader: "js" }, bundle: true, write: false, format: "iife" })).outputFiles[0].text;
const html = readFileSync(join(HERE, "prop-page.html"), "utf8"), office = readFileSync(join(HERE, "office-page.html"), "utf8");
const srv = http.createServer((q, r) => {
  const u = new URL(q.url, "http://x");
  if (u.pathname === "/prop-page.js") { r.writeHead(200, { "content-type": "text/javascript" }); return r.end(bundle); }
  if (u.pathname.startsWith("/office")) { r.writeHead(200, { "content-type": "text/html" }); return r.end(office); }
  if (u.pathname.startsWith("/tools/")) { const f = normalize(join(TOOLS, u.pathname.slice(7))); if (f.startsWith(TOOLS) && existsSync(f) && /\.js$/.test(f)) { r.writeHead(200, { "content-type": "text/javascript" }); return r.end(readFileSync(f)); } }
  if (u.pathname.startsWith("/prop/")) { r.writeHead(200, { "content-type": "text/html" }); return r.end(html); }
  r.writeHead(404); r.end();
}).listen(0, "127.0.0.1");
await new Promise((r) => srv.once("listening", r));
const O = `http://127.0.0.1:${srv.address().port}`;
const fails = []; const ok = (c, m) => { console.log(`${c ? "  ok " : "FAIL "} ${m}`); if (!c) fails.push(m); };
const profile = join(shots, ".profile"); rmSync(profile, { recursive: true, force: true });
const ctx = await chromium.launchPersistentContext(profile, { channel: "chromium", viewport: { width: 1280, height: 760 }, deviceScaleFactor: 2, args: [`--disable-extensions-except=${ext}`, `--load-extension=${ext}`] });
let [sw] = ctx.serviceWorkers(); if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 });
ok(!!sw, "extension service worker running");
const errors = [];
const off = await ctx.newPage(); off.on("pageerror", (e) => errors.push(`office: ${e.message}`));
await off.goto(`${O}/office/`);
await off.waitForFunction(() => window.__office && window.__office.status() && window.__office.status().connected, null, { timeout: 10000 }).catch(() => {});
const st = await off.evaluate(() => window.__office.status());
ok(st && st.connected && st.ext.app === "supercomputer cursor" && st.ext.build === "1", `office (real amethystus Link) connected over postMessage: ${JSON.stringify(st && st.ext)}`);

const K = await ctx.newPage(); K.on("pageerror", (e) => errors.push(`kraken: ${e.message}`)); K.on("console", (m) => { if (m.type() === "error") errors.push(`kraken console: ${m.text()}`); });
const openProp = async (slug = "gold-usd", q = "") => { await K.goto(`${O}/prop/account/TEST123/trade/${slug}${q}`); await K.waitForSelector('[data-testid="buy-tab"]'); await K.waitForFunction(() => !!document.querySelector("#sc-autopilot-root")?.shadowRoot?.querySelector(".bar")); await K.waitForTimeout(600); };
await openProp();
const W = (sel) => K.evaluate((s) => { const r = document.querySelector("#sc-autopilot-root").shadowRoot; const e = r.querySelector(s); return e ? e.textContent.replace(/\s+/g, " ").trim() : null; }, sel);
const Wc = (sel) => K.evaluate((s) => document.querySelector("#sc-autopilot-root").shadowRoot.querySelector(s)?.className || "", sel);
const pill = () => W(".pill.on");
const waitPill = (re, ms = 15000) => K.waitForFunction((src) => { const p = document.querySelector("#sc-autopilot-root").shadowRoot.querySelector(".pill.on"); return p && new RegExp(src, "i").test(p.textContent); }, re.source, { timeout: ms }).then(() => true, () => false);
const fake = (fn, a) => K.evaluate(fn, a);
const shot = (n) => K.screenshot({ path: join(shots, n) });
const send = (type, payload) => off.evaluate(([t, p]) => window.__office.send(t, p), [type, payload]);
const officeAll = (t) => off.evaluate((x) => window.__office.all(x).map((m) => m.payload), t);
const price = () => fake(() => window.__fake.price);
let n = 0;
const decision = async (over = {}) => {
  const px = await price(); const stopD = 4, perUnit = stopD + 2 * px * 0.0004;
  const size = +(Math.floor((14.5 / perUnit) * 1e4) / 1e4).toFixed(4); // Alex: size = risk / stop distance (here $14.50 incl. fees)
  return { id: `d${++n}-${Date.now()}`, market: "GOLD (PF_XAUUSD)", side: "buy", size, stop: +(px - stopD).toFixed(1), target: +(px + 8).toFixed(1), refPrice: px, why: "long · whales $72M · risk $14.50", ts: Date.now(), ...over };
};

// ---- 0. off at start, widget as designed ----
ok(/Autopilot/.test(await W(".bar")) && /Net profit \+\$0\.00/.test(await W(".bar")) && /esc ?stops/.test(await W(".bar")), `widget bar: "${await W(".bar")}"`);
ok(/stopped/.test(await Wc(".bar")), "starts STOPPED: nothing moves until he switches it on");
let d0 = await decision(); await send("decision", d0); await K.waitForTimeout(1500);
ok((await fake(() => window.__fake.orders.length)) === 0 && (await fake(() => window.__fake.state().type)) === "limit", "a decision while stopped is ignored: the form is untouched");

// ---- 1. switch on from the widget ----
await K.evaluate(() => document.querySelector("#sc-autopilot-root").shadowRoot.querySelector(".pp").click());
await waitPill(/watching whales/);
const sOn = await off.evaluate(() => window.__office.last("state")?.payload);
ok(sOn && sOn.state === "RUNNING" && sOn.by === "widget", `widget ▶ -> office told RUNNING by widget (${JSON.stringify(sOn)})`);
await shot("1-idle-watching.png");

// ---- 2. a full order: CHIEF decision -> Kraken's form -> Long (buy) GOLD -> fake fill ----
let d = await decision(); await send("decision", d);
ok(await waitPill(/Long GOLD.*following/), `whale/decision pill: "${await pill()}"`); await shot("2-decision-following.png");
ok(await waitPill(/GOLD$/, 15000) && /\d/.test(await pill()), `typing the quantity: "${await pill()}"`);
await K.waitForFunction((z) => +document.querySelector('[data-testid="quantity-input"]').value === z, d.size, { timeout: 5000 }).catch(() => {}); await shot("3-typing-quantity.png");
ok(await waitPill(/Long GOLD.*stop.*target/, 20000), `at the button: "${await pill()}"`);
ok(await K.waitForFunction(() => /\bon\b/.test(document.querySelector("#sc-autopilot-root").shadowRoot.querySelector(".halo").className), null, { timeout: 15000 }).then(() => true, () => false), "ripple on the Long (buy) GOLD press");
await K.waitForTimeout(120); await shot("4-click-long.png");
await K.waitForFunction(() => window.__fake.orders.length > 0, null, { timeout: 15000 }).catch(() => {});
const ord = await fake(() => window.__fake.orders[0]);
ok(ord && ord.side === "buy" && ord.type === "market" && ord.tpsl && Math.abs(ord.qty - d.size) < 1e-9 && ord.tp === d.target && ord.sl === d.stop,
  `Kraken's form submitted exactly the CHIEF's order: ${JSON.stringify(ord && { side: ord.side, type: ord.type, qty: ord.qty, tp: ord.tp, sl: ord.sl })} vs size ${d.size} stop ${d.stop} target ${d.target}`);
const fs0 = await fake(() => window.__fake.state());
ok(fs0.mode === "Simple" && fs0.tab === "positions", `TP/SL switched from Risk-Reward to Simple, Positions tab opened (mode ${fs0.mode}, tab ${fs0.tab})`);
ok(await waitPill(/Filled/, 15000), `fill read from the Positions table: "${await pill()}"`); await shot("5-filled.png");
await off.waitForFunction(() => window.__office.all("fill").length > 0, null, { timeout: 5000 }).catch(() => {});
const fill = (await officeAll("fill"))[0];
ok(fill && fill.decisionId === d.id && fill.side === "buy" && fill.market === d.market && Math.abs(fill.size - d.size) < 1e-9 && fill.price > 0 && fill.fee > 0, `office got the fill: ${JSON.stringify(fill)}`);
ok(Math.abs(fill.fee - fill.size * fill.price * 0.0004) < 1e-9, "fill fee = 0.04% of the notional");
// a decision while a position is open must not trade
await send("decision", await decision({ side: "buy" })); await K.waitForTimeout(6000);
ok((await fake(() => window.__fake.orders.length)) === 1, "second decision with a position open: no second order (one position, one order in flight)");
const errs1 = await officeAll("error"); ok(errs1.some((e) => /1 position open/.test(e.message)), `refusal reported to the office: "${errs1.at(-1)?.message}"`);
// target hit -> closed
const entry = fill.price;
await fake((p) => window.__fake.closePosition(p), entry + 8);
await off.waitForFunction(() => window.__office.all("closed").length > 0, null, { timeout: 6000 }).catch(() => {});
const cl = (await officeAll("closed"))[0];
ok(cl && cl.decisionId === d.id && cl.pnl > 0 && cl.fee > 0, `office got closed: ${JSON.stringify(cl)}`);
await K.waitForTimeout(500);
const netShown = await W(".np b"); const expNet = cl.pnl - fill.fee - cl.fee;
ok(netShown === `+$${expNet.toFixed(2)}`, `widget net profit after fees: ${netShown} (gross ${cl.pnl.toFixed(2)} − fees ${(fill.fee + cl.fee).toFixed(2)})`);
await K.evaluate(() => document.querySelector("#sc-autopilot-root").shadowRoot.querySelector(".np").click()); await K.waitForTimeout(350);
const card = await W(".card");
ok(/Clean profit, ready to withdraw/.test(card) && /1 trade, 1 won/.test(card) && /Gross profit/.test(card) && /Kraken fees/.test(card) && new RegExp(`Net\\s*\\+\\$${expNet.toFixed(2)}`).test(card) && /Withdraw on Kraken/.test(card) && /build 1/.test(card), `profit card: "${card}"`);
await shot("7-profit-card.png");
const [pop] = await Promise.all([ctx.waitForEvent("page", { timeout: 5000 }).catch(() => null), K.evaluate(() => document.querySelector("#sc-autopilot-root").shadowRoot.querySelector(".wd").click())]);
ok(pop && /\/prop\/account\/TEST123$/.test(pop.url()) && (await fake(() => window.__fake.orders.length)) === 1, `"Withdraw on Kraken" only opens Kraken's account page in a new tab (${pop && pop.url()})`);
if (pop) await pop.close();
await K.mouse.click(400, 300); await K.waitForTimeout(200);

// ---- 3. Esc mid-way: stops at once, nothing is sent; Esc again resumes ----
d = await decision(); await send("decision", d);
await waitPill(/GOLD$/, 15000);
const tEsc = Date.now(); await K.keyboard.press("Escape");
ok(await waitPill(/Paused.*Esc again/, 2000), `Esc -> "${await pill()}" in ${Date.now() - tEsc} ms`); await shot("6-paused.png");
const after = await fake(() => window.__fake.state()); await K.waitForTimeout(4000); const after2 = await fake(() => window.__fake.state());
ok((await fake(() => window.__fake.orders.length)) === 1 && after.tp === after2.tp && after.sl === after2.sl, `after Esc nothing else is typed or pressed (TP "${after2.tp}", SL "${after2.sl}", orders 1)`);
const sEsc = await off.evaluate(() => window.__office.last("state")?.payload);
ok(sEsc.state === "PAUSED" && sEsc.by === "esc", `office told PAUSED by esc (${JSON.stringify(sEsc)})`);
ok(/paused/.test(await Wc(".cur")) && /paused/.test(await Wc(".bar")), "cursor greyed out, bar shows paused");
await send("decision", await decision()); await K.waitForTimeout(2500);
ok((await fake(() => window.__fake.orders.length)) === 1, "decisions while paused are ignored");
await K.mouse.click(400, 300); await K.keyboard.press("Escape"); await K.waitForTimeout(400);
ok((await off.evaluate(() => window.__office.last("state")?.payload)).state === "RUNNING", "Esc again resumes");

// ---- 4. refusals through the real form ----
const refusal = async (name, query, over, re, mut) => {
  await openProp("gold-usd", query); if (mut) await mut();
  const before = (await officeAll("error")).length; const dd = await decision(over); await send("decision", dd);
  await off.waitForFunction((b) => window.__office.all("error").length > b, before, { timeout: 25000 }).catch(() => {});
  const e = (await officeAll("error")).slice(before).map((x) => x.message).join(" | ");
  const orders = await fake(() => window.__fake.orders.length);
  ok(orders === 0 && re.test(e), `refused: ${name} -> "${e.replace(/^cursor refused [^:]+: /, "")}"`);
  return e;
};
await refusal("loss over $15 incl. fees", "", { size: 4 }, /incl\. fees > \$15/);
await refusal("Kraken's loss does not match the quantity", "?staleLoss=1", {}, /does not match the quantity/);
await refusal("margin over Available to trade", "?available=50", {}, /> available \$50\.00/);
await refusal("stop would push equity under $4,880", "?equity=4890", {}, /< \$4880/);
await refusal("stale order", "", { ts: Date.now() - 60000 }, /old/);
await refusal("Kraken's confirmation names another market", "?dialogBase=BTC", {}, /confirmation does not read as Long GOLD/, null);
ok((await fake(() => window.__fake.events)).includes("confirm-cancelled"), "…and the cursor pressed Cancel on that dialog");
await refusal("an order without a stop never reaches the cursor", "", { stop: 0 }, /rejected page message.*stop/);
await shot("8-refused.png");

// ---- 5. another market: navigates once to BTC, then completes there ----
await openProp("gold-usd");
const bpx = 60620.4; const bd = { id: `nav-${Date.now()}`, market: "BTC/USD", side: "sell", size: 0.01, stop: bpx + 600, target: bpx - 1200, refPrice: bpx, why: "short · test", ts: Date.now() };
await send("decision", bd);
await K.waitForURL(/\/trade\/btc-usd/, { timeout: 15000 }).catch(() => {});
ok(/\/prop\/account\/TEST123\/trade\/btc-usd$/.test(K.url()), `opened the BTC page on the same Prop account (${K.url()})`);
await K.waitForFunction(() => window.__fake && window.__fake.orders.length > 0, null, { timeout: 25000 }).catch(() => {});
const bo = await fake(() => window.__fake.orders[0]);
ok(bo && bo.side === "sell" && bo.qty === 0.01 && bo.sl === bd.stop && bo.tp === bd.target, `…and placed the short there: ${JSON.stringify(bo && { side: bo.side, qty: bo.qty, sl: bo.sl, tp: bo.tp })}`);
await waitPill(/Filled/, 15000);

// ---- 6. Stop (keeps the position) and Stop and close (flattens with Kraken's own Close) ----
const W$ = (s) => K.evaluate((x) => document.querySelector("#sc-autopilot-root").shadowRoot.querySelector(x).click(), s);
await W$(".stop"); await K.waitForTimeout(250); await shot("9-stop-menu.png");
await W$(".s1"); await K.waitForTimeout(800);
ok((await fake(() => window.__fake.positions.length)) === 1 && /stopped/.test(await Wc(".bar")), "Stop: autopilot off, the position stays open");
ok((await off.evaluate(() => window.__office.last("state")?.payload)).state === "STOPPED", "office told STOPPED");
await W$(".pp"); await K.waitForTimeout(500);
await W$(".stop"); await W$(".s2");
await K.waitForFunction(() => window.__fake.positions.length === 0, null, { timeout: 10000 }).catch(() => {});
ok((await fake(() => window.__fake.positions.length)) === 0 && (await fake(() => window.__fake.events)).includes("close-pressed"), "Stop and close: Kraken's own Close + its confirmation flattened the position");
await off.waitForFunction((id) => window.__office.all("closed").some((c) => c.decisionId === id), bd.id, { timeout: 6000 }).catch(() => {});
ok((await officeAll("closed")).some((c) => c.decisionId === bd.id), "…and the office got the closed message");

// ---- 6b. TEST 1%: size comes from "Available to trade" on the page, stop and target land exactly ----
await W$(".pp"); await K.waitForTimeout(600);
const nBefore = await fake(() => window.__fake.orders.length);
const px1 = await price(), av1 = await fake(() => window.__fake.available);
const dp = await decision({ market: "BTC/USD", side: "sell", size: +((av1 * 0.01) / px1 * 3).toPrecision(4), pct: 1, stop: +(px1 * 1.01).toFixed(1), target: +(px1 * 0.98).toFixed(1), why: "TEST trade 1% of Available to trade" });
await send("decision", dp);
await K.waitForFunction((n) => window.__fake.orders.length > n, nBefore, { timeout: 20000 }).catch(() => {});
const o1 = (await fake(() => window.__fake.orders)).at(-1), want1 = (av1 * 0.01) / px1;
ok(o1 && (await fake(() => window.__fake.orders.length)) === nBefore + 1 && Math.abs(+o1.qty - want1) / want1 < 0.01, `TEST 1%: order ${JSON.stringify(o1)} ≈ ${want1.toFixed(5)} (1% of ${av1} / ${px1}) last office error: ${JSON.stringify((await officeAll("error")).at(-1))} orders ${nBefore}`);
ok(o1 && Math.abs(+o1.sl - dp.stop) < 0.05 && Math.abs(+o1.tp - dp.target) < 0.05, `TEST 1%: stop ${o1 && o1.sl} = ${dp.stop}, target ${o1 && o1.tp} = ${dp.target}`);
await shot("6b-test-1pct.png");


await K.addScriptTag({ content: hands });
const forb = await K.evaluate(() => { const r = []; for (const el of [document.querySelector("a.danger"), [...document.querySelectorAll("button")].find((b) => b.textContent === "Settings")]) { try { window.__hands.press(el); r.push("pressed"); } catch (e) { r.push(e.message); } } return r; });
ok(forb.every((x) => /refused/.test(x)), `press() refuses Withdraw and Settings: ${JSON.stringify(forb)}`);
await K.goto(`${O}/prop/account/TEST123/withdraw`).catch(() => {}); await K.waitForTimeout(800);
ok(!(await K.evaluate(() => !!document.querySelector("#sc-autopilot-root"))), "no cursor on a non-trade page");

const rej = await off.evaluate(() => window.__office.link.rejected);
ok(rej === 0, `every message the office received passed the contract's validate() (rejected ${rej})`);
const ours = errors.filter((e) => !/favicon|404/.test(e));
ok(ours.length === 0, `no page errors${ours.length ? ": " + ours.join(" | ") : ""}`);
await ctx.close(); srv.close();
console.log(fails.length ? `${fails.length} FAILED` : "end to end: all checks passed"); process.exit(fails.length ? 1 : 0);
