// The v2 art (Alex's ChatGPT images in refs/v2, cut by art/build-art-v2.py) and the places live content is drawn into.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { DESKS, CHIEF, WALL, TICKER, STATUS, MENU, DIALOG, W, H, layout } from "../src/scene.js";
import { inpaintRows, quadBox } from "../src/office.js";

const png = (f) => { const b = fs.readFileSync(new URL(`../art/v2/${f}`, import.meta.url)); return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) }; };
const json = (f) => JSON.parse(fs.readFileSync(new URL(`../art/v2/${f}`, import.meta.url)));

test("the three rooms are Alex's pictures on their pixel grid (2 art px per unit)", () => {
  for (const r of ["office", "radar", "home"]) assert.deepEqual(png(`${r}.png`), { w: W * 2, h: H * 2 }, r);
});

test("walkers cover every desk (and the courier), plates cover every desk and the CHIEF", () => {
  const meta = json("walkers.json");
  for (const d of DESKS) assert.ok(meta.rows.includes(d.id), d.id);
  assert.ok(meta.rows.includes("courier"));
  const a = png("walkers.png"); assert.equal(a.w, meta.cell[0] * 12); assert.equal(a.h, meta.cell[1] * meta.rows.length);
  const plates = json("plates.json");
  for (const id of [...DESKS.map((d) => d.id), "chief"]) { const p = plates[id]; assert.ok(p && p.w > 10 && p.h > 10, id); }
  for (const d of DESKS) { const p = plates[d.id]; assert.equal(p.x, d.head[0]); assert.equal(p.y, d.head[1]); } // the plate sits exactly on the worker it hides
});

test("Alex and Perla: every walk frame, the couch, smoking, bed heads, analysts, props and CAM close-ups exist", () => {
  const pm = json("people.json"), cm = json("cam.json");
  for (const who of ["alex", "perla"]) for (const d of ["up", "down", "left", "right"]) for (let f = 0; f < 3; f++) assert.ok(pm[`${who}.${d}.${f}`], `${who}.${d}.${f}`);
  for (const k of ["perla.stretch.0", "perla.stretch.1", "couple.0", "couple.1", "couple.2", "couple.3", "smoke.0", "smoke.3", "alex.head", "perla.head", "analyst.0", "analyst.1", "prop.bag", "prop.popcorn", "prop.strawberries"]) assert.ok(pm[k], k);
  for (const k of ["tiktok.0", "tiktok.1", "vanity.0", "vanity.3", "smoke.2", "kiss.1", "couple.0"]) assert.ok(cm[k], k);
  // people are as tall as a person next to these rooms' doors (about 28 units = 56 art px)
  for (const k of ["alex.down.1", "perla.down.1"]) assert.ok(Math.abs(pm[k][3] - 56) <= 4, `${k} ${pm[k][3]}`);
});

test("every live area sits inside the picture, and no two overlap", () => {
  const rects = [WALL, TICKER, STATUS, MENU, DIALOG];
  for (const d of DESKS) { const [x, y, w, h] = d.head; rects.push({ x, y, w, h }); for (const m of d.mons) if (m) rects.push(quadBox(m)); }
  { const [x, y, w, h] = CHIEF.head; rects.push({ x, y, w, h }); }
  for (const r of rects) assert.ok(r.x >= 0 && r.y >= 0 && r.x + r.w <= W && r.y + r.h <= H, JSON.stringify(r));
  for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
    const a = rects[i], b = rects[j];
    assert.ok(!(a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h), `${JSON.stringify(a)} overlaps ${JSON.stringify(b)}`);
  }
});

test("routes start at the seat's row and end at the hand-over point beside the chief's desk", () => {
  for (const d of layout()) {
    assert.equal(d.route[0].x, d.seat.x);
    const end = d.route.at(-1); assert.equal(end.x, CHIEF.hand[0]); assert.ok(Math.abs(end.y - CHIEF.hand[1]) <= 6);
  }
});

test("an empty seat is painted from the pixels either side of it", () => {
  const Wd = 6, px = new Uint8ClampedArray(Wd * 1 * 4);
  px.set([0, 0, 0, 255], 0); px.set([90, 90, 90, 255], 5 * 4); // left neighbour black, right neighbour grey
  const out = inpaintRows(px, Wd, 1, 0, 4, 1);
  assert.deepEqual([...out.filter((_, i) => i % 4 === 0)], [18, 36, 54, 72]);
});
