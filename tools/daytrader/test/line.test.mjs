// node --test test/line.test.mjs : the agent line v7 (per-id answers, long-poll, send-and-wait, host-less -> background)
// against a mocked Durable Object, driven through the real /agent/* route code.
import test from "node:test";
import assert from "node:assert/strict";
import { Line, agentRoute, LINE_VER, KEEP_MS, LEGACY_HOST } from "../src/line.mjs";

class FakeStorage {
  constructor() { this.m = new Map(); }
  async get(k) { return this.m.has(k) ? structuredClone(this.m.get(k)) : undefined; }
  async put(k, v) { this.m.set(k, structuredClone(v)); }
  async delete(k) { for (const x of [].concat(k)) this.m.delete(x); }
  async setAlarm() {}
}
class FakeSocket { constructor(host, build) { this.readyState = 1; this.sent = []; this.att = { host, build, at: Date.now() }; } send(m) { this.sent.push(JSON.parse(m)); } deserializeAttachment() { return this.att; } }
function fakeNS({ old } = {}) {
  const objs = new Map();
  const make = (name) => {
    if (name === `line-${LINE_VER - 1}` && old) return old;
    const st = { storage: new FakeStorage(), sockets: [], getWebSockets(tag) { return this.sockets.filter((s) => !tag || s.att.host === tag); }, acceptWebSocket() {}, setWebSocketAutoResponse() {} };
    const line = new Line(st); line.sock = (host, build = 856) => { const s = new FakeSocket(host, build); st.sockets.push(s); return s; };
    return { line, fetch: (url, init) => line.fetch(new Request(url, init)) };
  };
  return { objs, idFromName: (n) => n, get(n) { if (!objs.has(n)) objs.set(n, make(n)); return objs.get(n); } };
}
const BASE = "https://daytrader.test/agent";
const api = (ns) => async (path, body, method) => (await agentRoute(new Request(BASE + path, { method: method || (body ? "POST" : "GET"), body: body ? JSON.stringify(body) : undefined }), ns)).json();
const cur = (ns) => ns.get(`line-${LINE_VER}`).line;

test("an answer is found by its id after 100 newer answers (the last-40 list used to lose it)", async () => {
  const ns = fakeNS(), A = api(ns);
  const c = await A("/cmd", { host: "www.tradingview.com", type: "tabs" });
  await A("/result", { id: c.id, type: "tabs", tabs: [1, 2] });
  for (let i = 0; i < 100; i++) await A("/result", { id: `bot${i}`, type: "read" });
  assert.equal((await A("/results")).results.some((x) => x.id === c.id), false, "gone from the list, as before");
  assert.deepEqual((await A(`/result?id=${c.id}`)).result.tabs, [1, 2]);
});

test("long-poll: GET /agent/result?wait= returns the moment the answer lands, not on a 0.5 s tick", async () => {
  const ns = fakeNS(), A = api(ns); const c = await A("/cmd", { host: "h", type: "ping" });
  const t0 = Date.now(); setTimeout(() => A("/result", { id: c.id, ok: true }), 150);
  const r = await A(`/result?id=${c.id}&wait=10`);
  assert.equal(r.result.ok, true); assert.ok(Date.now() - t0 < 600, `${Date.now() - t0} ms`);
});

test("long-poll gives up at its wait and says timeout", async () => {
  const ns = fakeNS(), A = api(ns); const t0 = Date.now();
  assert.deepEqual(await A("/result?id=nope&wait=1"), { result: null, timeout: true }); assert.ok(Date.now() - t0 >= 950);
});

test("send and wait in one call: POST /agent/cmd?wait= over the background's socket", async () => {
  const ns = fakeNS(), A = api(ns); const bg = cur(ns).sock("bg");
  const p = A("/cmd?wait=10", { type: "tabs" });
  while (!bg.sent.length) await new Promise((r) => setTimeout(r, 5));
  const c = bg.sent[0]; assert.equal(c.host, "bg"); assert.equal(c.anyHost, true);
  await cur(ns).webSocketMessage(bg, JSON.stringify({ id: c.id, type: "tabs", host: "bg", tabs: [{ id: 7 }] }));
  const r = await p; assert.equal(r.id, c.id); assert.deepEqual(r.result.tabs, [{ id: 7 }]); assert.equal(r.timeout, undefined);
});

test("a command without a host goes to the background when it is on the line, else to Kraken as before", async () => {
  const ns = fakeNS(), A = api(ns);
  assert.equal((await A("/cmd", { type: "ping" })).host, LEGACY_HOST, "no background yet (old build): the old default");
  const bg = cur(ns).sock("bg"), kr = cur(ns).sock(LEGACY_HOST);
  assert.equal((await A("/cmd", { type: "ping" })).host, "bg"); assert.equal(bg.sent.length, 1); assert.equal(kr.sent.length, 0, "the background one did not go to Kraken");
  assert.equal((await A("/cmd", { type: "click", host: "pro.kraken.com" })).host, LEGACY_HOST, "an explicit host is never rerouted");
  assert.deepEqual(kr.sent.map((c) => c.type), ["ping", "click"], "Kraken: the old-default ping and the explicit click, nothing meant for bg");
});

test("after the deploy, answers from tabs still on the previous line object (v6, no 'get') are found too", async () => {
  const oldResults = [{ id: "old1", at: Date.now(), from: "v6" }];
  const old = { fetch: async (_u, init) => { const b = JSON.parse(init.body); if (b.op === "results") return Response.json({ results: oldResults, live: {} }); if (b.op === "get") return Response.json({ error: "unknown op get" }, { status: 400 }); return Response.json({ ok: true, pushed: false }); } };
  const ns = fakeNS({ old }), A = api(ns);
  assert.equal((await A("/result?id=old1&wait=2")).result.from, "v6");
});

test("answers older than 15 minutes are dropped from storage; each id answers once", async () => {
  const ns = fakeNS(), A = api(ns), L = cur(ns), st = L.st;
  await st.put("r:ancient", { id: "ancient" }); await st.put("ri", [["ancient", Date.now() - KEEP_MS - 1]]);
  await A("/result", { id: "n1", v: 1 }); await A("/result", { id: "n1", v: 2 });
  assert.equal(await st.get("r:ancient"), undefined); assert.equal((await A("/result?id=n1")).result.v, 1);
  assert.deepEqual((await st.get("ri")).map(([k]) => k), ["n1"]);
});
