// X Scalper opt.major (24 Nov 2026): off by default and byte-identical when off; on, one signal per big turn, never repainted.
//   node --test tools/supercomputer/pine/xscalper.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { xscalper } from "./xscalper.js";
const HERE = dirname(fileURLToPath(import.meta.url));
const fx = JSON.parse(readFileSync(join(HERE, "fixture-btc-15m.json"), "utf8"));
// a slow wave (10 big turns) with fast wiggles on top
const wave = (() => { let p = 100; const b = []; for (let i = 0; i < 1200; i++) { const o = p; p = 100 + 10 * Math.sin(i / 32) + 1.6 * Math.sin(i / 2.5) + 0.6 * Math.sin(i * 1.7);
  b.push({ t: i * 60000, o, h: Math.max(o, p) + 0.3, l: Math.min(o, p) - 0.3, c: p, v: 100 }); } return b; })();

test("major is off by default: same output as no option and as major:false", () => {
  assert.deepEqual(xscalper(fx, { major: false }), xscalper(fx));
  assert.ok(xscalper(fx).rows.every((r) => !("minorDir" in r)));
});

test("major: one signal per big turn, the wiggles that flip the calibrated trend print nothing", () => {
  const base = xscalper(wave), m = xscalper(wave, { major: true });
  const turns = []; for (let k = 0; k < 40; k++) { const x = Math.round(32 * (Math.PI / 2 + (k * Math.PI))); if (x < 1200) turns.push(x); }
  assert.ok(base.signals.length >= 3 * m.signals.length, `calibrated ${base.signals.length} vs major ${m.signals.length}`);
  for (let i = 1; i < m.signals.length; i++) assert.notEqual(m.signals[i].side, m.signals[i - 1].side, "sides alternate");
  // every big turn after warm-up gets exactly one signal of the right side within 40 bars after it
  for (const x of turns.slice(1)) {
    const top = Math.sin(x / 32) > 0, hit = m.signals.filter((s) => s.i > x && s.i <= x + 40);
    assert.equal(hit.length, 1, `turn at ${x}`); assert.equal(hit[0].side, top ? "SELL" : "BUY");
  }
  for (const s of m.signals) { assert.equal(m.rows[s.i].dir, s.side === "BUY" ? 1 : -1); assert.notEqual(m.rows[s.i - 1].dir, m.rows[s.i].dir); }
  assert.deepEqual(m.rows.map((r) => r.minorDir), base.rows.map((r) => r.dir), "minorDir keeps the calibrated trend");
  assert.deepEqual(m.last, { side: m.signals.at(-1).side, entry: m.signals.at(-1).entry });
});

test("major never repaints: cutting the chart at any bar leaves every earlier signal exactly where it was", () => {
  for (const bars of [fx, wave]) {
    const full = xscalper(bars, { major: true }).signals;
    for (let k = 40; k <= bars.length; k += 37) {
      const cut = xscalper(bars.slice(0, k), { major: true }).signals;
      assert.deepEqual(cut, full.filter((s) => s.i < k), `cut at ${k}`);
    }
  }
});
