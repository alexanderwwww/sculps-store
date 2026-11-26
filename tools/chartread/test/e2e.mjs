// Full simulation: the unpacked extension in Chromium on real chart pages. Captures, detects, reads live candles,
// checks the panel and the numbers, and saves screenshots.   node test/e2e.mjs EXT_DIR SHOTS_DIR [only]
// The test copy of the extension gets "<all_urls>" because Playwright cannot press the toolbar button (that press is what
// grants activeTab to the real one); everything else is the release code.
import { chromium } from "playwright"; import fs from "node:fs"; import path from "node:path"; import os from "node:os";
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
  return { fr, last: await fr.evaluate(() => { const l = window.__chartread.last; if (!l) return null;
      const { analysis, label, tf, N, votes, found, memErr, ctx } = l;
      return JSON.parse(JSON.stringify({ analysis, label, tf, N, votes, memErr, ctx, error: l.error, matches: found ? found.matches.map(m => ({ corr: m.corr, label: m.series.label, tf: m.series.tf, tEnd: m.tEnd })) : [], scanned: found && found.scanned })); }),
    state: await fr.evaluate(() => ({ text: window.__chartread.state.text, tf: window.__chartread.state.tf, venue: window.__chartread.state.venue, guessed: window.__chartread.state.tfGuessed })),
    ui: await fr.evaluate(() => ({ big: document.querySelector(".big")?.textContent, lbl: document.querySelector(".lbl")?.textContent, side: document.querySelector(".call .side")?.textContent,
      factors: document.querySelectorAll(".f").length, foot: document.querySelector(".foot")?.textContent, brand: document.querySelector(".brand small")?.textContent, rec: document.querySelector(".rec")?.textContent,
      mem: [...document.querySelectorAll(".card h3")].find(h => h.textContent === "Pattern memory")?.parentElement.textContent,
      matches: [...document.querySelectorAll(".m .l")].map(e => e.textContent), overlays: document.querySelectorAll(".m svg path[stroke='#0a84ff']").length, proj: !!document.querySelector("svg.proj, .proj .draw, .band"),
      model: [...document.querySelectorAll(".card h3")].some(h => /measured/i.test(h.textContent)), sel: !!document.querySelector(".card h3") && [...document.querySelectorAll(".card h3")].some(h => /Your selection/.test(h.textContent)),
      cropImg: (() => { const i = document.querySelector(".shot img"); return i ? [i.naturalWidth, i.naturalHeight] : null; })(), stateSm: window.__chartread.state.sm, img: !!document.querySelector(".shot img[src^='data:image']"), err: document.querySelector(".err")?.textContent })) };
}
function check(name, r, want) {
  console.log(`\n${name}`);
  if (!ok(!r.error, "panel opened " + (r.error || ""))) return;
  ok(r.ui.img, "screenshot of the chart is in the panel");
  if (want.symbol) ok(want.symbol.test(r.state.text), `symbol detected: "${r.state.text}" (venue ${r.state.venue})`);
  if (want.tf) ok(r.state.tf === want.tf && !r.state.guessed, `timeframe detected: ${r.state.tf}`); else console.log(`  ..  timeframe ${r.state.tf}${r.state.guessed ? " (not on page, default)" : ""}`);
  if (!ok(r.last && r.last.analysis, "read computed from live candles " + (r.ui.err || ""))) return;
  const a = r.last.analysis;
  ok(Number.isInteger(a.score) && a.score >= 0 && a.score <= 100 && r.ui.big === String(a.score), `score ${a.score} "${r.ui.lbl}" shown`);
  ok(a.factors.length === 8 && r.ui.factors >= 8, `8 score factors shown, plus ${r.ui.factors - 8} measured call factors`);
  ok(!r.ui.proj, "no projected path drawn (Alex: do not draw the chart movement)");
  ok(r.ui.model, "the call's measured factors are shown");
  ok(Math.abs(50 + a.factors.reduce((s, f) => s + f.pts, 0) - a.score) <= 0.51 || a.score === 0 || a.score === 100, "points add up to the score");
  ok(a.price > 0 && a.atr > 0 && a.rsi > 0, `price ${a.price} ATR ${a.atr.toFixed(3)} RSI ${a.rsi.toFixed(1)} from ${r.last.label}`);
  ok(["LONG", "SHORT", "NO TRADE"].includes(r.ui.side), `call: ${r.ui.side}${a.call.side !== "NO TRADE" ? ` entry ${a.call.entry} stop ${a.call.stop} tp1 ${a.call.tp1} tp2 ${a.call.tp2}` : " — " + a.call.reason}`);
  ok(/build \d+ · engine \d+/.test(r.ui.brand) && /read, not advice/.test(r.ui.foot), `version on screen: ${r.ui.brand}`);
  ok(/Your calls/.test(r.ui.rec), "call record line: " + r.ui.rec);
  if (want.mem !== false) {
    ok(!r.last.memErr && r.last.scanned > 100000, `memory searched: ${r.last.scanned} positions for his ${r.last.N} candles ${r.last.memErr || ""}`);
    const ms = r.last.matches;
    ok(ms.every(m => m.corr >= 0.9), `every aligned match correlates >= 0.9 (${ms.length} found, ${ms.slice(0, 6).map(m => m.corr.toFixed(3)).join(" ")})`);
    ok(r.ui.overlays === Math.min(6, ms.length) && r.ui.matches.every(t => /aligned/.test(t)), `matches drawn over his candles: ${r.ui.overlays} · ${r.ui.matches.slice(0, 2).join(" | ")}`);
  }
  if (want.label) ok(want.label.test(r.last.label), "data source: " + r.last.label);
  ok(r.ui.sel, `selection read (${r.ui.stateSm && r.ui.stateSm.mode}), crop ${r.ui.cropImg}`);
  if (want.mapped) ok(r.ui.stateSm.mode === "mapped", "rectangle mapped to TradingView's time axis");
  console.log("  ..  " + a.summary.join(" "));
  results.push({ name, score: a.score, label: a.label, call: a.call.side, reason: a.call.reason, p: a.call.p, sym: r.state.text, tf: r.state.tf, src: r.last.label, matches: r.last.matches.length, corr: r.last.matches.slice(0, 6).map(m => +m.corr.toFixed(3)) });
}
const cases = [
  ["tradingview-btc-1h", "https://www.tradingview.com/chart/?symbol=BINANCE%3ABTCUSDT&interval=60", { symbol: /BTCUSDT/, tf: "1h", drag: [560, 180, 1000, 700], mapped: true }],
  ["tradingview-nq", "https://www.tradingview.com/chart/?symbol=CME_MINI%3ANQ1!&interval=15", { symbol: /NQ1!/, tf: "15m", drag: [300, 160, 640, 720], mapped: true }],
  ["tradingview-gold-nointerval", "https://www.tradingview.com/chart/?symbol=OANDA%3AXAUUSD", { symbol: /XAUUSD/ }],
  ["hyperliquid-btc", "https://app.hyperliquid.xyz/trade/BTC", { symbol: /^BTC$/ }],
  ["hyperliquid-xyz100", "https://app.hyperliquid.xyz/trade/xyz:XYZ100", { symbol: /XYZ100/ }],
  ["kraken-btc", "https://pro.kraken.com/app/trade/btc-usd", { symbol: /btc-usd/i }],
  // Kraken Prop needs his login: the sign-in redirect is blocked so the page keeps his real address, and the tab gets his real title
  ["kraken-prop-xyz100", "https://pro.kraken.com/prop/account/TEST/trade/xyz100-usd", { symbol: /xyz100/i, label: /Hyperliquid xyz:XYZ100/, title: "26,018 | XYZ100 Kraken Prop" }],
  ["kraken-prop-gold", "https://pro.kraken.com/prop/account/TEST/trade/gold-usd", { symbol: /gold/i, label: /Hyperliquid xyz:GOLD/, title: "4,150.2 | GOLD Kraken Prop" }],
  ["binance-btc", "https://www.binance.com/en/trade/BTC_USDT?type=spot", { symbol: /BTC_USDT/ }],
  ["binance-sol", "https://www.binance.com/en/trade/SOL_USDT?type=spot", { symbol: /SOL_USDT/ }],
  ["gmgn-token", "https://gmgn.ai/sol/token/JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN", { symbol: /^JUP/ }],
];
for (const [name, url, want] of cases) {
  if (ONLY && !name.includes(ONLY)) continue;
  const page = await ctx.newPage();
  // signed out, Kraken Prop's own scripts send the tab to id.kraken.com; with them blocked the tab keeps the real Prop address and HTML
  if (/\/prop\//.test(url)) await page.route(/pro\.kraken\.com\/prop\/.*\.js/, r => r.abort());
  try { await page.goto(url, { waitUntil: "domcontentloaded", timeout: 45000 }); } catch (e) { console.log(`\n${name}\n  ..  page did not load (${e.message.split("\n")[0]}), reading anyway`); }
  await page.waitForTimeout(9000);
  await page.keyboard.press("Escape").catch(() => {});   // TradingView's sale pop-up, so the screenshots show the chart
  if (want.title) { await page.evaluate(t => { document.title = t; }, want.title); ok(page.url() === url, "Kraken Prop address kept: " + page.url()); }
  await page.waitForTimeout(600);
  const r = await readOn(page, want.drag, want.drag ? `select-${name}.png` : null); check(name, r, want);
  await page.screenshot({ path: path.join(SHOTS, name + ".png") });
  if (r.fr && (name === "tradingview-nq" || name === "tradingview-btc-1h" || name === "kraken-prop-xyz100")) {   // the whole panel, unscrolled: a tall window
    await page.setViewportSize({ width: 1440, height: 3400 }); await page.waitForTimeout(3000);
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
