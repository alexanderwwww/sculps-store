// Full simulation of lens in Chromium on live chart pages: open it (his toolbar press in CR_PERMS=real mode), wait for the read, check the
// glass, the path on his chart's own grid (asked of the chart object by the test itself), the tags, the call, the whales, then DRAG it by the
// rim and RESIZE it from a corner with the real mouse and check it re-reads and stays on the candles. Screenshots for a human eye.
//   node test/e2e.mjs EXT_DIR SHOTS_DIR [only]
import { chromium } from "playwright"; import fs from "node:fs"; import path from "node:path"; import os from "node:os"; import { execFileSync } from "node:child_process";
const [, , EXT0, SHOTS = "/tmp/lens-shots", ONLY] = process.argv, SFX = process.env.LENS_SFX || "";
fs.mkdirSync(SHOTS, { recursive: true });
const EXT = fs.mkdtempSync(path.join(os.tmpdir(), "lens ext ")); fs.cpSync(EXT0, EXT, { recursive: true });
const REAL = process.env.CR_PERMS === "real", man = JSON.parse(fs.readFileSync(path.join(EXT, "manifest.json")));
if (!REAL) { man.host_permissions.push("<all_urls>"); fs.writeFileSync(path.join(EXT, "manifest.json"), JSON.stringify(man)); }
else if (man.host_permissions.some(h => /all_urls|tradingview|kraken\.com|app\.hyperliquid/.test(h)) || !man.permissions.includes("activeTab")) { console.log("FAIL the release manifest asks for page hosts"); process.exit(1); }
const prof = fs.mkdtempSync(path.join(os.tmpdir(), "lens-prof-"));
const ctx = await chromium.launchPersistentContext(prof, { channel: "chromium", headless: true, viewport: { width: 1440, height: 900 },
  args: [`--disable-extensions-except=${EXT}`, `--load-extension=${EXT}`, ...(REAL ? ["--enable-unsafe-extension-debugging", "--remote-debugging-port=0"] : [])] });
let [sw] = ctx.serviceWorkers(); if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 });
const EXT_ID = new URL(sw.url()).host;
// the engine under test is the one in EXT, not whatever is published: the install's first update check is let finish, then its fetched engine
// is dropped and the check marked fresh (otherwise a published build, different in either direction, replaces the build being tested)
// LENS_PUBLISHED=<n>: the opposite check, an installed release must pick up published engine n by itself (rule 35)
const BUILD = process.env.LENS_PUBLISHED ? +process.env.LENS_PUBLISHED : +fs.readFileSync(path.join(EXT, "lens.js"), "utf8").match(/LENS_BUILD = (\d+)/)[1];
for (let i = 0; i < 40; i++) { if (await sw.evaluate(async () => !!(await chrome.storage.local.get("upd.checked"))["upd.checked"]).catch(() => false)) break; await new Promise(r => setTimeout(r, 250)); }
if (!process.env.LENS_PUBLISHED) await sw.evaluate(async b => { await chrome.storage.local.remove("engine"); const info = (await chrome.storage.local.get("upd.info"))["upd.info"] || {}; await chrome.storage.local.set({ "upd.checked": Date.now() + 864e5, "upd.info": { ...info, engine: b } }); }, BUILD);
let cdp = null;
if (REAL) {
  const [port, wsPath] = fs.readFileSync(path.join(prof, "DevToolsActivePort"), "utf8").split("\n");
  const ws = new WebSocket(`ws://127.0.0.1:${port}${wsPath}`); await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let n = 0; const waits = new Map(); ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && waits.has(m.id)) { waits.get(m.id)(m); waits.delete(m.id); } };
  cdp = (method, params = {}) => new Promise(r => { const id = ++n; waits.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
}
let fails = 0; const ok = (c, m) => { if (!c) fails++; console.log((c ? "  ok  " : "  FAIL ") + m); return c; };
const reachable = () => sw.evaluate(async () => { const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true }); try { await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: () => 1 }); return true; } catch (e) { return false; } });
async function openLens(page) {
  await page.bringToFront();
  if (REAL) {
    ok(!(await reachable()), "before the press lens cannot reach this page (activeTab only)");
    const t = await cdp("Target.getTargets", { filter: [{ type: "tab" }] }); const tab = t.result.targetInfos.filter(x => x.type === "tab" && x.url === page.url()).pop();
    const r = await cdp("Extensions.triggerAction", { id: EXT_ID, targetId: tab.targetId }); if (r.error) throw new Error("triggerAction: " + r.error.message);
  } else await sw.evaluate(async u => { const tabs = await chrome.tabs.query({}); const t = tabs.find(x => x.url === u) || tabs.find(x => x.active); await self.lens.open(t); }, page.url());
  let fr = null; for (let i = 0; i < 60 && !fr; i++) { fr = page.frames().find(f => f.url().includes("panel.html")); if (!fr) await page.waitForTimeout(250); }
  return fr;
}
const lastOf = fr => fr.evaluate(() => { const l = window.__lens && window.__lens.last; if (!l) return null; if (l.err && !l.res) return { err: l.err, reads: l.reads };
  const r = l.res; return JSON.parse(JSON.stringify({ name: r.name, tf: r.tf, group: r.group, N: r.N, n: r.found.matches.length, live: r.live, stale: r.stale, own: r.own, label: r.label,
    lastClosed: window.__lens.S.lastClosed, atr: r.analysis.atr, path: l.path && { n: l.path.n, steps: l.path.steps }, H: l.H, call: l.call, tags: l.tags, stat: l.stat, drawn: l.drawn, reads: l.reads,
    whales: l.whales && { of: l.whales.of, coin: l.whales.coin, longUsd: l.whales.longUsd, shortUsd: l.whales.shortUsd, nLong: l.whales.nLong, nShort: l.whales.nShort, err: l.whales.err, hft: l.whales.hft, good: l.whales.good },
    setups: l.setups && { err: l.setups.err, regime: l.setups.regime, window: l.setups.window, fired: !!l.setups.fired, armed: l.setups.armed, price: l.setups.price },
    rect: window.__lens.S.rect, card: (document.querySelector(".card")?.innerText || "") + "\n" + (document.querySelector(".det")?.textContent || ""), cardBox: (() => { const b = document.querySelector(".card")?.getBoundingClientRect(); return b && { w: b.width, h: b.height }; })() })); });
async function waitRead(fr, minReads = 1, needWhales = false) {
  await fr.waitForFunction(([m, w]) => { const l = window.__lens && window.__lens.last; return l && (l.err || (l.reads >= m && (!w || l.whales))); }, [minReads, needWhales], { timeout: 120000 }).catch(() => {});
  await fr.waitForTimeout(800); return lastOf(fr);
}
// the chart object's own answers, asked by the test (any frame): time under a page x, price at a page y, its pane
async function chartAsk(page, fn, arg) {
  for (const f of page.frames()) { const v = await f.evaluate(([src, a]) => { const api = [window.TradingViewApi, window.tradingViewApi].find(x => x && typeof x.activeChart === "function"); if (!api) return null;
      const c = api.activeChart(); return (0, eval)(src)(c, a, document); }, [fn.toString(), arg]).catch(() => null); if (v != null) return v; }
  return null;
}
const paneOf = page => chartAsk(page, (c, a, d) => { const p = d.querySelector(".chart-markup-table.pane") || d.querySelector(".chart-gui-wrapper"); if (!p) return null;
  let r = p.getBoundingClientRect(), ox = 0, oy = 0; try { for (let w = window; w !== w.top; w = w.parent) { const fe = w.frameElement; const q = fe.getBoundingClientRect(); ox += q.left + fe.clientLeft; oy += q.top + fe.clientTop; } } catch (_) {}
  const pr = c.getPanes()[0].getMainSourcePriceScale().getVisiblePriceRange(); return { left: r.left + ox, top: r.top + oy, width: r.width, height: r.height, from: pr.from, to: pr.to, bs: c.getTimeScale().barSpacing() }; });
const timeAt = (page, x) => chartAsk(page, (c, x) => { const v = c.getTimeScale().coordinateToTime(x); return v == null ? -1 : v * 1000; }, x);

async function check(name, url, want) {
  console.log(`\n${name}: ${url}`);
  const page = await ctx.newPage(); await page.goto(url, { waitUntil: "domcontentloaded", timeout: 60000 });
  if (want.prep) await want.prep(page);
  await page.waitForTimeout(want.settle || 9000);
  // TradingView's sale pop-up covers the chart (seen 30 Nov "Cyber Monday"): closed the way he would, before lens opens
  for (let k = 0; k < 3; k++) { const b = await page.$("[data-name='close'], button[aria-label='Close'], [class*='closeButton']"); if (!b) break; await b.click().catch(() => {}); await page.waitForTimeout(600); }
  // the details panel: hover the ⓘ on the rim (checked below)
  const fr = await openLens(page); if (!ok(fr, "the glass opened with its panel inside")) { await page.close(); return; }
  let L = await waitRead(fr, 1, !!want.group);
  await page.mouse.move(Math.max(80, L && L.rect ? L.rect.x - 200 : 300), 820);   // his mouse off the glass and the side panels
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(SHOTS, `${name}-open${SFX}.png`) });
  if (!ok(L && !L.err, `read: ${L && (L.err || `${L.name} ${L.tf}, ${L.N} candles under the glass, ${L.n} look-alikes`)}`)) { await page.close(); return; }
  ok(want.symbol.test(L.name), `market ${L.name} (want ${want.symbol})`); if (want.tf) ok(L.tf === want.tf, `timeframe ${L.tf}`); if (want.group) ok(L.group === want.group, `tested market ${L.group}`);
  ok(L.N >= 20 && L.N <= 200, `the candles under the glass: ${L.N}`);
  ok(new RegExp(`engine ${BUILD}\\b`).test(L.card), `the engine on screen is the one under test (engine ${BUILD})`);
  ok(!L.stale, `fresh candles (${L.label.slice(0, 90)})`);
  ok(L.tags && L.tags.list.length >= 1 && L.tags.trend && L.tags.trend.n >= 3, `named: ${L.tags.list.map(t => t.t).join(" | ")} · ${L.tags.trend.t}`);
  ok(L.call && /^(NO TRADE|SHORT|LONG)$/.test(L.call.side) && L.call.reason, `call: ${L.call.side} — ${String(L.call.reason).slice(0, 140)}`);
  if (L.call.side !== "NO TRADE") ok(L.call.from === "edge-lab bear shorts" && L.call.stop > L.call.entry, "a SHORT comes only from a tested setup, stop above entry");
  // the path: drawn only with 8+ look-alikes, on his chart's own grid
  if (L.path) {
    ok(L.path.n >= 8 && L.path.steps.length === L.H, `path: median of ${L.path.n} look-alikes, ${L.H} candles`);
    ok(L.path.steps.every(s => s.h >= Math.max(s.o, s.c) - 1e-9 && s.l <= Math.min(s.o, s.c) + 1e-9 && s.lo <= s.hi), "every drawn candle is a real candle (high above, low below the body; band low <= high)");
    ok(Math.abs(L.path.steps[0].o - L.lastClosed.c) < 1e-6 * L.lastClosed.c, "the path starts at the last closed candle's close");
    if (want.chart) {
      ok(L.drawn && L.drawn.mode === "chart", `drawn on the chart's own grid (${L.drawn && L.drawn.mode})`);
      const pn = await paneOf(page);
      // x of the path's anchor = the last closed candle under the chart's own time axis; y = the chart's own price at that height
      const t = await timeAt(page, L.drawn.x0 + L.rect.x - pn.left);
      ok(t === L.lastClosed.t, `anchor x lands on the last closed candle (chart says ${t > 0 ? new Date(t).toISOString().slice(11, 16) : t}, read ${new Date(L.lastClosed.t).toISOString().slice(11, 16)} UTC)`);
      const yPrice = pn.to - (L.drawn.yLast + L.rect.y - pn.top) / pn.height * (pn.to - pn.from);
      ok(Math.abs(yPrice - L.lastClosed.c) <= (pn.to - pn.from) / pn.height * 1.5, `anchor y = the chart's price there: ${yPrice.toFixed(2)} vs close ${L.lastClosed.c} (±1.5 px)`);
      ok(Math.abs(L.drawn.bs - pn.bs) < 1e-6, `candle spacing = the chart's own (${pn.bs.toFixed(2)} px)`);
    }
  } else { ok(/No path|Drag the glass|no path/.test(L.card), `no path, said plainly on the card: ${L.card.split("\n").find(x => /path|Path|Drag/.test(x))}`);
    ok(L.drawn && L.drawn.mode === "message" && /No path|No room/.test(L.drawn.text), `and on the glass's empty side: "${L.drawn && L.drawn.text}"`); }
  if (L.stat) ok(L.stat.n > 0 && L.stat.base > 0 && L.stat.pass === false && (!L.path || /chance/.test(L.card)), `measured on unseen charts: ${L.stat.key} h${L.stat.h}: right ${(L.stat.hit * 100).toFixed(0)}% vs ${(L.stat.base * 100).toFixed(0)}% chance, pass ${L.stat.pass}`);
  if (want.group) {
    ok(L.whales && !L.whales.err && L.whales.of >= 10, `whales: ${L.whales && (L.whales.err || `${L.whales.coin} short $${(L.whales.shortUsd / 1e6).toFixed(1)}M (${L.whales.nShort}) vs long $${(L.whales.longUsd / 1e6).toFixed(1)}M (${L.whales.nLong}) of ${L.whales.of}; ${L.whales.hft} high-turnover left out of ${L.whales.good}`)}`);
    ok(/Whales/.test(L.card), "the whale line is on the card");
  }
  if (want.group === "BTC" && L.live) {
    await fr.waitForFunction(() => window.__lens.last && window.__lens.last.setups, null, { timeout: 60000 }).catch(() => {}); L = await lastOf(fr);
    ok(L.setups && !L.setups.err && L.setups.regime, `BTC setups read live: regime a ${L.setups && L.setups.regime && L.setups.regime.a}, b ${L.setups && L.setups.regime && L.setups.regime.b}, e ${L.setups && L.setups.regime && L.setups.regime.e}; fired ${L.setups && L.setups.fired}`);
    // independent: bearnow.py (Python, its own Hyperliquid read) must say the same regimes
    try { const out = execFileSync("python3", [path.resolve(path.dirname(new URL(import.meta.url).pathname), "../../supercomputer/hlscalp/bearnow.py")], { encoding: "utf8", timeout: 120000 });
      const bn = JSON.parse(out.slice(out.indexOf("{"))); for (const k of ["a", "b", "e"]) ok(bn.regimes[k] === L.setups.regime[k], `regime ${k}: lens ${L.setups.regime[k]} = bearnow.py ${bn.regimes[k]}`);
    } catch (e) { ok(false, "bearnow.py cross-check: " + String(e.message).slice(0, 120)); }
  }
  { const ib = await page.evaluate(() => { const b = document.querySelector("#lens-root .info").getBoundingClientRect(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; });
    await page.mouse.move(ib.x, ib.y); await page.waitForTimeout(700);
    ok(await fr.evaluate(() => document.getElementById("app").classList.contains("open") && getComputedStyle(document.querySelector(".det")).opacity === "1"), "hovering the ⓘ on the rim opens the details");
    await page.screenshot({ path: path.join(SHOTS, `${name}-details${SFX}.png`) }); await page.mouse.move(5, 450); await page.waitForTimeout(600);
    ok(await fr.evaluate(() => !document.getElementById("app").classList.contains("open")), "leaving it closes them"); }
  ok(L.cardBox && L.cardBox.w <= L.rect.w - 30, `the card fits inside the glass (${Math.round(L.cardBox.w)} of ${Math.round(L.rect.w)} px)`);
  // the glass itself: visible, rounded, clear in the middle
  const g = await page.evaluate(() => { const h = document.getElementById("lens-root"); if (!h) return null; const r = h.getBoundingClientRect(), cs = getComputedStyle(h);
    const bf = [...h.querySelectorAll("*")].map(e => getComputedStyle(e).backdropFilter).filter(v => v && v !== "none");
    return { r: { x: r.x, y: r.y, w: r.width, h: r.height }, radius: cs.borderRadius, op: cs.opacity, pe: cs.pointerEvents, backdrop: bf, rim: !!h.querySelector(".rim"), ring: !!h.querySelector(".ring") }; });
  ok(g && g.op === "1" && g.radius === "28px" && g.pe === "none" && g.rim && g.ring && g.backdrop.length === 0, `clear glass on screen, an edge of light and no material (backdrop filters: ${g && g.backdrop.length}): ${JSON.stringify(g && { radius: g.radius, op: g.op })}`);
  if (want.chart) {
    const pn = await paneOf(page), gx = { l: g.r.x, r: g.r.x + g.r.w, t: g.r.y, b: g.r.y + g.r.h };
    ok(gx.l >= pn.left - 1 && gx.r <= pn.left + pn.width + 1 && gx.t >= pn.top - 1 && gx.b <= pn.top + pn.height + 1, `the glass stays on the chart pane (glass ${Math.round(gx.l)}-${Math.round(gx.r)} x ${Math.round(gx.t)}-${Math.round(gx.b)}, pane ${Math.round(pn.left)}-${Math.round(pn.left + pn.width)} x ${Math.round(pn.top)}-${Math.round(pn.top + pn.height)}): never over the price scale or side panels`);
    const lastX = L.drawn ? L.drawn.x0 : null;
    if (lastX != null) ok((L.rect.w - lastX) / L.rect.w >= 0.40, `the empty side of the glass (right of the last closed candle) is ${Math.round((L.rect.w - lastX) / L.rect.w * 100)}% of its width (>= 40%)`);
    ok(pn.bs >= 12, `candles ${pn.bs.toFixed(1)} px apart on his chart (>= 12 px, readable)`);
  }
  // the chart under the glass still takes his clicks (the glass passes them through except its rim)
  const under = await page.evaluate(([x, y]) => { const e = document.elementFromPoint(x, y); return e ? (e.closest("#lens-root") ? "lens" : e.tagName) : null; }, [g.r.x + g.r.w / 2, g.r.y + g.r.h / 2]);
  ok(under !== "lens", `a click in the middle of the glass reaches the chart (${under})`);
  // DRAG by the top rim with the real mouse: left 140 px, down 30
  const reads0 = L.reads, r0 = L.rect;
  await page.mouse.move(g.r.x + g.r.w / 2, g.r.y + 7); await page.mouse.down();
  for (let k = 1; k <= 10; k++) await page.mouse.move(g.r.x + g.r.w / 2 - 14 * k, g.r.y + 7 + 3 * k);
  await page.screenshot({ path: path.join(SHOTS, `${name}-dragging${SFX}.png`) });
  await page.mouse.up();
  L = await waitRead(fr, reads0 + 1);
  ok(L && L.rect && r0.x - L.rect.x >= 100 && L.rect.y >= r0.y - 1, `dragged by the rim: (${Math.round(r0.x)},${Math.round(r0.y)}) -> (${L && Math.round(L.rect.x)},${L && Math.round(L.rect.y)}) (kept inside the pane)`);
  ok(L && L.reads > reads0, `re-read after the drag (${L && L.reads} reads)`);
  // RESIZE from the bottom-right corner: +160 wide, +60 tall -> more room on the right = a longer path
  const g2 = await page.evaluate(() => { const r = document.getElementById("lens-root").getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height }; });
  const H0 = L.H, reads1 = L.reads;
  await page.mouse.move(g2.x + g2.w - 6, g2.y + g2.h - 6); await page.mouse.down();
  for (let k = 1; k <= 10; k++) await page.mouse.move(g2.x + g2.w - 6 + 16 * k, g2.y + g2.h - 6 + 6 * k);
  await page.mouse.up();
  L = await waitRead(fr, reads1 + 1);
  ok(L && L.rect.w > g2.w + 20 && L.rect.h >= g2.h, `resized from the corner: ${Math.round(g2.w)}x${Math.round(g2.h)} -> ${L && Math.round(L.rect.w)}x${L && Math.round(L.rect.h)} (kept inside the pane)`);
  if (want.chart) { const pn = await paneOf(page); ok(L.rect.x + L.rect.w <= pn.left + pn.width + 1 && L.rect.y + L.rect.h <= pn.top + pn.height + 1, "after the resize the glass is still on the pane"); }
  if (want.chart && L && L.drawn && L.drawn.mode === "message") ok(/No path|No room/.test(L.drawn.text), `after the drag and resize the glass still says why there is no path: "${L.drawn.text}"`);
  if (want.chart && L && L.drawn && L.drawn.mode === "chart") {
    ok(L.H >= Math.min(50, H0), `room for ${L.H} candles now (was ${H0})`);
    const pn = await paneOf(page), t = await timeAt(page, L.drawn.x0 + L.rect.x - pn.left);
    ok(t === L.lastClosed.t, "after the drag and resize the path is still anchored on the last closed candle");
  }
  await page.waitForTimeout(1200); await page.screenshot({ path: path.join(SHOTS, `${name}-final${SFX}.png`) });
  // clip of the glass alone, for a close look
  const gb = await page.evaluate(() => { const r = document.getElementById("lens-root").getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; });
  await page.screenshot({ path: path.join(SHOTS, `${name}-glass${SFX}.png`), clip: { x: Math.max(0, gb.x - 20), y: Math.max(0, gb.y - 20), width: Math.min(1440 - Math.max(0, gb.x - 20), gb.width + 40), height: Math.min(900 - Math.max(0, gb.y - 20), gb.height + 40) } });
  // Esc closes it
  await page.keyboard.press("Escape"); await page.waitForTimeout(700);
  ok(!(await page.evaluate(() => !!document.getElementById("lens-root"))), "Esc closes the glass");
  await page.close();
}
const setRes = res => async page => { await page.waitForTimeout(9000); for (const f of page.frames()) { const d = await f.evaluate(r => { const a = window.tradingViewApi; if (!a || !a.activeChart) return false; a.activeChart().setResolution(r); return true; }, res).catch(() => false); if (d) break; } await page.waitForTimeout(3000); };
const CASES = [
  ["tradingview-nq-15m", "https://www.tradingview.com/chart/?symbol=CME_MINI%3ANQ1!&interval=15", { symbol: /NQ/, tf: "15m", group: "NQ", chart: true }],
  ["tradingview-gold-5m", "https://www.tradingview.com/chart/?symbol=COMEX%3AGC1!&interval=5", { symbol: /GC/, tf: "5m", group: "GOLD", chart: true }],
  ["tradingview-btc-15m", "https://www.tradingview.com/chart/?symbol=BINANCE%3ABTCUSDT&interval=15", { symbol: /BTC/, tf: "15m", group: "BTC", chart: true }],
  ["hyperliquid-btc-15m", "https://app.hyperliquid.xyz/trade/BTC", { symbol: /BTC/, tf: "15m", group: "BTC", chart: true, prep: setRes("15") }],
];
for (const [name, url, want] of CASES) { if (ONLY && !name.includes(ONLY)) continue; try { await check(name, url, want); } catch (e) { ok(false, `${name} crashed: ${e.message}`); } }
await ctx.close();
console.log(fails ? `\n${fails} FAILED` : "\nALL OK"); process.exit(fails ? 1 : 0);
