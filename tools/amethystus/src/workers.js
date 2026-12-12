// The worker state machine. Pure: positions in world pixels, time in seconds, no drawing.
//   work  --note(new fact)-->  walk_to_chief  --arrive-->  hand (handSec)  -->  walk_back  --arrive-->  work
//   any   --office STOPPED-->  walk_back (if away) --> idle (stands at the seat)
//   idle  --office RUNNING/PAUSED--> work
// A note with the same key as the last one delivered does not send the worker walking again, and a worker
// walks at most once per cooldownSec, so the office never turns into a corridor.
export const SPEED = 46;          // px per second
export const HAND_SEC = 1.4;
export const COOLDOWN_SEC = 20;

export function createWorker({ id, job, seat, route }) {
  // route: waypoints from the seat to the chief's desk front, seat excluded
  return { id, job, seat: { ...seat }, route: route.map((p) => ({ ...p })), x: seat.x, y: seat.y, state: "work", dir: "up",
    leg: 0, t: 0, lastKey: null, lastWalkAt: -1e9, queued: null, carrying: null, clock: 0, step: 0 };
}

export function note(w, key, text) {
  if (key == null || key === w.lastKey) return w;
  return { ...w, queued: { key, text } };
}

function dirOf(dx, dy) { return Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "right" : "left") : dy > 0 ? "down" : "up"; }

// Moves toward pts[leg]; returns updated worker and whether the path is done.
function walk(w, pts, dt) {
  let { x, y, leg, step } = w, left = SPEED * dt, dir = w.dir;
  while (left > 0 && leg < pts.length) {
    const p = pts[leg], dx = p.x - x, dy = p.y - y, d = Math.hypot(dx, dy);
    if (d < 1e-6) { leg++; continue; }
    dir = dirOf(dx, dy);
    if (d <= left) { x = p.x; y = p.y; left -= d; leg++; } else { x += (dx / d) * left; y += (dy / d) * left; left = 0; }
  }
  step += dt;
  return { w: { ...w, x, y, leg, dir, step }, done: leg >= pts.length };
}

// office: "RUNNING" | "PAUSED" | "STOPPED". Returns { w, events } where events may hold {type:"delivered", key, text, id}.
export function tick(w0, dt, office) {
  let w = { ...w0, clock: w0.clock + dt, t: w0.t + dt };
  const events = [];
  const back = [...w.route].reverse().slice(1).concat([w.seat]);
  if (office === "STOPPED") {
    if (w.state === "walk_to_chief" || w.state === "hand") w = { ...w, state: "walk_back", leg: 0, carrying: null, queued: null };
    if (w.state === "work") w = { ...w, state: "idle", dir: "down", queued: null };
  }
  switch (w.state) {
    case "idle":
      if (office !== "STOPPED") w = { ...w, state: "work", dir: "up" };
      break;
    case "work":
      if (w.queued && w.clock - w.lastWalkAt >= COOLDOWN_SEC) {
        w = { ...w, state: "walk_to_chief", leg: 0, carrying: w.queued, queued: null, lastWalkAt: w.clock, t: 0 };
      }
      break;
    case "walk_to_chief": {
      const r = walk(w, w.route, dt); w = r.w;
      if (r.done) w = { ...w, state: "hand", t: 0, dir: "up" };
      break;
    }
    case "hand":
      if (w.t >= HAND_SEC) {
        events.push({ type: "delivered", id: w.id, key: w.carrying.key, text: w.carrying.text });
        w = { ...w, state: "walk_back", leg: 0, lastKey: w.carrying.key, carrying: null, t: 0 };
      }
      break;
    case "walk_back": {
      const r = walk(w, back, dt); w = r.w;
      if (r.done) w = { ...w, state: office === "STOPPED" ? "idle" : "work", dir: office === "STOPPED" ? "down" : "up", x: w.seat.x, y: w.seat.y, t: 0 };
      break;
    }
  }
  return { w, events };
}
