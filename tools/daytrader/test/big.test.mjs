// node --test test/big.test.mjs : the radar's big-money shaping and the couple's house queue (pure parts of the worker).
import test from "node:test";
import assert from "node:assert/strict";
import { topAccounts, scanText, positionsOf, flowsBetween, aggregate, houseAction, houseEvents, HOUSE_KEEP } from "../src/big.mjs";

const row = (a, v) => `{"ethAddress": "${a}", "accountValue": "${v}", "windowPerformances": [["day", {"pnl": "1", "roi": "0", "vlm": "2"}]], "prize": 0, "displayName": null}`;
const addr = (i) => "0x" + String(i).padStart(40, "0");

test("the leaderboard is read as a stream: top accounts by value, pairs split across chunks are still found", async () => {
  const rows = Array.from({ length: 300 }, (_, i) => row(addr(i), (i * 7919) % 1000 + 0.5));
  const text = `{"leaderboardRows": [${rows.join(", ")}]}`;
  const bytes = new TextEncoder().encode(text);
  const stream = new ReadableStream({ start(c) { for (let i = 0; i < bytes.length; i += 97) c.enqueue(bytes.slice(i, i + 97)); c.close(); } }); // odd chunk size: splits every pair somewhere
  const top = await topAccounts(stream, 10);
  const want = rows.map((_, i) => ({ a: addr(i), v: (i * 7919) % 1000 + 0.5 })).sort((x, y) => y.v - x.v).slice(0, 10);
  assert.deepEqual(top.map((x) => x.a), want.map((x) => x.a));
  assert.equal(top[0].v, Math.round(want[0].v));
});

test("scanText ignores zero and negative accounts", () => {
  const top = []; scanText([row(addr(1), "0.0"), row(addr(2), "-5"), row(addr(3), "12")].join(","), top, 5);
  assert.deepEqual(top.map((x) => x.a), [addr(3)]);
});

const chs = { marginSummary: { accountValue: "5000000" }, assetPositions: [
  { position: { coin: "BTC", szi: "-10.5", positionValue: "900000", entryPx: "91234.5", liquidationPx: "120000.1", leverage: { value: 5 } } },
  { position: { coin: "ETH", szi: "200", positionValue: "3000000", entryPx: "2900", liquidationPx: null, leverage: { value: 3 } } },
  { position: { coin: "DOGE", szi: "0", positionValue: "0", entryPx: "0.1", liquidationPx: null, leverage: { value: 1 } } },
] };

test("positions: signed side, biggest first, empty rows dropped, null liquidation kept as null", () => {
  assert.deepEqual(positionsOf(chs), [["ETH", 1, 3000000, 2900, null, 3], ["BTC", -1, 900000, 91234.5, 120000, 5]]);
  assert.deepEqual(positionsOf({}), []);
});

test("flows: only coins whose signed exposure moved $2M or more, biggest first", () => {
  const before = [["BTC", -1, 1e6, 1, 1, 1], ["ETH", 1, 3e6, 1, 1, 1], ["SOL", 1, 5e6, 1, 1, 1]];
  const after = [["BTC", -1, 4e6, 1, 1, 1], ["ETH", 1, 4e6, 1, 1, 1]];
  const f = flowsBetween("0xa", before, after, 7);
  assert.deepEqual(f.map((x) => [x.coin, x.delta]), [["SOL", -5e6], ["BTC", -3e6]]);
  assert.equal(f[0].at, 7);
});

test("aggregate: biggest longs/shorts, long vs short per coin, wallets by exposure", () => {
  const acc = { "0xa": { at: 1, v: 10, p: [["BTC", 1, 5e6, 90000, 70000, 10], ["ETH", -1, 2e6, 3000, 4000, 5]] }, "0xb": { at: 1, v: 20, p: [["BTC", -1, 7e6, 95000, 120000, 3]] } };
  const o = aggregate(acc, [{ at: 1, a: "0xa", coin: "BTC", from: 0, to: 5e6, delta: 5e6 }], { at: 9, accounts: 2 });
  assert.equal(o.longs[0].coin, "BTC"); assert.equal(o.longs[0].usd, 5e6); assert.equal(o.longs[0].side, "long");
  assert.deepEqual(o.shorts.map((x) => [x.a, x.coin]), [["0xb", "BTC"], ["0xa", "ETH"]]);
  assert.deepEqual(o.coins[0], { coin: "BTC", long: 5e6, short: 7e6, nl: 1, ns: 1 });
  assert.deepEqual(o.totals, { long: 5e6, short: 9e6 });
  assert.deepEqual(o.wallets.map((w) => w.a), ["0xa", "0xb"]); // 7M each... 0xa 7M (5+2), 0xb 7M: stable order
  assert.equal(o.flows.length, 1); assert.equal(o.read, 2);
});

test("house queue: validates who and action, keeps the last 50, ?after= returns only newer ones in order", () => {
  assert.ok(houseAction([], { who: "bob", action: "kiss" }).error);
  assert.ok(houseAction([], { who: "alex", action: "buy btc" }).error);
  assert.ok(houseAction([], { who: "alex", action: "makeup" }).error, "makeup is Perla's");
  let list = [];
  for (let i = 0; i < 60; i++) { const r = houseAction(list, { who: i % 2 ? "alex" : "perla", action: "kiss" }, 1000); assert.ok(!r.error); list = r.list; }
  assert.equal(list.length, HOUSE_KEEP);
  const ats = list.map((e) => e.at); assert.equal(new Set(ats).size, ats.length, "timestamps are unique even within one ms");
  const after = list[10].at, got = houseEvents(list, after, 5).events;
  assert.equal(got.length, 10); assert.ok(got.every((e, i) => i === 0 || e.at > got[i - 1].at));
  assert.equal(houseEvents(list, 0, 5).now, 5);
});
