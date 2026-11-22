// The RADAR room's data shaping (src/radar.js), on the live shapes of daytrader /bigpositions and /insiders.
import test from "node:test";
import assert from "node:assert/strict";
import { fmtM, fmtPx, shortAddr, ageText, flowGraph, insiderEvents, shapeRadar } from "../src/radar.js";

// shapes as the live endpoints return them (2026-11-22)
const bp = {
  at: 1795325922148, leaderboardAt: 1795325882909, accounts: 100, read: 60, totals: { long: 35334276, short: 410598379 },
  longs: [{ a: "0xecb63caa47c7c4e77f60f1ce858cf28dc2b82b00", coin: "BTC", side: "long", usd: 20172058, entry: 59431.9, liq: null, lev: 20, value: 32833762 }],
  shorts: [{ a: "0x15a4f009bb324a3fb9e36137136b201e3fe0dfdb", coin: "ETH", side: "short", usd: 49473000, entry: 2283.23, liq: 2912.81, lev: 20, value: 30578996 }],
  coins: [{ coin: "BTC", long: 20216212, short: 138296432, nl: 2, ns: 7 }, { coin: "ETH", long: 0, short: 0, nl: 0, ns: 0 }],
  wallets: [
    { a: "0x45d26f28196d226497130c4bac709d808fed4029", value: 13714472, long: 0, short: 94107118, top: [["HYPE", "short", 25768260], ["BTC", "short", 25631568], ["ETH", "short", 22995738], ["ZEC", "short", 4004875]] },
    { a: "0xecb63caa47c7c4e77f60f1ce858cf28dc2b82b00", value: 32833762, long: 20172058, short: 0, top: [["BTC", "long", 20172058]] },
  ],
  flows: [{ at: 1795325900000, a: "0x45d26f28196d226497130c4bac709d808fed4029", coin: "BTC", from: -20e6, to: -25631568, delta: -5631568 }],
};
const ins = { list: { at: 1, w: [] }, now: { "0x1f25": { value: 3567973, pos: { BTC: { side: "short", usd: 29562000 } } } },
  events: [{ at: 1795320774910, a: "0x1f250df59a777d61cb8bd043c12970f3afe4f925", label: "new big wallet", m: "SHORT BTC $29.8M (account $3.4M)" },
    { at: 1795320000000, a: "0xb317", label: "insider", m: "BTC: short $1.0M -> short $9.0M" }] };

test("money and prices read short", () => {
  assert.equal(fmtM(1.2e9), "1.2B"); assert.equal(fmtM(20172058), "20M"); assert.equal(fmtM(5.24e6), "5.2M"); assert.equal(fmtM(3e6), "3M"); assert.equal(fmtM(950e3), "950K"); assert.equal(fmtM(-4e7), "-40M");
  assert.equal(fmtPx(59431.9), "59,432"); assert.equal(fmtPx(2.5), "2.50"); assert.equal(fmtPx(0.0123), "0.0123"); assert.equal(fmtPx(null), "—");
  assert.equal(shortAddr("0x45d26f28196d226497130c4bac709d808fed4029"), "0x45d2…4029");
  assert.equal(ageText(3 * 60000), "3M AGO"); assert.equal(ageText(3 * 3600e3), "3H AGO"); assert.equal(ageText(50 * 3600e3), "2D AGO");
});

test("the flow graph links each big wallet to the coins it holds, sides kept, weights 0..1", () => {
  const g = flowGraph(bp);
  assert.deepEqual(g.wallets.map((w) => w.label), ["0X45D2", "0XECB6"]);
  assert.equal(g.coins[0].coin, "BTC"); // 25.6M short + 20.2M long
  const btc = g.links.filter((l) => g.coins[l.c].coin === "BTC");
  assert.deepEqual(btc.map((l) => [l.w, l.side]), [[0, "short"], [1, "long"]]);
  assert.ok(g.links.every((l) => l.weight > 0 && l.weight <= 1));
  assert.deepEqual(flowGraph(null), { wallets: [], coins: [], links: [] });
});

test("insider events: newest first, coin, side and size read from the message, age in words", () => {
  const e = insiderEvents(ins, 1795320774910 + 5 * 60000);
  assert.equal(e[0].coin, "BTC"); assert.equal(e[0].side, "short"); assert.equal(e[0].usd, 29.8e6); assert.equal(e[0].age, "5M AGO");
  assert.equal(e[1].coin, "BTC"); assert.equal(e[1].side, "short");
});

test("shapeRadar: rows that fit the small screens, the L/S split, flows in words; empty input is safe", () => {
  const r = shapeRadar(bp, ins, bp.at + 60000);
  assert.equal(r.ok, true); assert.deepEqual(r.rows.longs, [["BTC", "20M", 20172058]]); assert.deepEqual(r.rows.shorts, [["ETH", "49M", 49473000]]);
  assert.ok(Math.abs(r.coins[0].frac - 20216212 / (20216212 + 138296432)) < 1e-9); assert.equal(r.coins[1].frac, 0.5);
  assert.equal(r.flows[0].text, "0X45D2 -$5.6M BTC SHORT"); assert.equal(r.flows[0].side, "short");
  assert.equal(r.watched, 1);
  const z = shapeRadar(null, null); assert.equal(z.ok, false); assert.deepEqual(z.longs, []); assert.deepEqual(z.insiders, []);
});
