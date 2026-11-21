// The approved art and the places live content is drawn into.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { DESKS, WALL, TICKER, STATUS, MENU, DIALOG, W, H, layout } from "../src/scene.js";
import { inpaintRows } from "../src/office.js";

const png = (f) => { const b = fs.readFileSync(new URL(`../art/${f}`, import.meta.url)); return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) }; };

test("the background is the approved office on its pixel grid, and the walkers cover every desk", () => {
  assert.deepEqual(png("office-bg.png"), { w: W, h: H });
  const meta = JSON.parse(fs.readFileSync(new URL("../art/walkers.json", import.meta.url)));
  for (const d of DESKS) assert.ok(meta.rows.includes(d.id), d.id);
  const a = png("walkers.png"); assert.equal(a.w, meta.cell[0] * 12); assert.equal(a.h, meta.cell[1] * meta.rows.length);
});

test("every live area sits inside the picture, and no two overlap", () => {
  const rects = [WALL, TICKER, STATUS, MENU, DIALOG];
  for (const d of DESKS) { const [x, y, w, h] = d.head; rects.push({ x, y, w, h }); for (const m of d.mons) if (m) rects.push({ x: m[0], y: m[1], w: m[2], h: m[3] }); }
  for (const r of rects) assert.ok(r.x >= 0 && r.y >= 0 && r.x + r.w <= W && r.y + r.h <= H, JSON.stringify(r));
  for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
    const a = rects[i], b = rects[j];
    assert.ok(!(a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h), `${JSON.stringify(a)} overlaps ${JSON.stringify(b)}`);
  }
});

test("routes start at the seat's row and end beside the chief's desk", () => {
  for (const d of layout()) { assert.equal(d.route[0].x, d.seat.x); assert.ok(d.route.at(-1).x >= 240 && d.route.at(-1).y < 140); }
});

test("an empty seat is painted from the pixels either side of it", () => {
  const Wd = 6, px = new Uint8ClampedArray(Wd * 1 * 4);
  px.set([0, 0, 0, 255], 0); px.set([90, 90, 90, 255], 5 * 4); // left neighbour black, right neighbour grey
  const out = inpaintRows(px, Wd, 1, 0, 4, 1);
  assert.deepEqual([...out.filter((_, i) => i % 4 === 0)], [18, 36, 54, 72]);
});
