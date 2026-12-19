// ΑΠΟΛΛΩΝ
// The agent line client: pushed over a socket, polled only while the socket is down, each command run once.
import { test } from "node:test";
import assert from "node:assert/strict";
import { startLine } from "../src/page/line.js";
class FakeWS { static last = null; constructor(url) { this.url = url; this.sent = []; this.readyState = 0; FakeWS.last = this; setTimeout(() => { this.readyState = 1; this.onopen && this.onopen(); }, 5); } send(m) { this.sent.push(m); } close() { this.onclose && this.onclose(); } }
const tick = (ms = 30) => new Promise((r) => setTimeout(r, ms));

test("a pushed command runs once and its answer goes back over the socket", async () => {
  const ran = []; const L = startLine({ host: "h", build: "705", run: async (c) => { ran.push(c.id); return { ok: 1 }; }, WS: FakeWS, fetchFn: async () => ({ json: async () => null }), pollMs: 20 });
  await tick(); const ws = FakeWS.last; assert.match(ws.url, /^wss:\/\/.+\/agent\/ws\?host=h&build=705$/);
  ws.onmessage({ data: JSON.stringify({ id: "a", type: "ping" }) }); ws.onmessage({ data: JSON.stringify({ id: "a", type: "ping" }) }); ws.onmessage({ data: "pong" });
  await tick(); L.stop(); assert.deepEqual(ran, ["a"]); assert.deepEqual(JSON.parse(ws.sent[0]), { id: "a", type: "ping", host: "h", ok: 1 });
});
test("while the socket is down it polls, and never runs the same id twice", async () => {
  const ran = [], posted = []; let n = 0;
  const fetchFn = async (url, o) => { if (o && o.method === "POST") { posted.push(JSON.parse(o.body)); return {}; } n++; return { json: async () => (n <= 3 ? { id: "p", type: "ping" } : null) }; };
  const L = startLine({ host: "h", build: "705", run: async (c) => { ran.push(c.id); return {}; }, WS: null, fetchFn, pollMs: 10 });
  await tick(120); L.stop(); assert.deepEqual(ran, ["p"]); assert.ok(posted.length >= 1 && posted.every((x) => x.id === "p"), "the same answer, never a rerun");
});
test("no polling while the socket is up", async () => {
  let polls = 0; const L = startLine({ host: "h", build: "1", run: async () => ({}), WS: FakeWS, fetchFn: async () => { polls++; return { json: async () => null }; }, pollMs: 10 });
  await tick(80); L.stop(); assert.equal(polls <= 1, true, `polled ${polls} times with the socket open`);
});
test("commands run one after another, in order", async () => {
  const log = []; const L = startLine({ host: "h", build: "804", run: async (c) => { log.push("start " + c.id); await tick(c.id === "slow" ? 60 : 5); log.push("end " + c.id); return {}; }, WS: FakeWS, fetchFn: async () => ({ json: async () => null }), pollMs: 1000 });
  await tick(); const ws = FakeWS.last; ws.onmessage({ data: JSON.stringify({ id: "slow", type: "fill" }) }); ws.onmessage({ data: JSON.stringify({ id: "fast", type: "click" }) });
  await tick(150); L.stop(); assert.deepEqual(log, ["start slow", "end slow", "start fast", "end fast"]);
});
test("a repeated id sends the same answer again and does not rerun", async () => {
  let runs = 0; const L = startLine({ host: "h", build: "804", run: async () => { runs++; return { ok: runs }; }, WS: FakeWS, fetchFn: async () => ({ json: async () => null }), pollMs: 1000 });
  await tick(); const ws = FakeWS.last; ws.onmessage({ data: JSON.stringify({ id: "x", type: "click" }) }); await tick(); ws.onmessage({ data: JSON.stringify({ id: "x", type: "click" }) }); await tick();
  L.stop(); assert.equal(runs, 1); assert.equal(ws.sent.length, 2); assert.equal(ws.sent[0], ws.sent[1]);
});
