// lens unit tests: the path math, the chart grid, the names, the BTC setup trade plan, and the published engine bundle.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import path from "node:path"; import vm from "node:vm"; import { createRequire } from "node:module";
const req = createRequire(import.meta.url), EXT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "../ext");
const CR = req(path.join(EXT, "core.js")), LP = req(path.join(EXT, "path.js")), LS = req(path.join(EXT, "setups.js"));
globalThis.ChartRead = CR; globalThis.LensPath = LP; globalThis.LensSetups = LS;
const L = req(path.join(EXT, "lens.js"));
const b = fs.readFileSync(path.join(EXT, "memory", "mem.bin")), ix = CR.memIndex({ bin: b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), meta: JSON.parse(fs.readFileSync(path.join(EXT, "memory", "mem.json"))) });

test("path = the per-step median of the look-alikes' next candles, in today's ATR, from today's close", () => {
  // a real window from the memory (NQ 15m, Dukascopy), searched causally
  const si = ix.meta.series.findIndex(s => s.name === "duka_NAS100_15m"), [, st, len] = ix.meta.blocks.find(x => x[0] === si);
  const s0 = st + len - 400, q = CR.memBars(ix, s0, 60, 0), found = CR.alignAll([ix], q, { tq: q[59].t });
  assert.ok(found.matches.length >= 8, "enough matches for a path: " + found.matches.length);
  const P = 20000, A = 25, H = 12, p = LP.predictPath(CR.memBars, found.matches, 60, H, P, A);
  assert.equal(p.steps.length, H); assert.equal(p.n, found.matches.length);
  assert.equal(p.steps[0].o, P);
  for (let k = 1; k < H; k++) assert.ok(Math.abs(p.steps[k].o - p.steps[k - 1].c) < 1e-9, "each candle opens at the previous median close");
  // step 5's close, recomputed by hand
  const f = found.matches.map(x => { const m = CR.memBars(ix, x.s, 60, H), e = 59; let tr = 0; for (let j = e - 13; j <= e; j++) tr += Math.max(m[j].h - m[j].l, Math.abs(m[j].h - m[j - 1].c), Math.abs(m[j].l - m[j - 1].c));
    return (m[e + 5].c - m[e].c) / (tr / 14); }).sort((a, b) => a - b);
  const med = f.length % 2 ? f[f.length >> 1] : (f[f.length / 2 - 1] + f[f.length / 2]) / 2;
  assert.ok(Math.abs(p.steps[4].c - (P + med * A)) < 1e-6, "step 5 close = today's close + median move x today's ATR");
  for (const s of p.steps) { assert.ok(s.h >= Math.max(s.o, s.c) && s.l <= Math.min(s.o, s.c), "a real candle"); assert.ok(s.lo <= s.c + 1e-9 && s.c <= s.hi + 1e-9, "median inside the middle half"); }
  assert.equal(LP.predictPath(CR.memBars, found.matches.slice(0, 7), 60, H, P, A), null, "under 8 look-alikes: no path");
});
test("the grid puts a time on his chart's own x and a price on its own y", () => {
  const tv = { pane: { left: 100, top: 50, width: 600, height: 400 }, barSpacing: 10, price: { from: 100, to: 200 }, lastBar: 1003 * 60,
    times: [[0, 1000 * 60], [10, 1001 * 60], [20, 1002 * 60], [30, 1003 * 60], [40, null]] };
  const g = L.grid(tv, { x: 120, y: 60, w: 300, h: 200 });
  assert.equal(g.xOfT(1003 * 60e3), 100 + 35 - 120, "centre of the last candle, in the glass's pixels");
  assert.equal(g.yOf(150), 50 + 200 - 60); assert.equal(g.pOf(g.yOf(137.5)), 137.5);
  assert.equal(L.grid({ ...tv, times: null }, { x: 0, y: 0 }), null, "no chart object: no grid (own-scale drawing)");
});
test("names: sweep, failed breakout, breakout, structure, liquidation cascade, trend", () => {
  const bars = Array.from({ length: 80 }, (_, i) => ({ t: i * 9e5, o: 100, h: 101, l: 99, c: 100, v: 10 }));
  bars[78] = { t: 78 * 9e5, o: 100, h: 100.5, l: 93, c: 93.5, v: 50 };   // 7.5 x ATR 1, 5x volume, red
  const res = { used: [...bars, { t: 80 * 9e5, o: 93.5, h: 94, l: 93, c: 93.8, v: 1 }], live: true, analysis: { atr: 1 }, ctx: { failed: -1, bos: 1, choch: 0, atrPct: 0.2 },
    crt: { state: "swept-high", side: "high", hi: 102, lo: 98, ref: "4h" }, trends: [{ dir: 1 }, { dir: 1 }, { dir: 1 }, { dir: -1 }, { dir: 0 }] };
  const t = L.tags(res), ks = t.list.map(x => x.k);
  assert.deepEqual(ks.slice(0, 3), ["liquidation", "sweep", "failed"]); assert.ok(ks.includes("bos"));
  assert.match(t.list[0].t, /Liquidation cascade: a 7\.5× ATR down candle on 5\.0× volume/);
  assert.equal(t.trend.dir, 1); assert.match(t.trend.t, /Uptrend on 3 of 5/);
  const quiet = L.tags({ ...res, used: bars.slice(0, 70), ctx: { atrPct: 0.2 }, crt: { state: "inside", ref: "4h" }, trends: [{ dir: 0 }, { dir: 0 }, { dir: 0 }] });
  assert.equal(quiet.list[0].k, "range");
});
test("BTC setups: the tested trade plan (stop clamp, max stop, not late, fee gate)", () => {
  const p = LS.plan("R1", { e: 60000, stop: 60600, edge: 60100 });
  assert.ok(p.ok); assert.equal(p.side, "SHORT"); assert.equal(p.target, 60000 - 3 * 600); assert.equal(p.exitAfterMin, 360);
  assert.equal(LS.plan("R1", { e: 60000, stop: 60060, edge: 60010 }).stop, 60000 * 1.0025, "stop under 0.25% is widened to 0.25%");
  assert.equal(LS.plan("R1", { e: 60000, stop: 61500, edge: 60100 }).ok, false, "over the 2% cap on 15m: refused");
  assert.match(LS.plan("R1", { e: 58000, stop: 60600, edge: 60100 }).why || "", /cap|late/);
  assert.equal(LS.plan("R2", { e: 60000, stop: 59900, edge: 60010 }).ok, false, "price above the stop");
  const w = LS.alexWindow(Date.UTC(2026, 10, 30, 14, 0)); assert.equal(w.on, true); assert.equal(w.size, 0.5, "Mon 16:00 Athens = day window, half size");
  assert.equal(LS.alexWindow(Date.UTC(2026, 10, 28, 21, 0)).on, false, "Saturday 23:00 Athens: no window");
  assert.equal(LS.alexWindow(Date.UTC(2026, 11, 1, 22, 30)).on, true, "Tue 00:30 Athens: the Monday night window");
});
test("the engine bundle published for self-update mounts the same engine", () => {
  const code = ["core.js", "path.js", "setups.js", "lens.js"].map(f => fs.readFileSync(path.join(EXT, f), "utf8")).join("\n;\n");
  const sb = { Intl, Date, Math, JSON, console, setTimeout, Promise, Map, Set, Symbol, Float64Array, Float32Array, Int16Array, Int32Array, Uint32Array, ArrayBuffer, Number, String, Array, Object, Error, RegExp, isFinite, parseFloat };
  sb.globalThis = sb; vm.createContext(sb); vm.runInContext(code, sb);
  assert.equal(typeof sb.Lens.mount, "function"); assert.equal(sb.Lens.LENS_BUILD, L.LENS_BUILD); assert.equal(typeof sb.ChartRead.read, "function");
  assert.ok(sb.Lens.PATHEVAL && sb.Lens.PATHEVAL.Ns.length >= 1, "the measured path record ships inside the engine");
});
test("the measured record: nothing claims a pass it did not earn", () => {
  const E = L.PATHEVAL; for (const n of E.Ns) for (const [k, c] of Object.entries(E.byN[n].cells)) for (const [h, v] of Object.entries(c.h)) {
    if (v.pass) assert.ok(v.holm < 0.05 && v.hit > v.base && v.n >= 20, `${n} ${k} h${h}`); }
  const c = L.evalCell("NQ", "15m", 30, 44); assert.ok(c && [30, 60].includes(c.N) && c.h === 20);
});
