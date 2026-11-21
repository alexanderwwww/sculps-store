// Parsers and normalizers, on REAL messages captured live on 2026-11-21 (test/fixtures/live-2026-11-21.json).
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { walletFlows, walletState, leaderboardCandidates, assetOf } from "../src/sources/hyperliquid.js";
import { parseSpot, parseFutures, mergePrints } from "../src/sources/kraken.js";
import { btcMove, xrpMove, ethMoves, erc20Move, solMoves, classify } from "../src/sources/chains.js";
import { parseBitbPage, bitbLabels, xrpLabels, ethLabels } from "../src/labels.js";
import { makeEvent, direction, describe } from "../src/events.js";

const F = JSON.parse(fs.readFileSync(new URL("./fixtures/live-2026-11-21.json", import.meta.url)));
const ASSETS = JSON.parse(fs.readFileSync(new URL("../settings.json", import.meta.url))).assets;
const near = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) <= eps * Math.max(1, Math.abs(b)), `${a} != ${b}`);

test("hyperliquid: one taker order filling many makers becomes ONE sell of the full size", () => {
  const flows = walletFlows(F.hl_trades.data);
  const seller = flows.find((f) => f.wallet.startsWith("0x7c0b57") && f.side === "sell" && f.time === 1795296072286);
  assert.ok(seller, "taker seller found");
  near(seller.sz, 2.31425); assert.equal(seller.taker, true); assert.equal(seller.fills, 12);
  near(seller.px, 60480); near(seller.usd, 2.31425 * 60480);
  // every trade produces a buyer flow and a seller flow: total size bought == total size sold
  const b = flows.filter((f) => f.side === "buy").reduce((a, f) => a + f.sz, 0), s = flows.filter((f) => f.side === "sell").reduce((a, f) => a + f.sz, 0);
  near(b, s);
  // makers are flagged as not-taker: 0x6ba2ad.. bought from that taker as a maker
  const maker = flows.find((f) => f.wallet.startsWith("0x6ba2ad") && f.side === "buy");
  assert.equal(maker.taker, false);
});
test("hyperliquid: users[0] is the buyer even when the taker sold (side A)", () => {
  const t = { coin: "BTC", side: "A", px: "100", sz: "2", time: 1795296072286, hash: "0x0", tid: 1, users: ["0xBUYER", "0xSELLER"] };
  const f = walletFlows([t]);
  assert.deepEqual(f.map((x) => [x.wallet, x.side, x.taker]).sort(), [["0xbuyer", "buy", false], ["0xseller", "sell", true]]);
});
test("hyperliquid: clearinghouseState -> size and positions by Alex's asset names", () => {
  const st = walletState([F.hl_state, { marginSummary: { accountValue: "10" }, assetPositions: [{ position: { coin: "xyz:NVDA", szi: "-3", entryPx: "130", positionValue: "390", liquidationPx: null, leverage: { value: 5 } } }] }], ASSETS);
  near(st.accountValue, +F.hl_state.marginSummary.accountValue + 10);
  assert.equal(st.positions.NVDA.side, "short"); assert.equal(st.positions.NVDA.usd, 390); assert.equal(assetOf("xyz:GOLD", ASSETS), "GOLD");
  const p = F.hl_state.assetPositions[0].position, a = assetOf(p.coin, ASSETS) || p.coin;
  assert.equal(st.positions[a].entry, +p.entryPx);
});
test("hyperliquid: leaderboard candidates = top by value + top by monthly volume, deduplicated", () => {
  const row = (a, v, vlm) => ({ ethAddress: a, accountValue: String(v), windowPerformances: [["month", { vlm: String(vlm) }]] });
  const c = leaderboardCandidates({ leaderboardRows: [row("0xA", 10, 1), row("0xB", 5, 100), row("0xC", 1, 50)] }, { byValue: 1, byVolume: 2 });
  assert.deepEqual(c.sort(), ["0xa", "0xb", "0xc"]);
});

test("kraken spot v2: real update -> prints; same-ms same-side prints merge into one order", () => {
  const p = parseSpot(F.kraken_spot);
  assert.ok(p.length >= 1); assert.equal(p[0].market, "BTC/USD"); assert.equal(p[0].venue, "kraken-spot"); assert.ok(p[0].ts > 1.7e12);
  const m = mergePrints(p);
  const ms = new Set(p.map((x) => `${x.ts}|${x.side}`)).size;
  assert.equal(m.length, ms); near(m.reduce((a, x) => a + x.qty, 0), p.reduce((a, x) => a + x.qty, 0));
});
test("kraken futures: real trade message parses; the 'subscribed' ack yields nothing", () => {
  const real = { product_id: "PF_XBTUSD", feed: "trade", uid: "ba854a50-7942-4cfa-a80e-c4b6bd1642ea", side: "buy", type: "fill", time: 1795295331238, qty: 0.0002, price: 60378.0, seq: 727309 };
  const p = parseFutures(real);
  assert.equal(p.length, 1); assert.equal(p[0].side, "buy"); near(p[0].usd, 60378 * 0.0002); assert.equal(p[0].ts, 1795295331238);
  assert.deepEqual(parseFutures(F.kraken_fut), []); // {"event":"subscribed","feed":"trade",...}
  assert.equal(parseFutures({ feed: "trade_snapshot", product_id: "PF_XAUUSD", trades: [{ ...real, product_id: "PF_XAUUSD" }] })[0].snapshot, true);
});

test("bitcoin: amount moved excludes change; labels classify ETF custody flows", () => {
  const tx = F.mempool["mempool-transactions"].added[0];
  const m = btcMove(tx);
  const inAddr = new Set(tx.vin.map((v) => v.prevout.scriptpubkey_address));
  const expect = tx.vout.filter((o) => o.scriptpubkey_address && !inAddr.has(o.scriptpubkey_address)).reduce((a, o) => a + o.value, 0) / 1e8;
  near(m.amount, expect); assert.equal(m.side, "transfer"); assert.equal(m.wallet, tx.vin[0].prevout.scriptpubkey_address);
  const to = tx.vout[0].scriptpubkey_address;
  const L = new Map([[to, { name: "Bitwise BITB", kind: "etf" }]]);
  const e = btcMove(tx, L); assert.equal(e.side, "buy"); assert.equal(e.wallet, to); assert.equal(e.toLabel, "Bitwise BITB");
  const change = { txid: "x", vin: [{ prevout: { scriptpubkey_address: "A", value: 5e8 } }], vout: [{ scriptpubkey_address: "A", value: 4e8 }, { scriptpubkey_address: "B", value: 0.9e8 }] };
  near(btcMove(change).amount, 0.9);
});
test("xrpl: trusts delivered_amount, not Amount (partial-payment spam)", () => {
  const m = xrpMove(F.xrpl);
  assert.equal(m.amount, +F.xrpl.meta.delivered_amount / 1e6); assert.equal(m.asset, "XRP");
  const spam = { type: "transaction", validated: true, meta: { TransactionResult: "tesSUCCESS", delivered_amount: "250099" }, tx_json: { TransactionType: "Payment", Account: "rA", Destination: "rB", Amount: "1000000000000" }, hash: "h" };
  assert.equal(xrpMove(spam).amount, 0.250099);
  const L = new Map([["rB", { name: "Binance", kind: "exchange" }]]);
  assert.equal(xrpMove(spam, L).side, "deposit_to_exchange");
  assert.equal(xrpMove({ ...spam, meta: { ...spam.meta, TransactionResult: "tecPATH_DRY" } }), null);
});
test("ethereum: block txs and USDC Transfer log decode", () => {
  const ms = ethMoves(F.eth_block);
  assert.equal(ms.length, F.eth_block.transactions.length);
  const t0 = F.eth_block.transactions[0]; near(ms[0].amount, Number(BigInt(t0.value)) / 1e18, 1e-5);
  const l = erc20Move(F.eth_log);
  assert.equal(l.asset, "USDC"); near(l.amount, Number(BigInt(F.eth_log.data)) / 1e6, 1e-6);
  assert.equal(l.from, "0x" + F.eth_log.topics[1].slice(26)); assert.equal(l.to, "0x" + F.eth_log.topics[2].slice(26));
  assert.equal(erc20Move({ ...F.eth_log, address: "0x0000000000000000000000000000000000000001" }), null);
});
test("solana: real plain SOL transfer; swap detection on the real shape", () => {
  const xfer = solMoves({ blockTime: F.sol_block.blockTime, transactions: [F.sol_block.transactions[1]] });
  assert.equal(xfer.length, 1); near(xfer[0].amount, 16.245330296); assert.equal(xfer[0].side, "transfer");
  assert.equal(xfer[0].from, F.sol_block.transactions[1].transaction.accountKeys[0].pubkey);
  // swap: payer pays 10 SOL (native) and receives 700 USDC -> SOLD 10 SOL at 70
  const payer = "PAYER111", pool = "POOL1111";
  const tb = (i, owner, mint, amt) => ({ accountIndex: i, mint, owner, uiTokenAmount: { uiAmountString: String(amt) } });
  const swap = { meta: { err: null, fee: 5000, preBalances: [20e9, 1e9], postBalances: [10e9 - 5000, 1e9],
    preTokenBalances: [tb(2, payer, "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", 0), tb(3, pool, "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", 5000)],
    postTokenBalances: [tb(2, payer, "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", 700), tb(3, pool, "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", 4300)] },
    transaction: { accountKeys: [{ pubkey: payer }, { pubkey: pool }], signatures: ["sig"] } };
  const s = solMoves({ blockTime: 1, transactions: [swap] });
  assert.equal(s[0].kind, "swap"); assert.equal(s[0].side, "sell"); near(s[0].amount, 10); near(s[0].swapPrice, 70);
});
test("classify: exchange in/out, ETF in/out, internal", () => {
  const ex = { name: "Binance", kind: "exchange" }, etf = { name: "Bitwise BITB", kind: "etf" };
  assert.equal(classify(null, ex).side, "deposit_to_exchange"); assert.equal(classify(ex, null).side, "withdraw_from_exchange");
  assert.equal(classify(null, etf).side, "buy"); assert.equal(classify(etf, null).side, "sell");
  assert.equal(classify(ex, ex).internal, true); assert.equal(classify(null, null).side, "transfer");
});
test("labels: Bitwise page JSON, xrpscan names, etherscan labels", () => {
  const page = 'x{\\"active\\":true,\\"address\\":\\"bc1qu97pnw3arh9gslvt84r3h8rzv2q7ssaevaq5ay\\",\\"balance\\":111.60032164},{\\"active\\":false,\\"address\\":\\"144Lup6CvRF8iFCnKktXVJSK2pTFa48yTW\\",\\"balance\\":0}';
  const rows = parseBitbPage(page); assert.equal(rows.length, 2); assert.equal(rows[0].balance, 111.60032164);
  assert.equal(bitbLabels(rows).get("144Lup6CvRF8iFCnKktXVJSK2pTFa48yTW").kind, "etf");
  const x = xrpLabels([{ name: "Binance", account: "rEb8TK3gBgk5auZkwc6sHnwrGVJH8DuaLh" }, { name: "1xBet", account: "rP1" }]);
  assert.equal(x.size, 1);
  const e = ethLabels({ "0xD9D93951896B4EF97D251334EF2A0E39F6F6D7D7": { name: "Binance 35", labels: ["binance"] }, "0x22": { name: "Balancer", labels: ["balancer"] } });
  assert.equal(e.get("0xd9d93951896b4ef97d251334ef2a0e39f6f6d7d7").name, "Binance 35"); assert.equal(e.size, 1);
});
test("events: normalizer fills USD, rejects bad input, direction map", () => {
  const e = makeEvent({ ts: 1795296072286, asset: "btc", side: "sell", sizeCoin: 2, price: 60000, source: "hyperliquid", wallet: "0xabc" });
  assert.equal(e.asset, "BTC"); assert.equal(e.sizeUsd, 120000); assert.equal(e.confidence, 0.5);
  for (const k of ["ts", "asset", "side", "sizeCoin", "sizeUsd", "price", "wallet", "nickname", "walletSizeUsd", "source", "confidence", "raw"]) assert.ok(k in e, k);
  assert.throws(() => makeEvent({ ts: 1795296072286, asset: "BTC", side: "long" }));
  assert.throws(() => makeEvent({ ts: 1795296072, asset: "BTC", side: "buy" })); // seconds, not ms
  assert.equal(direction("buy"), 1); assert.equal(direction("withdraw_from_exchange"), 1); assert.equal(direction("deposit_to_exchange"), -1); assert.equal(direction("transfer"), 0);
  assert.match(describe(e), /SOLD 2 BTC \(\$120\.0K\)/);
});
