// ALEX and PERLA's free will and the food deliveries (src/world.js): a pure function of the clock, so every screen
// shows the same thing. Driven over hours of simulated time (rule 2: a test drives the loop).
import test from "node:test";
import assert from "node:assert/strict";
import { NODES, ACTS, MEALS, BUTTONS, EVENT_DUR, path, worldAt, personAt, scheduleAct, buttonAt, delivery, deliveries, courierAt, foodOnTable, islandFood, describe,
  SPEED, MEAL_DUR, COURIER_WALK, FOOD_AFTER } from "../src/world.js";

const T0 = 1795330000; // seconds, a fixed day

test("every place is reachable from every other place, across the three rooms", () => {
  const ids = Object.keys(NODES);
  for (const a of ids) for (const b of ids) { const p = path(a, b); assert.ok(p && p[0] === a && p.at(-1) === b, `${a} -> ${b}`); }
  const p = path("o_side", "h_couchA"); assert.ok(p.includes("o_door") && p.includes("h_door"), p.join(" "));
});

test("same clock, same world: two screens (two calls) agree exactly, whatever they computed before", () => {
  const a = worldAt(T0 + 1234.5), b = (worldAt(T0 + 99), worldAt(T0 + 1234.5));
  assert.deepEqual(JSON.parse(JSON.stringify(a)), JSON.parse(JSON.stringify(b)));
});

test("Perla never leaves home; every place she can choose is at home", () => {
  for (const [k, a] of Object.entries(ACTS)) if (a.perla) assert.equal(NODES[a.perla.node][0], "home", k);
  for (let t = T0; t < T0 + 24 * 3600; t += 3) { const p = personAt("perla", t); assert.equal(p.room, "home", `${t - T0}s: ${p.act}`); assert.equal(p.transit, false); }
});

test("free will over 12 hours: valid places, smooth walks, Alex everywhere, both busy with many things", () => {
  const seen = { alex: new Set(), perla: new Set() }, rooms = new Set(); let prev = null, together = 0, desk = 0, n = 0;
  for (let t = T0; t < T0 + 12 * 3600; t += 2) {
    const w = worldAt(t); n++;
    for (const k of ["alex", "perla"]) {
      const p = w[k]; assert.ok(["office", "radar", "home"].includes(p.room)); assert.ok(p.x >= 0 && p.x <= 386 && p.y >= 0 && p.y <= 258, `${k} at ${p.x},${p.y}`);
      if (!p.moving) seen[k].add(p.act);
      if (prev && !p.transit && !prev[k].transit && p.room === prev[k].room) assert.ok(Math.hypot(p.x - prev[k].x, p.y - prev[k].y) <= SPEED * 2 + 1e-6, `${k} jumped at ${t}`);
    }
    if (!w.alex.moving) rooms.add(w.alex.room);
    if (w.couple) together++; if (w.atDesk) desk++;
    prev = w;
  }
  assert.deepEqual([...rooms].sort(), ["home", "office", "radar"]);
  assert.ok(seen.alex.size >= 7, [...seen.alex].join()); assert.ok(seen.perla.size >= 8, [...seen.perla].join());
  assert.ok(desk / n > 0.2 && desk / n < 0.7, `Alex at his desk ${(100 * desk / n).toFixed(0)}% of the time`);
  assert.ok(together > 0, "they end up on the couch together");
});

test("deliveries: now and then, a different meal from the one before each time", () => {
  const list = []; for (let w = Math.floor(T0 / 1200); w < Math.floor(T0 / 1200) + 72 * 3; w++) { const d = delivery(w); if (d) list.push(d); }
  const perDay = list.length / 3; assert.ok(perDay > 15 && perDay < 40, `${perDay} deliveries a day`);
  for (let i = 1; i < list.length; i++) assert.notEqual(list[i].meal.id, list[i - 1].meal.id, `two ${list[i].meal.id} in a row`);
  assert.equal(new Set(list.map((d) => d.meal.id)).size, MEALS.length, "every meal turns up");
  for (const d of list) assert.ok(d.at >= 0 && d.at + MEAL_DUR + FOOD_AFTER <= (Math.floor(d.at / 1200) + 1) * 1200, "a delivery ends inside its window");
});

test("a delivery: courier in the door with the bag, food on the table, both eat it on the couch, then free will again", () => {
  let d = null; for (let w = Math.floor(T0 / 1200); !d; w++) d = delivery(w);
  assert.equal(courierAt(d.at - 1), null);
  const c0 = courierAt(d.at + 0.5); assert.equal(c0.room, "home"); assert.equal(c0.bag, true); assert.ok(c0.y > 230, "he comes in at the front door");
  let handed = false, gone = false;
  for (let s = 1; s < 60; s += 0.25) { const c = courierAt(d.at + s); if (c && c.handing) handed = true; if (handed && !c) { gone = true; break; } }
  assert.ok(handed && gone, "hands the bag over, then leaves");
  assert.equal(foodOnTable(d.at + 1), null); assert.equal(foodOnTable(d.at + COURIER_WALK + 5).id, d.meal.id);
  let ate = null; for (let s = 0; s < MEAL_DUR; s += 1) { const w = worldAt(d.at + s); if (w.couple) { ate = w; break; } }
  assert.ok(ate, "they sit down together to eat"); assert.equal(ate.couple.mode, "eat"); assert.equal(ate.couple.label, d.meal.label);
  assert.equal(describe(ate.alex, ate), d.meal.label); assert.ok(ate.cam.caption.includes(d.meal.label.toUpperCase())); assert.equal(ate.cam.meal.id, d.meal.id);
  assert.equal(foodOnTable(d.at + MEAL_DUR + FOOD_AFTER + 1), null, "the table is cleared");
  assert.notEqual(personAt("alex", d.at + MEAL_DUR + 1).act, "eat");
});

test("Alex leaves his desk for the food and walks home through the doors", () => {
  let d = null; for (let w = Math.floor(T0 / 1200); w < Math.floor(T0 / 1200) + 500 && !d; w++) { const x = delivery(w); if (x && worldAt(x.at - 0.5).atDesk) d = x; }
  assert.ok(d, "a delivery while he is at his desk");
  const w0 = worldAt(d.at + 0.5); assert.equal(w0.atDesk, false); assert.equal(w0.alex.act, "eat"); assert.equal(w0.alex.room, "office");
  let transit = false; for (let s = 1; s < 60; s += 0.5) if (worldAt(d.at + s).alex.transit) transit = true;
  assert.ok(transit);
});

test("the kitchen island has food some of the time, and it changes", () => {
  const seen = new Set(); let on = 0, n = 0;
  for (let t = T0; t < T0 + 24 * 3600; t += 600) { const k = islandFood(t); n++; if (k) { on++; seen.add(k); } }
  assert.ok(on / n > 0.3 && on / n < 0.8); assert.ok(seen.size >= 4);
});

test("movie night, cuddles and naps happen on the couch; a nap upstairs can become both of them sleeping", () => {
  const modes = new Set(); let sleep = false;
  for (let t = T0; t < T0 + 24 * 3600; t += 4) { const w = worldAt(t); if (w.couple) modes.add(w.couple.mode); if (w.sleep) { sleep = true; assert.equal(w.alex.pose, "bed"); assert.equal(w.perla.pose, "bed"); } }
  for (const m of ["tv", "movies", "cuddle", "eat"]) assert.ok(modes.has(m), `${m} in ${[...modes]}`);
  assert.ok(sleep, "they sleep together at some point");
});

test("the CHIEF smokes at his desk a few seconds every minute or two, never away from it", () => {
  let smokeS = 0, deskS = 0, away = 0;
  for (let t = T0; t < T0 + 3 * 3600; t += 0.5) { const w = worldAt(t); if (w.atDesk) deskS += 0.5; if (w.smoke >= 0) { smokeS += 0.5; if (!w.atDesk) away++; } }
  assert.equal(away, 0); assert.ok(smokeS > 0 && smokeS / deskS < 0.12, `smoking ${smokeS}s of ${deskS}s at the desk`);
});

test("arrived means standing on the plan's place", () => {
  for (let t = T0; t < T0 + 3600; t += 37) for (const who of ["alex", "perla"]) {
    const p = personAt(who, t);
    if (!p.moving) { const n = (ACTS[p.act] && ACTS[p.act][who]) ? ACTS[p.act][who].node : ACTS.together[who].node; assert.equal(p.x, NODES[n][1]); assert.equal(p.y, NODES[n][2]); }
    if (p.act !== "eat" && p.act !== "together") assert.equal(scheduleAct(who, t).act, p.act);
  }
  assert.ok(deliveries(T0, T0 + 86400).length > 0);
});

// ---------------- the couple's buttons ----------------
const deskMoment = () => { let t = T0; while (!worldAt(t).atDesk || !worldAt(t - 3).atDesk) t += 10; return t; };

test("a button: Alex at his desk leaves work, walks home through the doors and cuddles with Perla; then free will again", () => {
  const t = deskMoment(), ev = [{ id: "e1", at: t, who: "perla", action: "cuddle" }];
  const w0 = worldAt(t + 0.5, ev); assert.equal(w0.alex.act, "together"); assert.equal(w0.alex.room, "office"); assert.equal(w0.alex.pose, "walk"); assert.equal(w0.atDesk, false);
  let transit = false, couple = null;
  for (let s = 1; s < EVENT_DUR.cuddle; s += 0.5) { const w = worldAt(t + s, ev); if (w.alex.transit) transit = true; if (w.couple) { couple = w.couple; break; } }
  assert.ok(transit); assert.ok(couple); assert.equal(couple.mode, "cuddle"); assert.equal(couple.label, "cuddling on the couch");
  const k = worldAt(t + 20, [{ id: "k", at: t, who: "alex", action: "kiss" }]); if (k.couple) assert.equal(k.couple.kiss, true);
  assert.notEqual(personAt("alex", t + EVENT_DUR.cuddle + 400, ev).mode, "cuddle");
});

test("buttons: the right people, the latest press wins, makeup is Perla's, she stays home whatever is pressed", () => {
  assert.ok(!BUTTONS.alex.includes("makeup") && BUTTONS.perla.includes("makeup") && BUTTONS.perla.includes("skincare"));
  const ev = [{ id: "m", at: T0, who: "perla", action: "makeup" }];
  assert.equal(buttonAt("perla", T0 + 5, ev).action, "makeup"); assert.equal(buttonAt("alex", T0 + 5, ev), null);
  const two = [{ id: "a", at: T0, who: "alex", action: "movies" }, { id: "b", at: T0 + 10, who: "perla", action: "kiss" }];
  assert.equal(buttonAt("alex", T0 + 12, two).action, "kiss"); assert.equal(buttonAt("alex", T0 + 10 + EVENT_DUR.kiss + 1, two).action, "movies");
  const all = BUTTONS.perla.map((a, i) => ({ id: `x${i}`, at: T0 + i * 40, who: "perla", action: a }));
  for (let t = T0; t < T0 + 900; t += 1) assert.equal(personAt("perla", t, all).room, "home");
  const sl = worldAt(T0 + 200, [{ id: "s", at: T0, who: "alex", action: "sleep" }]); assert.equal(sl.sleep, true); assert.equal(sl.alex.pose, "bed");
});

test("ORDER FOOD: a delivery right now, a meal different from the one before it, eaten on the couch", () => {
  let d = null; for (let w = Math.floor(T0 / 1200); !d; w++) d = delivery(w);
  const at = d.at + MEAL_DUR + FOOD_AFTER + 30, ev = [{ id: "order-1", at, who: "perla", action: "food" }];
  const list = deliveries(at, at, ev), mine = list.find((x) => x.id === "order-1");
  assert.ok(mine); assert.notEqual(mine.meal.id, d.meal.id, "not the same as the last delivery");
  const c = courierAt(at + 1, ev); assert.ok(c && c.bag); assert.equal(foodOnTable(at + COURIER_WALK + 5, ev).id, mine.meal.id);
  let ate = null; for (let s = 0; s < MEAL_DUR; s++) { const w = worldAt(at + s, ev); if (w.couple) { ate = w; break; } }
  assert.ok(ate); assert.equal(ate.couple.mode, "eat"); assert.equal(ate.couple.label, mine.meal.label);
});
