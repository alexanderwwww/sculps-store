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

test("retest: off by default; on, every signal gets a state that obeys its own rules, for all three levels", () => {
  assert.ok(xscalper(fx).signals.every((s) => !("retest" in s)));
  for (const bars of [fx, wave]) for (const retestLevel of ["atr", "open", "band"]) for (const major of [false, true]) {
    const r = xscalper(bars, { retest: true, retestLevel, major });
    assert.deepEqual(r.signals.map(({ retest, ...s }) => s), xscalper(bars, { major }).signals, "retest never moves or drops a signal");
    r.signals.forEach((s, k) => {
      const R = s.retest, d = s.side === "BUY" ? 1 : -1, nextI = r.signals[k + 1] ? r.signals[k + 1].i : Infinity;
      assert.equal(R.deadlineI, s.i + 5); assert.ok(["pending", "confirmed", "failed", "none"].includes(R.state));
      if (R.state === "confirmed") {
        assert.ok(R.i > s.i && R.i <= R.deadlineI && R.i < nextI); assert.equal(R.price, bars[R.i].c);
        assert.ok(d * (bars[R.i].c - bars[R.i].o) > 0, "the confirmation candle closes in the signal's direction");
      }
      if (R.state === "failed") assert.ok(R.i > s.i && R.i <= R.deadlineI);
      if (R.state === "pending") assert.ok(R.deadlineI > bars.length - 1, "pending only while the window is still open");
    });
  }
  // the wave produces confirmed retests and at least one other outcome
  const r = xscalper(wave, { retest: true }), s = r.signals.find((x) => x.retest.state === "confirmed");
  assert.ok(s, "the wave has confirmed retests");
  const counts = {}; for (const x of r.signals) counts[x.retest.state] = (counts[x.retest.state] || 0) + 1;
  assert.ok(Object.keys(counts).length >= 2, JSON.stringify(counts));
});

test("retest never repaints: a resolved state stays the same when more bars arrive", () => {
  for (const bars of [fx, wave]) {
    const full = xscalper(bars, { retest: true }).signals;
    for (let k = 60; k <= bars.length; k += 23) {
      for (const s of xscalper(bars.slice(0, k), { retest: true }).signals) {
        const f = full.find((x) => x.i === s.i);
        if (s.retest.state === "pending") assert.ok(s.retest.deadlineI > k - 1);
        else assert.deepEqual(s.retest, f.retest, `signal ${s.i} cut at ${k}`);
      }
    }
  }
});

// 5-minute candles: a slow wave with wiggles, 3 weeks
const w5 = (() => { let p = 100; const b = []; for (let i = 0; i < 6000; i++) { const o = p; p = 100 + 8 * Math.sin(i / 90) + 1.4 * Math.sin(i / 4) + 0.5 * Math.sin(i * 1.3);
  b.push({ t: Date.UTC(2026, 0, 5) + i * 300000, o, h: Math.max(o, p) + 0.2, l: Math.min(o, p) - 0.2, c: p, v: 100 }); } return b; })();
test("vote: off by default; on, 5m+15m tags alternate, agree with rows[].vote, carry their strength, and never repaint", () => {
  assert.deepEqual(xscalper(w5, { vote: false }), xscalper(w5));
  const r = xscalper(w5, { vote: true });
  assert.ok(r.signals.length >= 4);
  for (let k = 1; k < r.signals.length; k++) assert.notEqual(r.signals[k].side, r.signals[k - 1].side);
  for (const s of r.signals) {
    assert.equal(r.rows[s.i].vote, s.side === "BUY" ? 1 : -1); assert.notEqual(r.rows[s.i - 1].vote, r.rows[s.i].vote);
    assert.deepEqual(s.vote.tfs, [5, 15]); assert.match(s.vote.strength, /^[5-7]\/7 [5-7]\/7$/, "2/3 of 7 = at least 5 on each timeframe");
  }
  const maj = xscalper(w5, { vote: { rule: "majority" } }).signals;
  assert.ok(maj.length >= r.signals.length && maj.every((s) => /^[4-7]\/7 [4-7]\/7$/.test(s.vote.strength)));
  const v8 = xscalper(w5, { vote: { d4h: "voter" } }).signals; assert.ok(v8.every((s) => /\/8 .*\/8$/.test(s.vote.strength)));
  for (let k = 400; k <= w5.length; k += 571) assert.deepEqual(xscalper(w5.slice(0, k), { vote: true }).signals, r.signals.filter((s) => s.i < k), `cut at ${k}`);
  // an hourly chart votes on its own candles
  const h1 = w5.filter((_, i) => i % 12 === 0).map((b) => ({ ...b }));
  assert.ok(xscalper(h1, { vote: true }).signals.every((s) => s.vote.tfs.length === 1 && s.vote.tfs[0] === 60));
});

test("the function still works on its own (the worker injects xscalper.toString() into the chart page)", () => {
  const alone = new Function(`return (${xscalper.toString()})`)();
  for (const opt of [undefined, { major: true, retest: true }, { vote: true, retest: true }, { vote: { tfs: [5, 15, 60], d4h: "gate" } }])
    assert.deepEqual(alone(w5, opt), xscalper(w5, opt));
});
