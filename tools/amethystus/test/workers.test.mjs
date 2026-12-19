// The worker state machine, driven through whole walks (rule 2: a test drives the loop).
import test from "node:test";
import assert from "node:assert/strict";
import { createWorker, note, tick, HAND_SEC, COOLDOWN_SEC } from "../src/workers.js";
import { layout } from "../src/office.js";

const run = (w, sec, office = "RUNNING", dt = 1 / 30) => { const ev = []; for (let t = 0; t < sec; t += dt) { const r = tick(w, dt, office); w = r.w; ev.push(...r.events); } return { w, ev }; };

test("a new fact: walk to the chief, hand it over, walk back, type again", () => {
  const d = layout()[0];
  let w = createWorker(d);
  w = note(w, "k1", "whale sold"); assert.equal(w.queued.key, "k1");
  let r = tick(w, 0.01, "RUNNING"); w = r.w; assert.equal(w.state, "walk_to_chief");
  const states = new Set(); let delivered = null;
  for (let i = 0; i < 30 * 30 && !(delivered && w.state === "work"); i++) { const x = tick(w, 1 / 30, "RUNNING"); w = x.w; states.add(w.state); if (x.events.length) delivered = x.events[0]; }
  assert.deepEqual([...states].sort(), ["hand", "walk_back", "walk_to_chief", "work"].sort());
  assert.equal(delivered.key, "k1"); assert.equal(delivered.text, "whale sold");
  assert.equal(w.state, "work"); assert.equal(w.x, d.seat.x); assert.equal(w.y, d.seat.y);
});

test("it reaches the chief's desk front (last waypoint) before handing over", () => {
  const d = layout()[2]; let w = note(createWorker(d), "a", "x");
  const end = d.route.at(-1); let at = null;
  for (let i = 0; i < 3000; i++) { const r = tick(w, 1 / 30, "RUNNING"); if (r.w.state === "hand" && !at) at = { x: r.w.x, y: r.w.y }; w = r.w; if (at) break; }
  assert.deepEqual(at, end);
});

test("the same fact twice does not walk twice; cooldown spaces the walks", () => {
  const d = layout()[1]; let w = note(createWorker(d), "a", "x");
  ({ w } = run(w, 60)); assert.equal(w.state, "work"); assert.equal(w.lastKey, "a");
  w = note(w, "a", "x"); assert.equal(w.queued, null, "same key ignored");
  w = note(w, "b", "y"); const t0 = w.clock;
  ({ w } = run(w, 0.1)); assert.equal(w.state, "walk_to_chief", "cooldown already passed");
  ({ w } = run(w, 40)); w = note(w, "c", "z");
  const before = w.clock; let started = null;
  for (let i = 0; i < 30 * 30 && started == null; i++) { const r = tick(w, 1 / 30, "RUNNING"); if (r.w.state === "walk_to_chief") started = r.w.clock; w = r.w; }
  assert.ok(started - (t0 + 0.0) >= COOLDOWN_SEC - 0.05, "next walk waits for the cooldown");
  assert.ok(started >= before);
});

test("STOPPED: a walking worker drops the note, goes back and stands idle; RESUME types again", () => {
  const d = layout()[4]; let w = note(createWorker(d), "a", "x");
  ({ w } = run(w, 1.0)); assert.equal(w.state, "walk_to_chief");
  const r = run(w, 30, "STOPPED"); w = r.w;
  assert.equal(r.ev.length, 0, "nothing delivered while stopped");
  assert.equal(w.state, "idle"); assert.equal(w.x, d.seat.x); assert.equal(w.y, d.seat.y); assert.equal(w.carrying, null);
  ({ w } = run(w, 0.1, "RUNNING")); assert.equal(w.state, "work");
});

test("PAUSED: desks keep reading and reporting (Alex trades by hand, the office still watches)", () => {
  const d = layout()[3]; let w = note(createWorker(d), "a", "x");
  const r = run(w, 40, "PAUSED"); assert.equal(r.ev.length, 1);
});

test("hand-over lasts HAND_SEC", () => {
  const d = layout()[5]; let w = note(createWorker(d), "a", "x"), handT = 0;
  for (let i = 0; i < 3000; i++) { const r = tick(w, 1 / 60, "RUNNING"); if (r.w.state === "hand") handT += 1 / 60; w = r.w; if (r.events.length) break; }
  assert.ok(Math.abs(handT - HAND_SEC) < 0.05, `${handT}`);
});
