// TEST HARNESS ONLY: plays the supercomputer extension's side of the contract over window.postMessage, the way its
// content script will. Loaded by index.html?harness=1 (the page then shows a red "TEST HARNESS" banner) and by the tests.
// It never trades: fills and profits it sends are the test's own numbers, driven through window.__fakeExt.
import { envelope, validate } from "../src/contract.js";

const fake = {
  received: [], invalid: [], cursor: "not-built",
  send(type, payload) { const env = envelope("ext", type, payload); window.postMessage(env, "*"); return env; },
  pressEsc() { return this.send("state", { state: "PAUSED", by: "esc" }); },
  fill(p) { return this.send("fill", { orderId: `o${Date.now()}`, fee: 0, ts: Date.now(), ...p }); },
  closed(p) { return this.send("closed", { fee: 0, ts: Date.now(), ...p }); },
  account(p) { return this.send("account", { ts: Date.now(), ...p }); },
  last(type) { return [...this.received].reverse().find((m) => m.type === type) || null; },
};
window.__fakeExt = fake;
window.addEventListener("message", (ev) => {
  if (ev.source !== window) return;
  const m = ev.data; if (!m || m.ns !== "amethystus" || m.from !== "page") return;
  const errs = validate(m, "page");
  if (errs.length) { fake.invalid.push({ m, errs }); return; }
  fake.received.push(m);
  if (m.type === "hello") fake.send("hello", { app: "supercomputer (FAKE)", build: "test", cursor: fake.cursor });
  if (m.type === "fetch") fake.send("fetched", { id: m.payload.id, ok: false, status: 501, body: "" }); // the fake has no host permissions
});
