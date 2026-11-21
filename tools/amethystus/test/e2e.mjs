// End to end against LIVE public data, in Playwright's Chromium: node test/e2e.mjs [shotsDir=shots]
// Starts serve.mjs, opens the office (clean, then with the fake extension), checks what it shows against the
// sources themselves, drives the menu, the contract and the ledger, and saves screenshots.
import { chromium } from "playwright";
import { spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(HERE, "..");
const shots = path.resolve(ROOT, process.argv[2] || "shots"); mkdirSync(shots, { recursive: true });
const port = 8761, base = `http://127.0.0.1:${port}/amethystus/`;
const fails = []; const ok = (c, m) => { console.log(`${c ? "  ok " : "FAIL "} ${m}`); if (!c) fails.push(m); };

const srv = spawn(process.execPath, [path.join(ROOT, "serve.mjs"), String(port)], { stdio: ["ignore", "pipe", "inherit"] });
await new Promise((r) => srv.stdout.on("data", (d) => /office:/.test(String(d)) && r()));
// Node side reads the same sources independently, through the sandbox proxy
const nodeFetch = async (url) => { const r = await fetch(`http://127.0.0.1:${port}/relay?url=${encodeURIComponent(url)}`); return r.text(); };

const proxy = process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY, bypass: "127.0.0.1,localhost" } : undefined;
const browser = await chromium.launch({ proxy });
const errors = [];
async function open(url, viewport = { width: 1440, height: 900 }, dpr = 1) {
  const ctx = await browser.newContext({ viewport, deviceScaleFactor: dpr });
  const page = await ctx.newPage();
  page.on("pageerror", (e) => errors.push(`pageerror ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error" && !/favicon/.test(m.text())) errors.push(m.text()); });
  await page.goto(url);
  return page;
}
const S = (page, fn) => page.evaluate(fn);

try {
  // ---------- 1. clean run, live ----------
  const page = await open(base);
  await page.waitForFunction(() => { const S = window.__office; return ["BTC", "ETH", "SOL", "XRP", "GOLD"].every((k) => S.tick[k]) && S.pred.BTC && S.news && S.news.items?.length; }, null, { timeout: 60000 });
  ok(true, "live prices for BTC ETH SOL XRP GOLD, BTC prediction, news loaded");
  const tk = await S(page, () => window.__office.tick);
  const rest = JSON.parse(await (await fetch("https://api.kraken.com/0/public/Ticker?pair=XBTUSD")).text().catch(() => "{}")) ;
  const btc = rest.result ? +Object.values(rest.result)[0].c[0] : null;
  ok(btc && Math.abs(tk.BTC.last - btc) / btc < 0.005, `BTC on the ticker ${tk.BTC.last} vs Kraken REST ${btc}`);
  const fut = JSON.parse(await nodeFetch("https://futures.kraken.com/derivatives/api/v3/tickers/PF_XAUUSD"));
  ok(Math.abs(tk.GOLD.last - fut.ticker.last) / fut.ticker.last < 0.005, `GOLD ${tk.GOLD.last} vs Kraken Futures PF_XAUUSD ${fut.ticker.last}`);
  const st = await S(page, () => { const S = window.__office; return { news: S.news.items[0], src: S.news.items[0].source, facts: S.facts, decision: S.decision, whales: S.facts.whales.text, events: S.workers.length, link: S.link }; });
  const feedUrl = { CoinDesk: "https://www.coindesk.com/arc/outboundfeeds/rss?outputType=xml", Cointelegraph: "https://cointelegraph.com/rss", Decrypt: "https://decrypt.co/feed", "The Block": "https://www.theblock.co/rss.xml" }[st.src];
  const rss = feedUrl ? await nodeFetch(feedUrl) : "";
  const esc = (s) => s.replace(/&/g, "&amp;");
  ok(rss.includes(st.news.title) || rss.includes(esc(st.news.title)) || rss.includes(st.news.title.slice(0, 30)), `NEWS headline is in ${st.src}'s live feed: "${st.news.title}"`);
  ok(/^(Hyperliquid|Kraken|Kraken Fut) .* (BOUGHT|SOLD) .* · \d+[smh] ago/.test(st.whales) || /prints, none in the top 0\.1% yet|connecting/.test(st.whales), `WHALES says something real: ${st.whales}`);
  ok(/on-chain: engine not connected/.test(st.whales), "on-chain sources honestly marked not connected");
  ok(st.decision.side === "none" && /no measured edge|never tested|no whale|risk/.test(st.decision.why), `CHIEF stands aside with a reason (no band has an edge): ${st.decision.why}`);
  ok(st.link.connected === false, "no extension: the page says so");
  const status = await page.textContent("#status");
  ok(/LIVE DESK · 0 open · 0W 0L · net \$0\.00 · RUNNING/.test(status.replace(/\s+/g, " ")), `status line shows zeros, no fake profit: "${status.trim()}"`);
  // let the bubbles finish typing and a few workers walk
  await page.waitForFunction(() => document.querySelectorAll(".bubble.done").length >= 6, null, { timeout: 30000 });
  const bubbles = await page.$$eval(".bubble", (els) => els.map((e) => [e.dataset.id, e.querySelector("p").textContent]));
  ok(bubbles.length === 7, `7 dialogue boxes (6 desks + CHIEF): ${bubbles.map((b) => b[0]).join(",")}`);
  // bubbles must sit inside the stage and not on top of each other
  const rects = await page.$$eval(".bubble", (els) => els.map((e) => { const r = e.getBoundingClientRect(); return { id: e.dataset.id, l: r.left, t: r.top, r: r.right, b: r.bottom }; }));
  const stage = await page.$eval("#stage", (e) => { const r = e.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom }; });
  ok(rects.every((r) => r.l >= stage.l - 2 && r.r <= stage.r + 2 && r.t >= stage.t - 2), "every dialogue box inside the office");
  const overlap = []; for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) { const a = rects[i], b = rects[j]; if (a.l < b.r && b.l < a.r && a.t < b.b && b.t < a.b) overlap.push(`${a.id}/${b.id}`); }
  ok(!overlap.length, `no dialogue boxes overlap ${overlap.join(" ")}`);
  await page.waitForTimeout(6000);
  await page.screenshot({ path: path.join(shots, "01-desktop-1440x900.png") });
  // close-up: 2x device pixels, the office only
  const page2 = await open(base, { width: 1440, height: 900 }, 2);
  await page2.waitForFunction(() => document.querySelectorAll(".bubble.done").length >= 6 && window.__office.pred.BTC, null, { timeout: 60000 });
  await page2.waitForTimeout(9000);
  const box = await page2.$eval("#office", (e) => { const r = e.getBoundingClientRect(); return { x: r.left, y: r.top, width: r.width, height: r.height }; });
  await page2.screenshot({ path: path.join(shots, "02-closeup-desks.png"), clip: { x: box.x, y: box.y, width: box.width * 0.62, height: box.height * 0.82 } });
  await page2.screenshot({ path: path.join(shots, "03-closeup-chief-wall.png"), clip: { x: box.x + box.width * 0.28, y: box.y, width: box.width * 0.72, height: box.height * 0.7 } });
  await page2.context().close();

  // menu: keyboard cursor + Esc
  await page.keyboard.press("Escape");
  ok((await S(page, () => window.__office.office)) === "PAUSED", "Esc pauses the office");
  await page.waitForTimeout(1500);
  await page.screenshot({ path: path.join(shots, "04-paused.png") });
  await page.click(".mi.big >> text=RESUME");
  ok((await S(page, () => window.__office.office)) === "RUNNING", "RESUME button runs it again");
  await page.click(".mi.big.danger");
  await page.waitForTimeout(2500);
  ok((await S(page, () => window.__office.office)) === "STOPPED", "STOP button stops it");
  ok((await S(page, () => window.__office.workers.every((w) => w.state === "idle" || w.state === "walk_back"))), "workers stop working when STOPPED");
  await page.screenshot({ path: path.join(shots, "05-stopped.png") });
  await page.click(".mi.big >> text=RESUME");
  // GROK: copy prompt / paste answer
  await page.click(".mi >> text=GROK");
  const prompt = await page.inputValue("#grok-prompt");
  ok(/GROK \{"coin":"BTC"/.test(prompt) && /Price now: \d/.test(prompt), "GROK prompt carries the live BTC price and the answer format");
  await page.fill("#grok-paste", 'Bitcoin looks heavy here.\nGROK {"coin":"BTC","h5":"down","p5":0.58,"h15":"down","p15":0.55,"entry":0,"stop":0,"tp":0,"note":"X traders fading the bounce"}');
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(shots, "06-grok-dialog.png") });
  await page.click("#dlg-grok button[value=close]");
  await page.waitForFunction(() => /GROK \(pasted 0m ago\): BTC DOWN 58%/.test(window.__office.facts.grok?.text || ""), null, { timeout: 5000 });
  ok(true, "GROK's pasted call shows in his bubble");
  await page.click(".mi >> text=LIMITS");
  await page.fill("input[name=riskUsd]", "50");
  await page.screenshot({ path: path.join(shots, "07-limits-dialog.png") });
  await page.click("#dlg-limits button[value=save]");
  await page.waitForTimeout(300);
  ok((await S(page, () => window.__office.limits.riskUsd)) === 15, "LIMITS clamps risk per trade to $15");
  await page.evaluate(() => localStorage.clear());
  await page.context().close();

  // ---------- 2. with the fake extension (contract) ----------
  const h = await open(`${base}?harness=1`);
  await h.waitForFunction(() => window.__office.link.connected && window.__fakeExt.last("decision"), null, { timeout: 30000 });
  ok(true, "fake extension answered hello; the page sent a decision");
  ok(await h.isVisible(".harness-banner"), "red TEST HARNESS banner is on screen");
  const fx = await S(h, () => ({ invalid: window.__fakeExt.invalid.length, hello: window.__fakeExt.last("hello").payload, dec: window.__fakeExt.last("decision").payload }));
  ok(fx.invalid === 0, "every envelope the page sent passed the contract");
  ok(fx.hello.app === "amethystus", "page hello");
  ok(["buy", "sell", "none"].includes(fx.dec.side) && typeof fx.dec.why === "string", `decision {market, side, size, stop, target, why}: ${fx.dec.market} ${fx.dec.side} · ${fx.dec.why}`);
  await h.keyboard.press("Escape");
  await h.waitForTimeout(200);
  ok((await S(h, () => window.__fakeExt.last("state")?.payload.state)) === "PAUSED", "page tells the extension PAUSED");
  await h.click(".mi.big >> text=RESUME");
  await S(h, () => window.__fakeExt.pressEsc());
  await h.waitForTimeout(200);
  ok((await S(h, () => window.__office.office)) === "PAUSED", "Esc on Kraken (extension) pauses the office");
  await h.click(".mi.big >> text=RESUME");
  // fills and profit come back
  await S(h, () => { const f = window.__fakeExt; f.fill({ decisionId: "t1", market: "BTC/USD", side: "buy", size: 0.01, price: 60000, fee: 0.24 }); });
  await h.waitForTimeout(200);
  let s1 = (await h.textContent("#status")).replace(/\s+/g, " ");
  ok(/1 open · 0W 0L · net −\$0\.24/.test(s1), `fill shows as 1 open, fee counted: ${s1}`);
  await S(h, () => window.__fakeExt.closed({ decisionId: "t1", market: "BTC/USD", pnl: 6, fee: 0.24 }));
  await h.waitForTimeout(200);
  s1 = (await h.textContent("#status")).replace(/\s+/g, " ");
  ok(/0 open · 1W 0L · net \+\$5\.52/.test(s1), `closed shows 1W and net after fees: ${s1}`);
  await S(h, () => window.__fakeExt.account({ equity: 4949, dayStartBalance: 5000 }));
  await h.waitForTimeout(1300);
  const rk = await S(h, () => ({ risk: window.__office.facts.risk.text, d: window.__office.decision.why }));
  ok(/^BLOCKED: day stop hit/.test(rk.risk) && /risk: day stop/.test(rk.d), `equity from the extension trips the -$50 day stop: ${rk.risk}`);
  await h.screenshot({ path: path.join(shots, "08-harness-ledger.png") });
  await h.evaluate(() => localStorage.clear());
  await h.context().close();

  // ---------- 3. phone width ----------
  const m = await open(base, { width: 390, height: 844 }, 2);
  await m.waitForTimeout(8000);
  const sw = await m.evaluate(() => document.documentElement.scrollWidth);
  ok(sw <= 390, `no horizontal page scroll at 390px (${sw})`);
  await m.screenshot({ path: path.join(shots, "09-phone-390.png") });
  await m.context().close();

  ok(errors.length === 0, `no page errors${errors.length ? ": " + errors.slice(0, 5).join(" | ") : ""}`);
} catch (e) { ok(false, `crashed: ${e.stack || e.message}`); }
await browser.close(); srv.kill();
console.log(fails.length ? `\n${fails.length} FAILED` : "\nall checks passed");
process.exit(fails.length ? 1 : 0);
