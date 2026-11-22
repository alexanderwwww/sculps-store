// ΑΠΟΛΛΩΝ
// The glide must end even where Chrome gives no animation frames (a tab not in front): Hyperliquid, 2026-11-22.
import { test } from "node:test";
import assert from "node:assert/strict";
import { Overlay } from "../src/page/overlay.js";
const cl = () => ({ add() {}, remove() {}, toggle() {}, contains: () => false });
const fake = () => ({ pos: { x: 0, y: 0 }, cur: { classList: cl() }, trail: { classList: cl(), style: {} }, placed: [], place(p) { this.placed.push(p); }, showTrail() {} });
const move = (o, ...a) => Overlay.prototype.moveTo.apply(o, a);

test("hidden tab: the cursor jumps and the step goes on at once", async () => {
  globalThis.document = { hidden: true }; globalThis.requestAnimationFrame = () => {};
  const o = fake(), t = Date.now(); await move(o, 300, 200); assert.ok(Date.now() - t < 50); assert.deepEqual(o.pos, { x: 300, y: 200 });
});
test("frames stop mid-glide: it still ends by its own clock at the target", async () => {
  globalThis.document = { hidden: false }; globalThis.requestAnimationFrame = () => {}; // never calls back
  const o = fake(), t = Date.now(); await move(o, 400, 100, { ms: 200 }); const took = Date.now() - t;
  assert.ok(took >= 550 && took < 1200, `took ${took}`); assert.deepEqual(o.pos, { x: 400, y: 100 });
});
test("normal frames: it glides and lands on the target", async () => {
  globalThis.document = { hidden: false }; globalThis.requestAnimationFrame = (f) => setTimeout(() => f(performance.now()), 16);
  const o = fake(); await move(o, 120, 80, { ms: 150 }); assert.deepEqual(o.pos, { x: 120, y: 80 }); assert.ok(o.placed.length > 3);
});
test("halt still stops a glide", async () => {
  globalThis.document = { hidden: false }; globalThis.requestAnimationFrame = (f) => setTimeout(() => f(performance.now()), 16);
  const o = fake(); await assert.rejects(move(o, 500, 500, { ms: 400, isHalted: () => true }), /halted/);
});
