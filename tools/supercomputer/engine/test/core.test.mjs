// Thresholds, registry ranking, price book, scoring, executor interface.
import { test } from "node:test";
import assert from "node:assert/strict";
import { Thresholds, quantileSorted } from "../src/thresholds.js";
import { Registry } from "../src/registry.js";
import { PriceBook } from "../src/prices.js";
import { Scorer, wilsonLower } from "../src/scoring.js";
import { makeEvent } from "../src/events.js";
import { mergeSettings, krakenV2Name } from "../src/engine.js";
import { assertExecutor, validateOrder } from "../src/executor/executor.js";
import { krakenCursorExecutor } from "../src/executor/kraken-cursor.js";

test("thresholds: null while warming, then the market's own top quantile", () => {
  const T = new Thresholds({ quantile: 0.99, window: 1000, minSamples: 100 });
  for (let i = 1; i <= 99; i++) T.add("k", i);
  assert.equal(T.cut("k"), null); assert.equal(T.isBig("k", 1e9), false);
  T.add("k", 100);
  assert.ok(Math.abs(T.cut("k") - quantileSorted(Array.from({ length: 100 }, (_, i) => i + 1), 0.99)) < 1e-9);
  assert.equal(T.isBig("k", 100), true); assert.equal(T.isBig("k", 50), false);
});
test("thresholds: rolling window forgets old sizes; floor and fixed override; per-key quantile", () => {
  const T = new Thresholds({ quantile: 0.5, window: 100, minSamples: 10, floorUsd: 0 });
  for (let i = 0; i < 100; i++) T.add("k", 1000);
  for (let i = 0; i < 100; i++) T.add("k", 10);
  assert.equal(T.cut("k"), 10);
  const F = new Thresholds({ quantile: 0.5, window: 100, minSamples: 10, floorUsd: 500, fixedUsd: { pinned: 42 }, perKeyQuantile: { hi: 1 } });
  for (let i = 1; i <= 20; i++) { F.add("k", i); F.add("hi", i); }
  assert.equal(F.cut("k"), 500); assert.equal(F.cut("pinned"), 42);
  F.floorUsd = 0; assert.equal(F.cut("hi"), 20);
  const G = new Thresholds({ minSamples: 1 }); G.load(F.toJSON()); assert.equal(G.samples("k"), 20);
  T.add("k", -5); T.add("k", NaN); assert.equal(T.samples("k"), 100);
});
test("registry: nicknames are stable, ranking by live size and per-asset position", () => {
  const R = new Registry();
  const a = R.upsert("0xAAA", { sizeUsd: 1e6, positions: { BTC: { side: "long", usd: 5e5, entry: 60000 } } });
  const b = R.upsert("0xBBB", { sizeUsd: 9e6, positions: { BTC: { side: "short", usd: 1e5 }, ETH: { side: "long", usd: 3e6 } } });
  R.upsert("0xCCC", {});
  assert.equal(a.nickname, "Whale #1"); assert.equal(b.nickname, "Whale #2");
  assert.equal(R.upsert("0xaaa", { sizeUsd: 2e6 }).nickname, "Whale #1"); // same wallet, different case
  assert.deepEqual(R.top(5).map((r) => r.nickname), ["Whale #2", "Whale #1"]); // 0xCCC has no size: not ranked
  assert.deepEqual(R.topByAsset("BTC").map((r) => [r.nickname, r.positionUsd, r.side]), [["Whale #1", 5e5, "long"], ["Whale #2", 1e5, "short"]]);
  R.noteAssetMove("0xccc", "SOL", 7e5);
  assert.equal(R.topByAsset("SOL")[0].nickname, "Whale #3");
  const R2 = new Registry(JSON.parse(JSON.stringify(R.toJSON())));
  assert.equal(R2.upsert("0xDDD", {}).nickname, "Whale #4"); assert.equal(R2.nickname("0xBBB"), "Whale #2");
  assert.equal(R.upsert("bc1qETF", { label: "Bitwise BITB" }).nickname, "Bitwise BITB");
});
test("price book: last print at or before a time, never stale, never invented", () => {
  const P = new PriceBook();
  P.set("BTC", 100, 1_000_000); P.set("BTC", 101, 1_000_500); P.set("BTC", 105, 1_010_000);
  assert.equal(P.at("BTC", 1_000_900), 101); // same second, last write wins
  assert.equal(P.at("BTC", 1_009_999), 101);
  assert.equal(P.at("BTC", 1_100_000, 30), null); // 90 s after the last print: too old
  assert.equal(P.at("ETH", 1_000_000), null); assert.equal(P.last("BTC").price, 105);
});
test("scoring: hits by wallet/source/asset per horizon, flat is not a hit, gaps expire", () => {
  const P = new PriceBook(), S = new Scorer({ horizonsSec: [60, 300], prices: P });
  const t0 = 1_795_000_000_000;
  P.set("BTC", 100, t0);
  const ev = (side, wallet, ts = t0) => makeEvent({ ts, asset: "BTC", side, sizeCoin: 1, price: 100, wallet, source: "hyperliquid" });
  assert.equal(S.track(ev("buy", "0xw")), 2);
  S.track(ev("sell", "0xw")); S.track(ev("buy", "0xv"));
  assert.equal(S.track(ev("transfer", "0xw")), 0);
  P.set("BTC", 102, t0 + 60_000); S.tick(t0 + 61_000);
  let r = S.report("wallet:0xw")[60];
  assert.equal(r.n, 2); assert.equal(r.hitRate, 0.5); // buy hit, sell missed
  assert.ok(Math.abs(r.avgRetBps) < 1e-9); // +198 and -198 bps cancel
  assert.equal(S.report("source:hyperliquid")[60].n, 3); assert.equal(S.stats["asset:hyperliquid:BTC"][60].hit, 2);
  P.set("BTC", 100, t0 + 300_000); S.tick(t0 + 301_000);
  assert.equal(S.stats["wallet:0xv"][300].flat, 1); assert.equal(S.report("wallet:0xv")[300].hitRate, 0);
  // a check whose price never arrives is dropped after maxAgeSec, not guessed
  S.track(ev("buy", "0xz", t0 + 400_000)); S.tick(t0 + 400_000 + 60_000 + 31_000);
  assert.equal(S.expired, 1);
});
test("scoring: good() needs enough moves AND a Wilson lower bound above the bar", () => {
  const S = new Scorer({ horizonsSec: [300], prices: new PriceBook() });
  S.stats["wallet:lucky"] = { 300: { n: 3, hit: 3, flat: 0, sumRet: 0.01 } };
  S.stats["wallet:good"] = { 300: { n: 200, hit: 130, flat: 0, sumRet: 0.5 } };
  S.stats["wallet:coin"] = { 300: { n: 200, hit: 104, flat: 0, sumRet: 0 } };
  assert.deepEqual(S.good({ h: 300, minN: 20, minLower: 0.5 }).map((x) => x.wallet), ["good"]);
  assert.ok(Math.abs(wilsonLower(130, 200) - 0.5809) < 1e-3); assert.equal(wilsonLower(0, 0), null);
});
test("settings merge: nested override keeps defaults", () => {
  const m = mergeSettings({ a: { b: 1, c: 2 }, l: [1, 2] }, { a: { c: 3 }, l: [9] });
  assert.deepEqual(m, { a: { b: 1, c: 3 }, l: [9] });
  assert.equal(krakenV2Name("XBT/USD"), "BTC/USD"); assert.equal(krakenV2Name("PAXG/USD"), "PAXG/USD");
});
test("executor: interface check, order validation, cursor stub refuses to trade but halt answers", async () => {
  const x = assertExecutor(krakenCursorExecutor({ symbols: { BTC: "BTC/USD" } }));
  assert.equal(x.symbolFor("BTC"), "BTC/USD"); assert.equal(x.symbolFor("NVDA"), null);
  await assert.rejects(x.placeOrder({}), /not built/);
  assert.deepEqual(await x.halt(), { halted: true });
  assert.throws(() => assertExecutor({ name: "half", balance() {} }), /missing/);
  assert.deepEqual(validateOrder({ symbol: "BTC/USD", side: "buy", size: 0.01, type: "market", refPrice: 100, stop: 95, target: 110 }), []);
  assert.ok(validateOrder({ symbol: "BTC/USD", side: "buy", size: 0.01, type: "market", refPrice: 100, stop: 105, target: 110 }).length);
  assert.ok(validateOrder({ symbol: "BTC/USD", side: "sell", size: 1, type: "limit", stop: 1, target: 1 }).includes("price"));
  assert.ok(validateOrder({ symbol: "X", side: "buy", size: 1, type: "market" }).includes("stop"));
});
