// ΑΠΟΛΛΩΝ
// The background bridge against a mocked Chrome: frozen tabs, quiet mode, eyes that never front, the chrome.* bridge.
//   node --test test/bridge.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { createBridge } from "../src/bg/bridge.js";
import { startLine } from "../src/page/line.js";

// A Chrome with tabs that can be healthy, hung (the page never answers), script-less (chrome://) or unpaintable.
function fakeChrome(tabs) {
  const calls = []; const store = {}; let nextId = 900;
  const T = new Map(tabs.map((t) => [t.id, { status: "complete", windowId: 1, index: 0, ...t }]));
  const pub = (t) => ({ id: t.id, windowId: t.windowId, index: t.index, active: !!t.active, title: t.title, url: t.url, status: t.status, discarded: !!t.discarded, lastAccessed: t.lastAccessed });
  const chrome = {
    calls, T,
    runtime: { lastError: null },
    storage: { local: { get: async (ks) => Object.fromEntries(ks.filter((k) => k in store).map((k) => [k, store[k]])), set: async (o) => { Object.assign(store, o); calls.push(["storage.set", o]); } } },
    windows: { update: async (id, o) => { calls.push(["windows.update", id, o]); } },
    tabs: {
      query: async (q = {}) => [...T.values()].filter((t) => !q.active || t.active).map(pub),
      get: async (id) => { const t = T.get(id); if (!t) throw new Error(`No tab with id: ${id}.`); return pub(t); },
      update: async (id, o) => { calls.push(["tabs.update", id, o]); return pub(T.get(id)); },
      reload: async (id) => { calls.push(["tabs.reload", id]); const t = T.get(id); if (!t.hung) { t.status = "loading"; setTimeout(() => { t.status = "complete"; }, 5); } },
      discard: async (id) => { calls.push(["tabs.discard", id]); const t = T.get(id); if (t.active) throw new Error("Cannot discard the active tab."); t.discarded = true; t.hung = false; return pub(t); },
      create: async (o) => { const t = { id: nextId++, url: o.url, title: "", active: !!o.active, windowId: o.windowId || 1, index: o.index || 0, status: "loading" }; T.set(t.id, t); calls.push(["tabs.create", o]); return pub(t); },
      remove: async (id) => { calls.push(["tabs.remove", id]); T.delete(id); },
      captureVisibleTab: async () => { calls.push(["captureVisibleTab"]); return "data:image/jpeg;base64,SCREEN"; },
      sendMessage: (id, msg, cb) => {
        const t = T.get(id); calls.push(["sendMessage", id, msg.c.type]);
        if (!t || t.noScript) { chrome.runtime.lastError = { message: "Could not establish connection. Receiving end does not exist." }; cb(undefined); chrome.runtime.lastError = null; return; }
        if (t.hung) return; // a frozen page: the content script never answers
        setTimeout(() => cb(msg.c.type === "ping" ? { ok: true, build: "855" } : { ran: msg.c.type, on: t.url }), 2);
      },
    },
    debugger: {
      attach: async (t) => { calls.push(["debugger.attach", t.tabId]); },
      detach: async (t) => { calls.push(["debugger.detach", t.tabId]); },
      sendCommand: (t, method, params) => {
        calls.push(["cdp", t.tabId, method]); const tab = T.get(t.tabId);
        if (method === "Page.captureScreenshot") return tab.noPaint ? new Promise(() => {}) : Promise.resolve({ data: `JPEG${t.tabId}` });
        if (method === "Runtime.evaluate") return tab.hung ? new Promise(() => {}) : Promise.resolve({ result: { value: `eval:${params.expression}` } });
        return Promise.resolve({});
      },
    },
  };
  return chrome;
}
const TABS = () => [
  { id: 1, url: "https://www.youtube.com/watch?v=x", title: "YouTube", active: true, lastAccessed: 50 },
  { id: 2, url: "https://pro.kraken.com/app/trade/btc-usd", title: "Kraken", lastAccessed: 40 },
  { id: 3, url: "https://app.fundednext.com/checkout", title: "FundedNext", hung: true, lastAccessed: 30 },
  { id: 4, url: "chrome://settings", title: "Settings", noScript: true, lastAccessed: 10 },
];
const fast = { relay: 120, probe: 60, shot: 80, cdp: 120, settle: 200, step: 20 };
const mk = (tabs = TABS()) => { const chrome = fakeChrome(tabs); return { chrome, B: createBridge({ chrome, build: "900", ms: fast }) }; };
const fronted = (chrome) => chrome.calls.filter((c) => c[0] === "tabs.update" || c[0] === "windows.update" || c[0] === "captureVisibleTab");

test("ping answers from the background; quiet is ON by default and a toggle is saved", async () => {
  const { chrome, B } = mk();
  assert.deepEqual(await B.run({ type: "ping" }), { ok: true, build: "900", where: "background", quiet: true });
  assert.deepEqual(await B.run({ type: "quiet", on: false }), { quiet: false });
  assert.deepEqual(chrome.calls.find((c) => c[0] === "storage.set")[1], { quiet: false });
  const again = createBridge({ chrome, build: "900", ms: fast }); assert.equal((await again.run({ type: "quiet" })).quiet, false, "a new service worker reads the saved flag");
});

test("tabs lists every tab, and probe:true marks the frozen one in well under a second", async () => {
  const { B } = mk(); const t0 = Date.now();
  const r = await B.run({ type: "tabs", probe: true });
  assert.ok(Date.now() - t0 < 1000);
  assert.deepEqual(r.tabs.map((t) => [t.id, t.answers]), [[1, true], [2, true], [3, false], [4, null]]);
});

test("look never fronts a tab: CDP picture of the asked tab, no tabs.update, no window focus, no captureVisibleTab", async () => {
  const { chrome, B } = mk();
  const r = await B.run({ type: "look", tab: "pro.kraken.com" });
  assert.equal(r.jpeg, "JPEG2"); assert.equal(r.front, false); assert.equal(r.how, "cdp");
  assert.deepEqual(fronted(chrome), [], "YouTube stays in front");
});

test("look on a background tab that does not paint answers an error in time, still without fronting", async () => {
  const tabs = TABS(); tabs[1].noPaint = true; const { chrome, B } = mk(tabs);
  const r = await B.run({ type: "look", tab: 2 });
  assert.match(r.error, /no picture of tab 2/); assert.match(r.fix, /force:true/); assert.deepEqual(fronted(chrome), []);
});

test("look force:true is the only way to the old screen picture (fronts the tab on purpose)", async () => {
  const { chrome, B } = mk();
  const r = await B.run({ type: "look", tab: 2, force: true });
  assert.equal(r.jpeg, "SCREEN"); assert.deepEqual(fronted(chrome).map((c) => c[0]), ["tabs.update", "windows.update", "captureVisibleTab"]);
});

test("front/activate is a no-op while quiet unless forced; works when quiet is off", async () => {
  const { chrome, B } = mk();
  assert.deepEqual(await B.run({ type: "front", tab: 2 }), { front: false, skipped: "quiet", tabId: 2 }); assert.deepEqual(fronted(chrome), []);
  assert.equal((await B.run({ type: "activate", tab: 2, force: true })).front, true);
  await B.run({ type: "quiet", on: false }); assert.equal((await B.run({ type: "front", tab: 2 })).front, true);
  assert.equal(fronted(chrome).filter((c) => c[0] === "tabs.update").length, 2);
});

test("reload: a healthy tab reloads in place", async () => {
  const { chrome, B } = mk();
  const r = await B.run({ type: "reload", tab: 2 });
  assert.equal(r.reloaded, true); assert.equal(r.how, "reload"); assert.equal(chrome.calls.filter((c) => c[0] === "tabs.discard").length, 0);
});

test("reload: a FROZEN background tab is replaced in the background (no soft attempt, no discard, never fronted)", async () => {
  const { chrome, B } = mk();
  const r = await B.run({ type: "reload", tab: "fundednext" });
  assert.equal(r.reloaded, true); assert.equal(r.how, "replace"); assert.equal(r.oldTabId, 3);
  assert.deepEqual(r.steps, ["probe: not answering", "replace", "closed the frozen tab"]);
  assert.deepEqual(chrome.calls.find((c) => c[0] === "tabs.create")[1], { url: "https://app.fundednext.com/checkout", windowId: 1, index: 1, active: false });
  assert.equal(chrome.calls.some((c) => c[0] === "tabs.discard" || c[0] === "tabs.reload"), false); assert.deepEqual(fronted(chrome), []);
  assert.ok(!chrome.T.has(3) && chrome.T.has(r.tabId));
});

test("reload: a FROZEN active tab is replaced by a fresh tab at the same address and place, still in front", async () => {
  const tabs = TABS(); tabs[0].active = false; tabs[2].active = true; const { chrome, B } = mk(tabs);
  const r = await B.run({ type: "reload", tab: 3 });
  assert.equal(r.how, "replace"); assert.equal(r.oldTabId, 3);
  assert.deepEqual(chrome.calls.find((c) => c[0] === "tabs.create")[1], { url: "https://app.fundednext.com/checkout", windowId: 1, index: 1, active: true });
  assert.ok(!chrome.T.has(3), "the frozen tab is closed"); assert.ok(chrome.T.has(r.tabId));
});

test("close and open: open stays in the background while quiet even if active was asked", async () => {
  const { chrome, B } = mk();
  assert.deepEqual(await B.run({ type: "close", tab: 3 }), { closed: 3, url: "https://app.fundednext.com/checkout" });
  const o = await B.run({ type: "open", url: "https://www.tradingview.com/chart/", active: true });
  assert.equal(o.opened.active, false); assert.match(o.skipped, /quiet/);
  assert.equal((await B.run({ type: "open", url: "https://x.test/", active: true, force: true })).opened.active, true);
});

test("page commands are relayed by tab: by host, by id, default = the Kraken tab (never the active YouTube tab)", async () => {
  const { chrome, B } = mk();
  assert.deepEqual(await B.run({ type: "click", text: "Buy" }), { tabId: 2, ran: "click", on: "https://pro.kraken.com/app/trade/btc-usd" });
  assert.equal((await B.run({ type: "read", tab: "youtube.com" })).tabId, 1);
  assert.equal((await B.run({ type: "read", tab: "active" })).tabId, 1);
  assert.ok(!chrome.calls.some((c) => c[0] === "sendMessage" && c[1] === 1 && c[2] === "click"));
});

test("a page command to a frozen tab answers 'hung' with the fix, instead of eating the whole wait", async () => {
  const { B } = mk(); const t0 = Date.now();
  const r = await B.run({ type: "click", tab: 3, text: "Greece" });
  assert.ok(Date.now() - t0 < 500); assert.equal(r.hung, true); assert.deepEqual(r.fix, { type: "reload", tab: 3 });
});

test("no Kraken tab and no tab given: a clear error with the tab list; a script-less page says so", async () => {
  const { B } = mk(TABS().filter((t) => t.id !== 2));
  const r = await B.run({ type: "click", text: "Buy" }); assert.match(r.error, /no tab/); assert.equal(r.tabs.length, 3);
  assert.match((await B.run({ type: "read", tab: 4 })).error, /no agent line/);
});

test("the chrome.* bridge: any API by name; unknown names are an error, not a crash", async () => {
  const { chrome, B } = mk();
  const r = await B.run({ type: "bg", api: "tabs.query", args: [{}] }); assert.equal(r.result.length, 4);
  await B.run({ type: "bg", api: "chrome.tabs.reload", args: [2] }); assert.ok(chrome.calls.some((c) => c[0] === "tabs.reload" && c[1] === 2));
  assert.match((await B.run({ type: "bg", api: "tabs.nope" })).error, /no chrome\.tabs\.nope/);
});

test("cdp and eval on any tab id from the background; the debugger attaches once per tab; a hung eval times out", async () => {
  const { chrome, B } = mk();
  assert.equal((await B.run({ type: "eval", tab: 2, js: "1+1" })).value, "eval:1+1");
  assert.deepEqual((await B.run({ type: "cdp", tab: 2, method: "Page.reload", params: {} })).result, {});
  assert.equal(chrome.calls.filter((c) => c[0] === "debugger.attach").length, 1);
  assert.match((await B.run({ type: "eval", tab: 3, js: "1" })).error, /Runtime\.evaluate did not answer/);
});

test("through the line: the background answers while a tab is frozen, and a hung relay does not block what follows for long", async () => {
  class WS { static last; constructor(u) { this.url = u; this.sent = []; this.readyState = 0; WS.last = this; setTimeout(() => { this.readyState = 1; this.onopen && this.onopen(); }, 2); } send(m) { this.sent.push(m); } close() {} }
  const { B } = mk();
  const L = startLine({ host: "bg", build: "900", run: (c) => B.run(c), WS, fetchFn: async () => ({ json: async () => null }), pollMs: 5000 });
  await new Promise((r) => setTimeout(r, 10)); const ws = WS.last; assert.match(ws.url, /host=bg&build=900$/);
  const t0 = Date.now();
  for (const c of [{ id: "a", type: "click", tab: 3, text: "Greece" }, { id: "b", type: "reload", tab: 3 }, { id: "c", type: "tabs" }]) ws.onmessage({ data: JSON.stringify(c) });
  while (ws.sent.length < 3 && Date.now() - t0 < 3000) await new Promise((r) => setTimeout(r, 10));
  L.stop();
  const out = ws.sent.map((m) => JSON.parse(m));
  assert.deepEqual(out.map((x) => x.id), ["a", "b", "c"]); assert.equal(out[0].hung, true); assert.equal(out[1].how, "replace"); assert.equal(out[2].tabs.length, 4, "frozen tab replaced: still four tabs");
  assert.ok(Date.now() - t0 < 1500, `all three answered in ${Date.now() - t0} ms`);
});

test("a frozen tab whose debugger attach never returns cannot hold the line (found by the real-Chromium simulation)", async () => {
  const { chrome } = mk(); chrome.debugger.attach = (t) => (chrome.T.get(t.tabId).hung ? new Promise(() => {}) : Promise.resolve());
  const B = createBridge({ chrome, build: "900", ms: { ...fast, attach: 80, ceiling: 300 } });
  const t0 = Date.now(); const r = await B.run({ type: "look", tab: 3 });
  assert.match(r.error, /debugger\.attach did not answer/); assert.ok(Date.now() - t0 < 400);
  assert.equal((await B.run({ type: "ping" })).ok, true, "the next command answers");
  // the ceiling: a handler that never settles still answers
  chrome.tabs.query = () => new Promise(() => {}); const t1 = Date.now(); const z = await B.run({ type: "tabs" });
  assert.match(z.error, /tabs did not answer in 300 ms/); assert.ok(Date.now() - t1 < 500);
});
