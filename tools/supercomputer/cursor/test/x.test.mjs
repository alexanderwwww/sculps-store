// Build 857 units: the trading windows against schedule.py itself, the X Scalper port's Pine semantics, the served page
// agent manager and the self-update core, on a mocked Chrome.   node --test test/x.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { windows, hms } from "../src/lib/sched.js";
import { createAgents } from "../src/bg/agents.js";
import { createUpdater } from "../src/bg/updater.js";
import { xscalper } from "../../pine/xscalper.js";
const HERE = dirname(fileURLToPath(import.meta.url)), SC = join(HERE, "../..");

test("trading windows = schedule.py now() at 2,000+ moments over two weeks (Athens time, Mon-Fri, past midnight)", () => {
  const sched = JSON.parse(readFileSync(join(SC, "schedule.json"), "utf8"));
  const t0 = Date.UTC(2026, 10, 22, 0, 0), times = []; for (let t = t0; t < t0 + 14 * 86400e3; t += 7 * 60e3 + 13e3) times.push(t);
  const py = JSON.parse(execFileSync("python3", ["-I", "-c", `import json,sys,runpy,datetime as dt
g=runpy.run_path(sys.argv[1]); ts=json.loads(sys.stdin.read()); out=[]
for t in ts:
  d=dt.datetime.fromtimestamp(t/1000, g['TZ']); out.append([g['now'](d)['on'], g['now'](d)['name'], g['now'](d,'NASDAQ')['on'], g['now'](d,'NASDAQ')['name']])
print(json.dumps(out))`, join(SC, "schedule.py")], { input: JSON.stringify(times) }).toString());
  let bad = 0;
  times.forEach((t, i) => { const [c, n] = windows(sched.MARKETS, sched.NQ, t); const p = py[i];
    if (c.on !== p[0] || (c.on && c.name !== p[1]) || n.on !== p[2] || (n.on && n.name !== p[3])) bad++; });
  assert.equal(bad, 0, `${bad} of ${times.length} moments differ from schedule.py`);
  for (const w of windows(sched.MARKETS, sched.NQ, Date.UTC(2026, 10, 24, 12, 0))) assert.ok(w.on ? w.left > 0 : w.in > 0, "a window is either running with time left or counting down");
  assert.equal(hms(3725), "1:02:05"); assert.equal(hms(65), "01:05");
});

const bars = (() => { let p = 100; const b = []; for (let i = 0; i < 600; i++) { const o = p; p += Math.sin(i / 15) * 0.8 + Math.cos(i / 7) * 0.3; b.push({ t: i * 60000, o, h: Math.max(o, p) + 0.3, l: Math.min(o, p) - 0.3, c: p, v: 100 + (i % 7) }); } return b; })();
test("X Scalper port keeps Pine's seeds: ATR = SMA of the first 14 TR, EMA = SMA of the first n, bands from bar 50", () => {
  const r = xscalper(bars);
  const tr = bars.map((b, i) => (i ? Math.max(b.h - b.l, Math.abs(b.h - bars[i - 1].c), Math.abs(b.l - bars[i - 1].c)) : b.h - b.l));
  assert.equal(r.rows[12].atr, null); assert.ok(Math.abs(r.rows[13].atr - tr.slice(0, 14).reduce((a, b) => a + b) / 14) < 1e-12);
  assert.ok(Math.abs(r.rows[14].atr - (r.rows[13].atr * 13 + tr[14]) / 14) < 1e-12);
  assert.equal(r.rows[6].fast, null); assert.ok(Math.abs(r.rows[7].fast - r.rows.slice(0, 8).reduce((a, x) => a + x.kal, 0) / 8) < 1e-12);
  assert.equal(r.rows[48].mid, null); assert.ok(r.rows[49].mid !== null && r.rows[49].obTop > r.rows[49].obBot && r.rows[49].osTop > r.rows[49].osBot);
  assert.ok(r.signals.length >= 4, "signals on a wave");
  for (let i = 1; i < r.signals.length; i++) assert.notEqual(r.signals[i].side, r.signals[i - 1].side, "flips alternate");
  for (const s of r.signals) assert.ok(s.side === "BUY" ? s.tp > s.entry && s.sl < s.entry : s.tp < s.entry && s.sl > s.entry);
  assert.ok(r.marks.some((m) => m.kind === "R") && r.marks.some((m) => m.kind === "TP"));
  assert.deepEqual(r.last, { side: r.signals.at(-1).side, entry: r.signals.at(-1).entry });
  // no volume on the page: every bar counts as 1 (= the plain average)
  const nv = xscalper(bars.map(({ v, ...b }) => b)), sma = bars.slice(0, 50).reduce((a, b) => a + b.c, 0) / 50;
  assert.ok(Math.abs(nv.rows[49].mid - sma) < 1e-9);
});

// ---- a mocked Chrome with tabs ----
function chromeMock(tabs) {
  const calls = [];
  return { calls, tabs: { query: async () => tabs.map((t) => ({ ...t })), reload: async (id) => { calls.push(["reload", id]); } },
    storage: { local: { d: {}, async get(k) { return Object.fromEntries(k.map((x) => [x, this.d[x]])); }, async set(o) { Object.assign(this.d, o); }, async remove(k) { delete this.d[k]; } } },
    runtime: {} };
}
const TABS = [{ id: 1, url: "https://www.youtube.com/watch?v=x", active: true }, { id: 2, url: "https://pro.kraken.com/app/trade/btc-usd" }, { id: 3, url: "https://www.tradingview.com/chart/" }, { id: 4, url: "https://news.example.com/" }];
const served = (v) => async (u) => ({ json: async () => ({ v, matches: ["pro.kraken.com", "www.tradingview.com"], js: `agent.js?v=${v}` }), text: async () => `AGENT${v}` });

test("page agent: injected into the trading tabs only; a new version reloads background tabs, swaps the front one in place", async () => {
  const ch = chromeMock(TABS), ev = [];
  let fetchFn = served(1);
  const A = createAgents({ chrome: ch, cdp: async (id, m, p) => { ev.push([id, p.expression]); return {}; }, base: "https://w/x", fetchFn: (...a) => fetchFn(...a), cfg: () => ({ chart: true }) });
  const s1 = await A.check(true);
  assert.equal(s1.v, 1); assert.deepEqual(ev.map((e) => e[0]), [2, 3], "Kraken and TradingView only, never YouTube or a news page");
  assert.ok(ev[0][1].startsWith('window.__scxCfg = {"chart":true};') && ev[0][1].endsWith("AGENT1"), "the switches go in front of the served code");
  // v2 with Alex watching YouTube: both trading tabs are in the background -> reloaded; nothing touches tab 1
  fetchFn = served(2); const s2 = await A.check(true);
  assert.equal(s2.v, 2); assert.deepEqual(ch.calls, [["reload", 2], ["reload", 3]]);
  // the page loads -> v2 injected
  ev.length = 0; A.onUpdated(3, { status: "complete" }, TABS[2]); await new Promise((r) => setTimeout(r, 5));
  assert.deepEqual(ev.map((e) => e[0]), [3]); assert.ok(ev[0][1].endsWith("AGENT2"));
  // v3 with the TradingView tab in front and quiet on: swapped in place, not reloaded
  TABS[0].active = false; TABS[2].active = true; ch.calls.length = 0; ev.length = 0; fetchFn = served(3);
  await A.check(true);
  assert.deepEqual(ch.calls, [["reload", 2]]); assert.deepEqual(ev.map((e) => e[0]), [3]);
  TABS[0].active = true; TABS[2].active = false;
  // a page with a TradingView chart frame outside the list is adopted
  ev.length = 0; await A.adopt(TABS[3]); assert.deepEqual(ev.map((e) => e[0]), [4]);
  ev.length = 0; await A.reinject(); assert.deepEqual(ev.map((e) => e[0]).sort(), [2, 3, 4]);
});

test("self-update: no helper = waits; helper = installs the new build and reloads; a refusal is remembered, no reload", async () => {
  const ch = chromeMock([]), native = []; let helperOk = false, answer = { ok: true, backup: "b" }, reloads = 0;
  ch.runtime.sendNativeMessage = async (name, m) => { native.push([name, m]); if (!helperOk) throw new Error("Specified native messaging host not found."); return m.type === "ping" ? { ok: true } : answer; };
  const config = { build: "857", updateUrl: "https://w/x/ext/version.json", hostName: "com.supercomputer.x.updater" };
  const fetchFn = async () => ({ json: async () => ({ build: "858", zip: "supercomputer-x-build-858.zip", sha256: "ab".repeat(32) }) });
  const U = createUpdater({ chrome: ch, config, fetchFn, reload: () => reloads++ });
  let s = await U.check(true); assert.equal(s.helper, false); assert.match(s.error, /not installed/); assert.equal(reloads, 0);
  helperOk = true; s = await U.check(true); assert.equal(s.installing, "858");
  const up = native.find((n) => n[1].type === "update")[1];
  assert.deepEqual(up, { type: "update", build: "858", from: "857", url: "https://w/x/ext/supercomputer-x-build-858.zip", sha256: "ab".repeat(32) });
  await new Promise((r) => setTimeout(r, 400)); assert.equal(reloads, 1); assert.equal(ch.storage.local.d.upd.to, "858");
  answer = { ok: false, error: "the zip failed its SHA-256 check", restored: false }; delete ch.storage.local.d.upd;
  s = await U.check(true); assert.match(s.error, /SHA-256/); await new Promise((r) => setTimeout(r, 400)); assert.equal(reloads, 1);
  s = await U.check(false); assert.match(s.error, /failed an hour ago/, "a refused build is not retried in a loop");
  const busyU = createUpdater({ chrome: chromeMock([]), config, fetchFn, busy: () => true, reload: () => reloads++ });
  assert.match((await busyU.check(true)).error, /order is in flight/);
  // after the reload the new core sees it was an update
  const ch2 = chromeMock([]); ch2.storage.local.d.upd = { from: "857", to: "858", at: Date.now() };
  const U2 = createUpdater({ chrome: ch2, config: { ...config, build: "858" } }); const j = await U2.started();
  assert.equal(j.ok, true); assert.equal(ch2.storage.local.d.upd, undefined);
});

import { tfOf, sourceFor, aggregate } from "../../pine/tf.js";
test("every chart timeframe maps to a real source interval (Hyperliquid, GeckoTerminal), aggregated when missing", () => {
  const HL = ["1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "8h", "12h", "1d", "3d", "1w", "1M"].map((iv) => { const m = iv.match(/^(\d+)([mhdwM])$/); return { iv, unit: m[2], n: +m[1] }; });
  const GT = [["minute", 1, "m"], ["minute", 5, "m"], ["minute", 15, "m"], ["hour", 1, "h"], ["hour", 4, "h"], ["hour", 12, "h"], ["day", 1, "d"]].map(([p, n, unit]) => ({ iv: `${p}/${n}`, unit, n }));
  const want = { "1": ["1m", false], "5": ["5m", false], "15": ["15m", false], "45": ["15m", true], "60": ["1h", false], "180": ["1h", true], "240": ["4h", false], "D": ["1d", false], "1D": ["1d", false], "2D": ["1d", true], "W": ["1w", false], "1W": ["1w", false], "M": ["1M", false], "3M": ["1M", true] };
  for (const [r, [iv, agg]] of Object.entries(want)) { const s = sourceFor(tfOf(r), HL); assert.equal(s.iv, iv, r); assert.equal(s.agg, agg, r); }
  const gtWant = { "1": "minute/1", "5": "minute/5", "15": "minute/15", "30": "minute/15", "60": "hour/1", "240": "hour/4", "D": "day/1", "W": "day/1", "M": "day/1" };
  for (const [r, iv] of Object.entries(gtWant)) assert.equal(sourceFor(tfOf(r), GT).iv, iv, `gecko ${r}`);
  assert.equal(sourceFor(tfOf("30S"), HL), null, "seconds: no public source (the chart's own data is used)");
  // aggregation: 1d -> weekly starts Monday, monthly = calendar months
  const days = []; for (let t = Date.UTC(2026, 0, 1); t < Date.UTC(2026, 3, 1); t += 864e5) days.push({ t, o: t % 7, h: 10 + (t / 864e5) % 5, l: 1, c: 2, v: 1 });
  const wk = aggregate(days, tfOf("W"));
  assert.ok(wk.slice(1).every((b) => new Date(b.t).getUTCDay() === 1), "weeks start Monday 00:00 UTC");
  assert.equal(wk[1].v, 7); assert.equal(wk[0].t, Date.UTC(2025, 11, 29));
  const mo = aggregate(days, tfOf("M")); assert.deepEqual(mo.map((b) => new Date(b.t).toISOString().slice(0, 10)), ["2026-01-01", "2026-02-01", "2026-03-01"]);
  assert.deepEqual(mo.map((b) => b.v), [31, 28, 31]);
  const q45 = aggregate([0, 1, 2, 3, 4, 5].map((i) => ({ t: i * 900e3, o: i, h: i + 1, l: i - 1, c: i + 0.5, v: 2 })), tfOf("45"));
  assert.deepEqual(q45.map((b) => [b.o, b.h, b.l, b.c, b.v]), [[0, 3, -1, 2.5, 6], [3, 6, 2, 5.5, 6]]);
});
