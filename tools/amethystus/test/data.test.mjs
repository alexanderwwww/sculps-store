// Parsing of real messages captured live on 2026-11-21 (test/fixtures).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { parseRestTicker, restKeyToMarket, parseWsTicker, parseFutTicker, parseOhlc, parseFutCandles, resample,
  parseAssetPairs, parseAllTickers, hotMovers, fmtUsd } from "../src/data.js";
import { WhaleDesk, whaleLine } from "../src/whales.js";

const fx = (n) => JSON.parse(fs.readFileSync(new URL(`./fixtures/${n}`, import.meta.url), "utf8"));

test("REST ticker: every Kraken result key maps to its market", () => {
  const rows = parseRestTicker(fx("rest-ticker.json"));
  assert.equal(rows.length, 4);
  const keys = rows.map((r) => restKeyToMarket(r.restKey)?.key).sort();
  assert.deepEqual(keys, ["BTC", "ETH", "SOL", "XRP"]);
  for (const r of rows) assert.ok(r.last > 0 && Number.isFinite(r.changePct));
  assert.deepEqual(parseRestTicker({ error: ["EQuery:Unknown asset pair"] }), []);
});

test("WS v2 ticker and futures ticker", () => {
  const [t] = parseWsTicker(fx("ws-ticker.json"));
  assert.equal(t.ws, "BTC/USD"); assert.equal(t.last, 60181); assert.equal(t.changePct, 1.94);
  const g = parseFutTicker(fx("fut-ticker.json"));
  assert.equal(g.fut, "PF_XAUUSD"); assert.equal(g.last, 3558.67);
  assert.ok(Math.abs(g.changePct - ((3558.67 - 3539.73) / 3539.73) * 100) < 1e-9);
  assert.ok(Math.abs(g.changePct - 0.54) < 0.01, "Kraken's own change field agrees");
  assert.equal(parseFutTicker(fx("fut-subscribed.json")), null, "the subscribe ack is not a price");
});

test("OHLC drops the open bar; futures candles drop the open minute; resample to 5m", () => {
  const j = fx("ohlc-btc-1m.json"), rows = Object.entries(j.result).find(([k]) => k !== "last")[1];
  const b = parseOhlc(j);
  assert.equal(b.length, rows.length - 1);
  assert.equal(b[0].t, rows[0][0]); assert.equal(b[0].v, +rows[0][6]);
  const f = fx("fut-gold-1m.json"), last = f.candles[f.candles.length - 1].time / 1000;
  const g = parseFutCandles(f, last + 30, 60);
  assert.equal(g.length, f.candles.length - 1);
  const r = resample(b, 5);
  for (const c of r) assert.equal(c.t % 300, 0);
  const first = r[0], src = b.filter((x) => x.t >= first.t && x.t < first.t + 300);
  assert.equal(src.length, 5); assert.equal(first.o, src[0].o); assert.equal(first.c, src[4].c);
  assert.equal(first.h, Math.max(...src.map((x) => x.h)));
});

test("hot movers: liquid, alive, ranked by today's move, daily markets excluded", () => {
  const pairs = parseAssetPairs({ result: {
    XXBTZUSD: { altname: "XBTUSD", wsname: "XBT/USD" }, XDGUSD: { altname: "XDGUSD", wsname: "XDG/USD" }, USDCUSD: { altname: "USDCUSD", wsname: "USDC/USD" },
    TAOUSD: { altname: "TAOUSD", wsname: "TAO/USD" }, TINYUSD: { altname: "TINYUSD", wsname: "TINY/USD" }, ETHEUR: { altname: "ETHEUR", wsname: "ETH/EUR" } } });
  assert.deepEqual(pairs.map((p) => p.ws).sort(), ["BTC/USD", "DOGE/USD", "TAO/USD", "TINY/USD", "USDC/USD"]);
  const tk = parseAllTickers({ result: {
    XXBTZUSD: { c: ["60000"], o: "58000", l: ["57000", "57000"], h: ["61000", "61000"], v: ["1", "5000"], p: ["1", "59000"] },
    XDGUSD: { c: ["0.2"], o: "0.18", l: ["0.17", "0.17"], h: ["0.21", "0.21"], v: ["1", "1e9"], p: ["1", "0.19"] },
    USDCUSD: { c: ["1.0001"], o: "1", l: ["0.9999", "0.9999"], h: ["1.0002", "1.0002"], v: ["1", "1e9"], p: ["1", "1"] },
    TAOUSD: { c: ["400"], o: "300", l: ["290", "290"], h: ["410", "410"], v: ["1", "100000"], p: ["1", "350"] },
    TINYUSD: { c: ["2"], o: "1", l: ["1", "1"], h: ["2", "2"], v: ["1", "10"], p: ["1", "1.5"] } } });
  const hot = hotMovers(pairs, tk, { exclude: ["BTC"], n: 3 });
  assert.deepEqual(hot.map((h) => h.key), ["TAO", "DOGE"], "stablecoin (no range) and illiquid TINY dropped, BTC excluded, biggest move first");
});

test("whale desk: Kraken prints and Hyperliquid takers through the engine's own normalizers", () => {
  const desk = new WhaleDesk({ assets: [{ key: "BTC", ws: "BTC/USD", fut: "PF_XBTUSD", hl: "BTC" }], thresholds: { quantile: 0.999, window: 1000, minSamples: 300, floorUsd: 0, fixedUsd: { "kraken-spot:BTC": 1000, "hyperliquid:BTC": 1000 } } });
  const spot = fx("ws-trade.json");
  const big = { ...spot, data: [{ ...spot.data[0], qty: 2, trade_id: 1 }] };
  const ev = desk.onKraken(big);
  assert.equal(ev.length, 1); assert.equal(ev[0].asset, "BTC"); assert.equal(ev[0].side, "buy"); assert.equal(ev[0].source, "kraken-spot");
  assert.ok(Math.abs(ev[0].sizeUsd - 2 * spot.data[0].price) < 1e-6);
  assert.equal(desk.onKraken(big).length, 0, "the same print is not counted twice");
  const hl = fx("hl-trades.json");
  const hlBig = { channel: "trades", data: [{ ...hl.data[0], sz: "1", tid: 1 }] };
  const h = desk.onHyperliquid(hlBig);
  assert.equal(h.length, 1, "only the taker side counts as a whale move");
  assert.equal(h[0].wallet, hl.data[0].side === "B" ? hl.data[0].users[0] : hl.data[0].users[1]);
  assert.match(whaleLine(h[0], h[0].ts + 12000), /^Hyperliquid 0x\w{4}…\w{4} (BOUGHT|SOLD) 1 BTC \(\$[\d.]+K\) · 12s ago$/);
  const f = desk.flow("BTC", Date.now() + 0, 1e15);
  assert.equal(f.n, 2);
});

test("whale desk never invents: below the learned cut nothing is emitted", () => {
  const desk = new WhaleDesk({ assets: [{ key: "BTC", ws: "BTC/USD" }] });
  const spot = fx("ws-trade.json");
  for (let i = 0; i < 50; i++) assert.equal(desk.onKraken({ ...spot, data: spot.data.map((d) => ({ ...d, trade_id: d.trade_id * 100 + i })) }).length, 0);
  assert.equal(desk.events.length, 0); assert.ok(desk.prints > 0); assert.ok(desk.biggest);
});

test("money format", () => { assert.equal(fmtUsd(0, true), "$0.00"); assert.equal(fmtUsd(-12.5, true), "−$12.50"); assert.equal(fmtUsd(1234.5, true), "+$1,234.50"); });
