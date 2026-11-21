// The office reading the online whale watcher: while its stream is up the page's own whale reading stops counting
// (no double count), watcher events (named, scored) feed the CHIEF's flow, and the WHALES line says what it knows.
import test from "node:test";
import assert from "node:assert/strict";
import { WhaleDesk, whaleLine } from "../src/whales.js";
import { whaleFact } from "../src/brain.js";

const desk0 = () => new WhaleDesk({ assets: [{ key: "BTC", ws: "BTC/USD", fut: "PF_XBTUSD", hl: "BTC" }], thresholds: { quantile: 0.999, window: 1000, minSamples: 300, floorUsd: 0, fixedUsd: { "kraken-spot:BTC": 1000 } } });
const print = (id, qty = 2) => ({ channel: "trade", type: "update", data: [{ symbol: "BTC/USD", side: "buy", price: 60000, qty, ord_type: "market", trade_id: id, timestamp: "2026-11-21T23:00:00.000Z" }] });

test("remote mode: page prints still feed the tape but are not whale events; watcher events are", () => {
  const d = desk0();
  assert.equal(d.onKraken(print(1)).length, 1);
  d.remote = true;
  assert.equal(d.onKraken(print(2)).length, 0); assert.equal(d.events.length, 1); assert.ok(d.prints >= 2);
  const t = Date.parse("2026-11-21T23:00:05Z");
  const w = { ts: t, asset: "BTC", side: "sell", sizeCoin: 30, sizeUsd: 1.8e6, price: 60000, wallet: "0xabc", nickname: "Whale #7", source: "hyperliquid", raw: { id: "x" }, score: { 900: { n: 24, hitRate: 0.625 } } };
  assert.ok(d.onEngine(w)); assert.equal(d.onEngine(w), null, "a replayed event is not counted twice");
  // older event arriving after a newer one still counts in the flow window
  d.onEngine({ ...w, ts: t - 60000, side: "buy", sizeUsd: 1e6, raw: { id: "y" } });
  const f = d.flow("BTC", t + 1000, 15 * 60e3);
  assert.equal(f.n, 3); assert.equal(f.net, 120000 - 1.8e6 + 1e6);
  assert.equal(whaleLine(d.events[1], t + 12000), "Hyperliquid Whale #7 SOLD 30 BTC ($1.80M) · 12s ago · 63% right of 24 at 15m");
});

test("WHALES line names the online watcher and its proven wallets instead of 'engine not connected'", () => {
  const d = desk0();
  assert.match(whaleFact(d, Date.now(), whaleLine, false).text, /on-chain: engine not connected$/);
  assert.match(whaleFact(d, Date.now(), whaleLine, true, { total: 312, good: [{}] }).text, /online watcher: 312 wallets, 1 proven$/);
});
