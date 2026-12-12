import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { predictPath, zigzag, fibLevels, nearestLevel, modelDirection, atr } from "../src/predict.js";

// up leg 100 -> 200, then a pullback to 160
function series() {
  const c = [], push = (p) => { const t = 1_795_000_000 + c.length * 300; c.push({ t, o: p, h: p + 1, l: p - 1, c: p, v: 1 }); };
  for (let i = 0; i < 20; i++) push(100);
  for (let i = 0; i <= 50; i++) push(100 + i * 2);
  for (let i = 1; i <= 20; i++) push(200 - i * 2);
  return c;
}

test("zigzag finds the swing low and high", () => {
  const piv = zigzag(series(), 3);
  const last2 = piv.slice(-2);
  assert.equal(last2[0].type, "L"); assert.equal(last2[1].type, "H");
  assert.ok(Math.abs(last2[0].p - 99) < 1e-9); assert.ok(Math.abs(last2[1].p - 201) < 1e-9);
});
test("fib levels of a leg: 61.8% retrace and 161.8% extension", () => {
  const L = fibLevels(100, 200);
  assert.ok(Math.abs(L.find((l) => l.r === 0.618).price - 138.2) < 1e-9);
  assert.ok(Math.abs(L.find((l) => l.r === 1.618).price - 261.8) < 1e-9);
  assert.equal(nearestLevel(L, 160, -1).r, 0.5); // 150 is the nearest level below 160
  assert.ok(Math.abs(nearestLevel(L, 160, 1).price - 161.8) < 1e-9);  // 38.2% retrace just above
  assert.ok(Math.abs(nearestLevel(L, 160, 1, 5).price - 176.4) < 1e-9); // with a 5-point minimum gap: 23.6%
});
test("predictPath: one line, N points at the chart's timeframe, toward the fib level in the model's direction", () => {
  const c = series(), P = c[c.length - 1].c;
  const up = predictPath(c, "5m", { pUp: 0.9, steps: 12, gain: 1 });
  assert.equal(up.points.length, 12);
  assert.equal(up.points[0].t - c[c.length - 1].t, 600); // close of the next 5m candle
  assert.equal(up.points[1].t - up.points[0].t, 300);
  assert.ok(up.target.price > P);
  const end = up.points[11].price;
  assert.ok(Math.abs(end - (P + 0.8 * (up.target.price - P))) < 1e-9); // pull = gain * 2|p-0.5| = 0.8
  for (let k = 1; k < 12; k++) assert.ok(up.points[k].price >= up.points[k - 1].price); // monotone ease
  const down = predictPath(c, "5m", { pUp: 0.2 });
  assert.ok(down.points[11].price < P && down.target.price < P);
  const flat = predictPath(c, "1h", { pUp: 0.5 });
  assert.ok(flat.points.every((p) => p.price === P));
  assert.equal(predictPath(c, "1m", { pUp: 0.9, gain: 0 }).points[11].price, P);
  assert.throws(() => predictPath(c, "2m", {}));
});
test("predictPath reads the build-1 model when given 1m bars", () => {
  const model = JSON.parse(fs.readFileSync(new URL("../../model/model.json", import.meta.url)));
  const bars = []; let p = 60000;
  for (let i = 0; i < 700; i++) { const o = p; p *= 1 + Math.sin(i / 7) * 0.0006; bars.push({ t: 1_795_000_000 + i * 60, o, h: Math.max(o, p) * 1.0002, l: Math.min(o, p) * 0.9998, c: p, v: 1 + (i % 5) }); }
  const pu = modelDirection(model, bars, "15m");
  assert.ok(pu > 0 && pu < 1);
  const r = predictPath(bars.slice(-100), "1m", { model, bars1m: bars });
  assert.equal(r.pUp, modelDirection(model, bars, "1m"));
  assert.equal(modelDirection(model, bars.slice(0, 100), "1m"), null); // not enough history -> no direction
  assert.ok(atr(bars) > 0);
});
