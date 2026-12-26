// The watcher's own code (feed, store, core, query parsing), driven in Node with node:sqlite standing in for the
// Durable Object's SQLite and fake sockets fed with REAL messages captured live (engine/test/fixtures).
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { Feed } from "../src/feed.js";
import { Store } from "../src/store.js";
import { WatchCore, watcherSettings } from "../src/core.js";
import { parseQuery } from "../src/api.js";

const F = JSON.parse(fs.readFileSync(new URL("../../engine/test/fixtures/live-2026-11-21.json", import.meta.url)));
const ENGINE = JSON.parse(fs.readFileSync(new URL("../../engine/settings.json", import.meta.url)));
const OVER = JSON.parse(fs.readFileSync(new URL("../settings.json", import.meta.url)));

const sqlite = () => { const db = new DatabaseSync(":memory:"); return (q, ...a) => db.prepare(q).all(...a); };

class FakeWs {
  constructor(url) { this.url = url; this.sent = []; this.l = {}; this.closed = false; }
  addEventListener(t, f) { (this.l[t] ||= []).push(f); }
  send(s) { this.sent.push(JSON.parse(s)); }
  close() { this.closed = true; }
  fire(t, ev) { for (const f of this.l[t] || []) f(ev); }
  msg(o) { this.fire("message", { data: JSON.stringify(o) }); }
}
function clock(t0 = 1795296072000) { const c = { t: t0, timers: [] }; c.now = () => c.t; c.timer = (f, ms) => c.timers.push({ at: c.t + ms, f }); c.run = () => { const due = c.timers.filter((x) => x.at <= c.t); c.timers = c.timers.filter((x) => x.at > c.t); due.forEach((x) => x.f()); }; return c; }
const flush = () => new Promise((r) => setImmediate(r));

test("feed: opens, counts, reconnects after a close with back-off, recycles a silent socket, forced reconnect, ping", async () => {
  const c = clock(), socks = [];
  const f = new Feed({ name: "x", url: "wss://x", connect: async (u) => { const w = new FakeWs(u); socks.push(w); return w; }, onOpen: (ff) => ff.send({ sub: 1 }), onMessage: () => {}, silenceSec: 60, pingSec: 30, ping: { method: "ping" }, now: c.now, timer: c.timer });
  await f.check(); assert.equal(f.state, "open"); assert.deepEqual(socks[0].sent, [{ sub: 1 }]);
  socks[0].msg({ a: 1 }); assert.equal(f.msgs, 1);
  socks[0].fire("close", { code: 1006 }); assert.equal(f.state, "closed"); assert.equal(f.closes, 1);
  c.t += 1000; c.run(); await flush(); assert.equal(f.state, "open"); assert.equal(f.opens, 2);
  socks[0].msg({ late: 1 }); assert.equal(f.msgs, 1, "a message on the old socket is ignored");
  c.t += 31000; f.check(); assert.deepEqual(socks[1].sent.at(-1), { method: "ping" });
  c.t += 61000; f.check(); assert.equal(f.state, "closed"); assert.match(f.lastClose.why, /silent/);
  c.t += 2000; await f.check(); assert.equal(f.state, "open"); assert.equal(f.opens, 3);
  await f.reconnect("test"); assert.equal(f.opens, 4); assert.equal(f.forced, 1); assert.equal(socks[2].closed, true);
  const bad = new Feed({ name: "b", url: "wss://b", connect: async () => { throw new Error("refused"); }, onMessage: () => {}, now: c.now, timer: c.timer });
  await bad.check(); assert.equal(bad.state, "closed"); assert.match(bad.lastClose.why, /refused/); assert.equal(bad.backoff, 2000);
});

test("store: events with outcomes, filters, retention", () => {
  const st = new Store(sqlite());
  const base = { asset: "BTC", side: "buy", sizeUsd: 1e6, wallet: "0xa", nickname: "Whale #1", source: "hyperliquid", price: 100, raw: null };
  const ids = [1, 2, 3].map((i) => st.addEvent({ ...base, ts: 1795296000000 + i * 1000 }, 1, 100));
  st.setOutcome(ids[0], 60, 12.34, 1); st.setOutcome(ids[0], 300, -5, 2);
  const ev = st.events({ since: 0 });
  assert.equal(ev.length, 3); assert.deepEqual(ev[0].outcome, { 60: { retBps: 12.3, hit: true }, 300: { retBps: -5, hit: false } });
  assert.equal(st.events({ after: ids[1] }).length, 1); assert.equal(st.events({ asset: "eth" }).length, 0);
  assert.equal(st.sql("SELECT done FROM events WHERE id = ?", ids[0])[0].done, 3);
  st.prune({ maxRows: 2, maxDays: 14, now: 1795296010000 }); assert.equal(st.totalEvents(), 2);
  st.prune({ maxRows: 10, maxDays: 0, now: 1795296010000 }); assert.equal(st.totalEvents(), 0);
  st.set("k", { a: 1 }); assert.deepEqual(st.get("k"), { a: 1 });
});

function makeCore(store, c, socks, seed, fixed = { "hyperliquid:BTC": 50000 }) {
  const S = watcherSettings(ENGINE, OVER);
  S.thresholds = { ...S.thresholds, fixedUsd: fixed }; // a fixed cut so the fixture fires at once
  return new WatchCore({ settings: S, store, now: c.now, timer: c.timer, seed,
    connect: async (u) => { const w = new FakeWs(u); socks[u] = w; return w; },
    http: { discoverMarkets: async (a) => ({ assets: Object.fromEntries(Object.entries(a).map(([k, v]) => [k, { ...v }])), missing: [] }),
      getJson: async () => ({ result: {}, history: [] }), postJson: async () => ({ marginSummary: { accountValue: "123456" }, assetPositions: [] }) } });
}

test("core: real Hyperliquid trades -> stored events with stable nicknames, outcomes at +1m/+5m, wallet scores, survives a restart", async () => {
  const sql = sqlite(), c = clock(), socks = {};
  const taker = "0x7c0b57"; // the 2.31425 BTC taker seller in the fixture (engine parsers test)
  const full = F.hl_trades.data.find((t) => t.users.some((u) => u.startsWith(taker))).users.find((u) => u.startsWith(taker));
  const seed = { registry: { next: 8, wallets: { [full]: { address: full, nickname: "Whale #7", chain: "hyperliquid", sizeUsd: 5e6, positions: {}, moves: 0, movedUsd: 0, sources: [] } } } };
  const store = new Store(sql);
  const core = makeCore(store, c, socks, seed);
  await core.start();
  assert.deepEqual(core.feeds.map((f) => f.name), ["hyperliquid", "kraken-spot", "kraken-futures", "bitcoin", "xrpl", "ethereum"]);
  const hl = socks["wss://api.hyperliquid.xyz/ws"];
  assert.ok(hl.sent.some((m) => m.subscription?.coin === "xyz:NVDA") && hl.sent.some((m) => m.subscription?.coin === "BTC"));
  const got = []; core.subscribe((e) => got.push(e));
  hl.msg(F.hl_trades);
  const sell = got.find((e) => e.wallet === full && e.side === "sell");
  assert.ok(sell, "the 2.31 BTC taker sell fired"); assert.equal(sell.nickname, "Whale #7"); assert.ok(sell.id > 0);
  assert.equal(store.events({ since: 0 }).find((e) => e.id === sell.id).nickname, "Whale #7");
  assert.equal(core.SC.pending.filter((p) => p.ev === sell.id).length, 4);
  // price 1 minute later is LOWER: the sell was right at +1m; price at +5m HIGHER: wrong at +5m
  const at = (dt, px) => { c.t = sell.ts + dt; hl.msg({ channel: "trades", data: [{ coin: "BTC", side: "B", px: String(px), sz: "0.001", time: c.t, hash: "0x0", tid: dt, users: ["0x1", "0x2"] }] }); };
  at(60e3, 60000); at(61e3, 60000); await core.tick();
  let row = store.events({ since: 0 }).find((e) => e.id === sell.id);
  assert.ok(row.outcome[60].hit); assert.ok(Math.abs(row.outcome[60].retBps - -Math.log(60000 / sell.price) * 1e4) < 0.1);
  at(300e3, 61000); at(301e3, 61000); await core.tick();
  row = store.events({ since: 0 }).find((e) => e.id === sell.id);
  assert.equal(row.outcome[300].hit, false);
  const w = core.whales({ h: 60, sort: "score" }).whales.find((x) => x.address === full);
  assert.equal(w.nickname, "Whale #7"); assert.equal(w.scores[60].n, 1); assert.equal(w.scores[60].hitRate, 1); assert.equal(w.scores[300].hitRate, 0);
  assert.equal(core.R.get(full).sizeUsd, 2 * 123456, "sized from clearinghouseState, main + xyz dex");
  const h = core.health();
  assert.equal(h.feeds.hyperliquid.open, true); assert.ok(h.events.total >= 1); assert.equal(h.outcomesSettled[60] >= 1, true);
  // restart on the same SQLite: same nicknames, scores and pending checks come back
  const nicks = Object.fromEntries([...core.R.w.values()].map((r) => [r.address, r.nickname]));
  const pend = core.SC.pending.length;
  const core2 = makeCore(new Store(sql), c, {}, { registry: { next: 1, wallets: {} } });
  await core2.start();
  for (const [a, n] of Object.entries(nicks)) assert.equal(core2.R.get(a).nickname, n);
  assert.equal(core2.SC.report(`wallet:${full}`)[60].n, 1); assert.equal(core2.SC.pending.length, pend);
  assert.equal(core2.store.get("restarts"), 1);
  assert.ok(core2.P.last("BTC"), "prices reloaded from SQLite");
  // a new wallet after the restart gets the next number, never a reused one
  const before = core2.R.next;
  core2.emit({ ts: c.t, asset: "BTC", side: "buy", sizeUsd: 1e6, price: 61000, wallet: "0xNEW", source: "hyperliquid", raw: { id: "z" } });
  assert.equal(core2.R.get("0xnew").nickname, `Whale #${before}`);
});

test("core: Kraken spot + futures prints and XRPL / ETH / BTC messages go through the engine parsers", async () => {
  const c = clock(), socks = {};
  const core = makeCore(new Store(sqlite()), c, socks, {}, { "kraken-spot:BTC": 1, "kraken-futures:BTC": 1, "xrpl:XRP": 1, "ethereum:USDC": 1, "ethereum:USDT": 1, "bitcoin:BTC": 1, "ethereum:ETH": 1 });
  await core.start();
  const got = []; core.subscribe((e) => got.push(e));
  core.P.set("BTC", 60000, c.t); core.P.set("XRP", 0.93, c.t); core.P.set("ETH", 1700, c.t);
  socks["wss://ws.kraken.com/v2"].msg(F.kraken_spot);
  socks["wss://futures.kraken.com/ws/v1"].msg({ feed: "trade", product_id: "PF_XBTUSD", uid: "u1", side: "buy", type: "fill", time: c.t, qty: 2, price: 60000, seq: 1 });
  socks["wss://s1.ripple.com"].msg(F.xrpl);
  socks["wss://mempool.space/api/v1/ws"].msg(F.mempool);
  const eth = socks["wss://ethereum-rpc.publicnode.com"];
  eth.msg({ id: 2, result: "0xlogs" }); eth.msg({ jsonrpc: "2.0", method: "eth_subscription", params: { subscription: "0xlogs", result: F.eth_log } });
  const src = new Set(got.map((e) => e.source));
  for (const s of ["kraken-spot", "kraken-futures", "xrpl", "bitcoin", "ethereum"]) assert.ok(src.has(s), `${s} produced an event`);
  assert.equal(new Set(got.map((e) => e.id)).size, got.length, "every event stored with its own id");
});

test("query: since in seconds or ms, limits clamped, wallet lowercased for 0x", () => {
  const q = parseQuery(new URLSearchParams("since=1795296000&limit=99999&wallet=0xABC&wait=99"));
  assert.equal(q.since, 1795296000000); assert.equal(q.limit, 1000); assert.equal(q.wallet, "0xabc"); assert.equal(q.wait, 30);
  assert.equal(parseQuery(new URLSearchParams("")).since, null);
});

test("kraken fallback: a socket that never opens is swapped for REST polling; first page sets the cursor, later prints fire", async () => {
  const { spotRestPrints, futRestPrints } = await import("../src/feed.js");
  const spotRow = (id, px, vol, t, side) => [String(px), String(vol), t, side, "m", "", id];
  const p = spotRestPrints({ error: [], result: { "BTC/USD": [spotRow(1, 60000, 2, 1795302674.3222396, "b")], last: "1795302674361657874" } }, "BTC/USD");
  assert.deepEqual([p[0].side, p[0].usd, p[0].ts, p[0].id], ["buy", 120000, 1795302674322, 1]);
  const f = futRestPrints({ history: [{ time: "2026-11-21T23:10:45.855164125Z", trade_id: 100, price: 60145, size: 2, side: "sell", type: "fill", uid: "u" }] }, "PF_XBTUSD");
  assert.deepEqual([f[0].side, f[0].usd, f[0].ts, f[0].id, f[0].venue], ["sell", 120290, 1795302645855, "u", "kraken-futures"]);

  const c = clock(), socks = {}, calls = [];
  const S = watcherSettings(ENGINE, OVER);
  S.thresholds = { ...S.thresholds, fixedUsd: { "kraken-spot:BTC": 100000, "kraken-futures:BTC": 100000 } };
  let spotPage = 0, futPage = 0;
  const core = new WatchCore({ settings: S, store: new Store(sqlite()), now: c.now, timer: c.timer,
    connect: async (u) => { if (/kraken/.test(u)) throw new Error("no websocket upgrade (HTTP 429)"); const w = new FakeWs(u); socks[u] = w; return w; },
    http: { discoverMarkets: async (a) => ({ assets: Object.fromEntries(Object.entries(a).map(([k, v]) => [k, { ...v }])), missing: [] }), postJson: async () => ({}),
      getJson: async (url) => { calls.push(url);
        if (url.includes("/0/public/Trades") && url.includes("BTC%2FUSD")) { spotPage++; return spotPage === 1 && url.includes("count=1000") ? { result: {} } : { error: [], result: { "BTC/USD": [spotRow(spotPage, 60000, 3, c.t / 1000, "b")], last: String(spotPage) } }; }
        if (url.includes("history?symbol=PF_XBTUSD")) { futPage++; return { history: [{ time: new Date(c.t - (futPage === 1 ? 5000 : 0)).toISOString(), trade_id: futPage, price: 60000, size: 2, side: "sell", type: "fill", uid: `u${futPage}` }] }; }
        return { result: {}, history: [] }; } } });
  await core.start();
  const got = []; core.subscribe((e) => got.push(e));
  for (let i = 0; i < 4; i++) { c.t += 10000; c.run(); await flush(); await core.tick(); }
  const sp = core.feed("kraken-spot"), fu = core.feed("kraken-futures");
  assert.equal(sp.stats().kind, "rest-poll"); assert.equal(fu.stats().kind, "rest-poll"); assert.match(sp.wsRefused, /429/);
  assert.ok(calls.some((u) => u.includes("since=")), "later polls continue from the cursor");
  const spotEv = got.filter((e) => e.source === "kraken-spot"), futEv = got.filter((e) => e.source === "kraken-futures");
  assert.ok(spotEv.length >= 1 && !spotEv.some((e) => e.raw.id === "1"), "the cursor page never fires");
  assert.ok(futEv.length >= 1 && !futEv.some((e) => e.raw.id === "u1"), "the first futures page only sets the cursor");
  assert.equal(new Set(futEv.map((e) => e.raw.id)).size, futEv.length, "no futures trade fires twice");
});
