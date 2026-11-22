// ALEX and PERLA's free will and the couple's buttons (src/world.js): a pure function of the clock, so every screen
// shows the same thing. Driven over hours of simulated time (rule 2: a test drives the loop).
import test from "node:test";
import assert from "node:assert/strict";
import { NODES, ACTS, BUTTONS, EVENT_DUR, path, worldAt, personAt, scheduleAct, eventAct, courierAt, foodOnTable, SPEED, LOOK } from "../src/world.js";

const T0 = 1795330000; // seconds, a fixed day

test("every place is reachable from every other place, across the three rooms", () => {
  const ids = Object.keys(NODES);
  for (const a of ids) for (const b of ids) { const p = path(a, b); assert.ok(p && p[0] === a && p.at(-1) === b, `${a} -> ${b}`); }
  // the office desk to the couch goes out of the office door and in by the front door
  const p = path("o_side", "h_couchA"); assert.ok(p.includes("o_door") && p.includes("h_door"), p.join(" "));
});

test("same clock, same world: two screens (two calls) agree exactly, whatever they computed before", () => {
  const a = worldAt(T0 + 1234.5, []), b = (worldAt(T0 + 99, []), worldAt(T0 + 1234.5, []));
  assert.deepEqual(JSON.parse(JSON.stringify(a)), JSON.parse(JSON.stringify(b)));
});

test("free will over 12 hours: both always somewhere valid, they move smoothly, everybody does many things", () => {
  const seen = { alex: new Set(), perla: new Set() }; let prev = null, together = 0, desk = 0, n = 0;
  for (let t = T0; t < T0 + 12 * 3600; t += 2) {
    const w = worldAt(t, []); n++;
    for (const k of ["alex", "perla"]) {
      const p = w[k]; assert.ok(["office", "radar", "home"].includes(p.room), `${k} room ${p.room}`);
      assert.ok(p.x >= 0 && p.x <= 386 && p.y >= 0 && p.y <= 258, `${k} at ${p.x},${p.y}`);
      if (!p.moving) seen[k].add(p.act);
      if (prev && !p.transit && !prev[k].transit && p.room === prev[k].room) assert.ok(Math.hypot(p.x - prev[k].x, p.y - prev[k].y) <= SPEED * 2 + 1e-6, `${k} jumped at ${t}`);
    }
    if (w.couple) together++; if (w.atDesk) desk++;
    prev = w;
  }
  assert.ok(seen.alex.size >= 6, [...seen.alex].join()); assert.ok(seen.perla.size >= 8, [...seen.perla].join());
  assert.ok(desk / n > 0.2 && desk / n < 0.7, `Alex at his desk ${(100 * desk / n).toFixed(0)}% of the time`);
  assert.ok(together > 0, "they end up on the couch together on their own");
});

test("a button: Alex at his desk leaves work, walks home through the doors and cuddles with Perla", () => {
  // find a moment Alex is at his desk
  let t = T0; while (!worldAt(t, []).atDesk) t += 10;
  const ev = [{ id: "e1", at: t, who: "perla", action: "cuddle" }];
  const w0 = worldAt(t + 0.5, ev); assert.equal(w0.alex.act, "cuddle"); assert.equal(w0.alex.room, "office"); assert.equal(w0.alex.pose, "walk");
  assert.equal(w0.atDesk, false, "he stood up");
  let inTransit = false, couple = null;
  for (let s = 1; s < EVENT_DUR.cuddle; s += 0.5) { const w = worldAt(t + s, ev); if (w.alex.transit) inTransit = true; if (w.couple) { couple = w.couple; break; } }
  assert.ok(inTransit, "he went through a corridor"); assert.ok(couple, "they cuddle on the couch before the cuddle ends"); assert.equal(couple.mode, "cuddle");
  const after = worldAt(t + EVENT_DUR.cuddle + LOOK, ev); assert.notEqual(after.alex.act, "cuddle", "then free will again");
});

test("every button maps to a real plan for the right people", () => {
  for (const who of ["alex", "perla"]) for (const a of BUTTONS[who]) { assert.ok(EVENT_DUR[a] > 0, a); assert.ok(ACTS[a].perla, a); }
  assert.ok(!BUTTONS.alex.includes("makeup") && BUTTONS.perla.includes("makeup") && BUTTONS.perla.includes("skincare"));
  const ev = [{ id: "m", at: T0, who: "perla", action: "makeup" }];
  assert.equal(eventAct("perla", T0 + 5, ev).act, "makeup"); assert.equal(eventAct("alex", T0 + 5, ev), null, "makeup is hers alone");
  // the latest event wins, and an event ends on time
  const two = [{ id: "a", at: T0, who: "alex", action: "movies" }, { id: "b", at: T0 + 10, who: "perla", action: "kiss" }];
  assert.equal(eventAct("alex", T0 + 12, two).act, "kiss"); assert.equal(eventAct("alex", T0 + 10 + EVENT_DUR.kiss + 1, two).act, "movies");
  assert.equal(eventAct("alex", T0 + EVENT_DUR.movies + 1, two), null);
});

test("sleep puts both heads on the pillows and dims the bedroom; movies light the TV", () => {
  const ev = [{ id: "s", at: T0, who: "alex", action: "sleep" }];
  const w = worldAt(T0 + 200, ev); assert.equal(w.alex.pose, "bed"); assert.equal(w.perla.pose, "bed"); assert.equal(w.sleep, true);
  const m = worldAt(T0 + 170, [{ id: "m", at: T0, who: "alex", action: "movies" }]); assert.equal(m.movie, true); assert.equal(m.tv, true);
});

test("order food: a courier walks in with a bag, hands it over, walks out; the food stays on the table", () => {
  const ev = [{ id: "f", at: T0, who: "perla", action: "food" }];
  assert.equal(courierAt(T0 - 1, ev), null);
  const c0 = courierAt(T0 + 0.5, ev); assert.equal(c0.room, "home"); assert.equal(c0.bag, true);
  let handed = false, gone = false;
  for (let s = 1; s < 60; s += 0.25) { const c = courierAt(T0 + s, ev); if (c && c.handing) handed = true; if (handed && !c) { gone = true; break; } }
  assert.ok(handed && gone);
  assert.equal(foodOnTable(T0 + 1, ev), false); assert.equal(foodOnTable(T0 + 40, ev), true); assert.equal(foodOnTable(T0 + 400, ev), false);
});

test("the CHIEF smokes at his desk a few seconds every minute or two, never away from it", () => {
  let smokeS = 0, deskS = 0, away = 0;
  for (let t = T0; t < T0 + 3 * 3600; t += 0.5) { const w = worldAt(t, []); if (w.atDesk) deskS += 0.5; if (w.smoke >= 0) { smokeS += 0.5; if (!w.atDesk) away++; } }
  assert.equal(away, 0); assert.ok(smokeS > 0 && smokeS / deskS < 0.12, `smoking ${smokeS}s of ${deskS}s at the desk`);
});

test("personAt is self-consistent with the plan: arrived means standing on the plan's place", () => {
  for (let t = T0; t < T0 + 3600; t += 37) for (const who of ["alex", "perla"]) {
    const p = personAt(who, t, []);
    if (!p.moving) { const n = ACTS[p.act]?.[who]?.node || ACTS.together[who].node; assert.equal(p.x, NODES[n][1]); assert.equal(p.y, NODES[n][2]); }
    assert.equal(scheduleAct(who, t).act === p.act || p.act === "together", true);
  }
});
