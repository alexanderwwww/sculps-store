// The page <-> extension contract, the ledger, and the Link transport (with a stand-in window).
import test from "node:test";
import assert from "node:assert/strict";
import { envelope, validate, newLedger, applyExt, openCount, NS, V } from "../src/contract.js";
import { Link } from "../src/link.js";

const good = {
  hello: ["page", { app: "amethystus", build: "1" }],
  state: ["page", { state: "PAUSED", by: "page" }],
  decisionNone: ["page", { id: "d1", market: "BTC/USD", side: "none", size: 0, stop: 0, target: 0, refPrice: 60000, why: "stand aside", ts: 1 }],
  decisionBuy: ["page", { id: "d2", market: "BTC/USD", side: "buy", size: 0.01, stop: 59800, target: 60400, refPrice: 60000, why: "long", ts: 1 }],
  fetch: ["page", { id: "f1", url: "https://cointelegraph.com/rss" }],
  extHello: ["ext", { app: "supercomputer", build: "2", cursor: "not-built" }],
  fill: ["ext", { decisionId: "d2", orderId: "o1", market: "BTC/USD", side: "buy", size: 0.01, price: 60000, fee: 0.24, ts: 1 }],
  closed: ["ext", { decisionId: "d2", market: "BTC/USD", pnl: 4, fee: 0.24, ts: 2 }],
  account: ["ext", { equity: 5003.5, dayStartBalance: 5000, ts: 3 }],
};
const T = { decisionNone: "decision", decisionBuy: "decision", extHello: "hello" };

test("every valid message passes, on the right side only", () => {
  for (const [k, [from, p]] of Object.entries(good)) {
    const m = envelope(from, T[k] || k, p);
    assert.deepEqual(validate(m, from), [], k);
    assert.notDeepEqual(validate(m, from === "page" ? "ext" : "page"), [], `${k} from the wrong side`);
  }
});

test("bad messages are rejected with the reason", () => {
  const e = (from, type, p) => validate(envelope(from, type, p), from);
  assert.ok(e("page", "decision", { ...good.decisionBuy[1], stop: 60100 }).some((x) => /stop below/.test(x)), "buy with stop above price");
  assert.ok(e("page", "decision", { ...good.decisionBuy[1], side: "sell" }).some((x) => /sell needs/.test(x)));
  assert.ok(e("page", "decision", { ...good.decisionBuy[1], target: 0 }).includes("target"), "no naked orders");
  assert.ok(e("page", "decision", { ...good.decisionBuy[1], why: "" }).includes("why"));
  assert.ok(e("page", "state", { state: "GO" }).includes("state"));
  assert.ok(e("page", "fetch", { id: "x", url: "http://insecure" }).includes("url"));
  assert.ok(e("ext", "fill", { ...good.fill[1], size: -1 }).includes("size"));
  assert.ok(e("ext", "fill", { ...good.fill[1], fee: -0.1 }).includes("fee"));
  assert.ok(e("ext", "closed", { ...good.closed[1], pnl: "4" }).includes("pnl"));
  assert.ok(e("ext", "hello", { app: "x", build: "1", cursor: "flying" }).includes("cursor"));
  assert.ok(e("ext", "account", { equity: 0 }).includes("equity"));
  assert.ok(e("ext", "trade", {}).some((x) => /type/.test(x)));
  assert.deepEqual(validate({ ...envelope("ext", "error", { message: "x" }), v: 2 }, "ext"), ["version"]);
  assert.deepEqual(validate(null, "ext"), ["not an object"]);
  assert.equal(NS, "amethystus"); assert.equal(V, 1);
});

test("ledger: zero until real fills; net after every fee; duplicates ignored", () => {
  let L = newLedger();
  assert.equal(L.net, 0); assert.equal(L.wins + L.losses, 0); assert.equal(openCount(L), 0);
  const f = envelope("ext", "fill", good.fill[1]);
  L = applyExt(L, f); L = applyExt(L, f);
  assert.equal(L.fills, 1); assert.equal(openCount(L), 1); assert.ok(Math.abs(L.net + 0.24) < 1e-9, "a fill's fee is a real cost at once");
  L = applyExt(L, envelope("ext", "closed", good.closed[1]));
  assert.equal(openCount(L), 0); assert.equal(L.wins, 1); assert.ok(Math.abs(L.net - (4 - 0.48)) < 1e-9);
  L = applyExt(L, envelope("ext", "fill", { ...good.fill[1], decisionId: "d3" }));
  L = applyExt(L, envelope("ext", "closed", { ...good.closed[1], decisionId: "d3", pnl: 0.3 }));
  assert.equal(L.losses, 1, "a gross win smaller than its fees is a loss");
  assert.equal(applyExt(L, envelope("ext", "error", { message: "x" })), L);
});

// A stand-in window: postMessage dispatches to listeners with source = the window (like a real same-window post).
function fakeWindow() {
  const ls = new Set();
  const w = { addEventListener: (t, f) => ls.add(f), removeEventListener: (t, f) => ls.delete(f),
    postMessage: (data) => queueMicrotask(() => { for (const f of [...ls]) f({ source: w, data: structuredClone(data) }); }) };
  return w;
}
const flush = () => new Promise((r) => setTimeout(r, 5));

test("Link: handshake, validated inbound, state from Esc, relay fetch, no extension", async () => {
  const win = fakeWindow(); const got = [], statuses = [];
  // the extension end, as its content script would behave
  win.addEventListener("message", (ev) => {
    const m = ev.data; if (m.from !== "page") return;
    if (m.type === "hello") win.postMessage(envelope("ext", "hello", { app: "supercomputer", build: "2", cursor: "not-built" }));
    if (m.type === "fetch") win.postMessage(envelope("ext", "fetched", { id: m.payload.id, ok: true, status: 200, body: "<rss/>" }));
  });
  const link = new Link({ win, onMessage: (m) => got.push(m), onStatus: (s) => statuses.push(s), helloTimeoutMs: 50 }).start();
  await flush();
  assert.equal(link.connected, true); assert.equal(statuses.at(-1).ext.cursor, "not-built");
  win.postMessage(envelope("ext", "state", { state: "PAUSED", by: "esc" }));
  win.postMessage({ ...envelope("ext", "fill", { decisionId: "x" }) }); // invalid: dropped
  await flush();
  const st = got.filter((m) => m.type !== "hello"); assert.equal(st.length, 1); assert.equal(st[0].payload.by, "esc"); assert.equal(link.rejected, 1);
  assert.equal(await link.fetchText("https://cointelegraph.com/rss"), "<rss/>");
  link.stop();
  const lonely = new Link({ win: fakeWindow(), onStatus: (s) => statuses.push(s), helloTimeoutMs: 20 }).start();
  await new Promise((r) => setTimeout(r, 40));
  assert.equal(statuses.at(-1).connected, false);
  await assert.rejects(lonely.fetchText("https://x.y/"), /not connected/);
  lonely.stop();
});

test("Link: chrome.runtime.connect transport when an extension id is given", async () => {
  const win = fakeWindow(); const sent = []; let onMsg;
  win.chrome = { runtime: { connect: (id, o) => { assert.equal(id, "abcdefghijklmnopabcdefghijklmnop"); assert.equal(o.name, "amethystus");
    return { postMessage: (m) => { sent.push(m); if (m.type === "hello") queueMicrotask(() => onMsg(envelope("ext", "hello", { app: "supercomputer", build: "2", cursor: "ready" }))); },
      onMessage: { addListener: (f) => { onMsg = f; } }, onDisconnect: { addListener: () => {} }, disconnect: () => {} }; } } };
  const link = new Link({ win, extId: "abcdefghijklmnopabcdefghijklmnop", helloTimeoutMs: 50 }).start();
  await flush();
  assert.equal(link.connected, true); assert.equal(link.via, "runtime"); assert.equal(sent[0].type, "hello");
  link.send("state", { state: "STOPPED", by: "page" });
  assert.equal(sent.at(-1).payload.state, "STOPPED");
  link.stop();
});
