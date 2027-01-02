// ALEX (the CHIEF) and PERLA: where they are and what they are doing, as a PURE function of the clock and of the
// couple's button presses. Free will is a seeded schedule (the same seed on every screen), so Alex's screen and Perla's
// phone show the same people in the same places. Food deliveries are part of it: now and then a courier comes in the
// front door with a different meal, it lands on the coffee table and they eat it on the couch (ORDER FOOD calls one
// now). A button press overrides the schedule for its duration. Visual only: nothing here touches trading.
//
// The world is three rooms (office, radar, home), each in its own 384x256 units. Rooms are joined by door-to-door
// corridors (off screen, CORRIDOR seconds), so the layout on screen (side by side, stacked on a phone) never matters.
// ALEX goes everywhere. PERLA stays at home (Alex, 2026-11-22).
export const SPEED = 34;     // units per second, walking
export const CORRIDOR = 4;   // seconds between two rooms' doors
export const SLOT = 20;      // free will decides on 20 s slots
export const MAXSLOTS = 8;   // ...and never sticks with one plan for more than 8 slots
export const LOOK = 300;     // seconds of history each frame replays (walks are far shorter)

// ---------------- the map: nodes [room, x, y] and walkable edges ----------------
export const NODES = {
  // office: the door is the bottom-right corner (right of the dialogue box), the aisle runs past the servers
  o_door: ["office", 386, 238], o_a: ["office", 364, 238], o_b: ["office", 341, 219], o_c: ["office", 337, 150], o_side: ["office", 324, 119],
  // radar: the door is bottom-left, between the plant and the lounge
  r_door: ["radar", 68, 258], r_a: ["radar", 68, 238], r_b: ["radar", 68, 180], r_c: ["radar", 140, 180], r_watch: ["radar", 127, 171],
  r_f: ["radar", 146, 202], r_table: ["radar", 192, 203], r_g: ["radar", 240, 202], r_rgap: ["radar", 246, 226], r_sofaR: ["radar", 273, 224],
  // home: the front door is the bottom of the hallway
  h_door: ["home", 196, 258], h_a: ["home", 196, 236], h_b: ["home", 194, 162], h_c: ["home", 190, 152], h_stretch: ["home", 192, 128],
  h_g: ["home", 74, 155], h_h: ["home", 74, 136], h_couchA: ["home", 110, 141], h_couchP: ["home", 136, 141], h_couch: ["home", 123, 141],
  h_k1: ["home", 198, 95], h_kitchen: ["home", 222, 72], h_k2: ["home", 240, 104], h_k3: ["home", 309, 104], h_fridge: ["home", 318, 66],
  h_v1: ["home", 232, 172], h_vanity: ["home", 264, 155],
  h_bd1: ["home", 192, 196], h_bd2: ["home", 172, 202], h_bedroom: ["home", 146, 222], h_bedA: ["home", 97, 196], h_bedP: ["home", 118, 196],
};
const EDGES = [
  ["o_door", "o_a"], ["o_a", "o_b"], ["o_b", "o_c"], ["o_c", "o_side"],
  ["r_door", "r_a"], ["r_a", "r_b"], ["r_b", "r_c"], ["r_c", "r_watch"], ["r_c", "r_f"], ["r_f", "r_table"], ["r_table", "r_g"], ["r_g", "r_rgap"], ["r_rgap", "r_sofaR"],
  ["h_door", "h_a"], ["h_a", "h_b"], ["h_b", "h_c"], ["h_c", "h_stretch"], ["h_c", "h_g"], ["h_g", "h_h"], ["h_h", "h_couchA"], ["h_couchA", "h_couch"], ["h_couch", "h_couchP"],
  ["h_stretch", "h_k1"], ["h_k1", "h_kitchen"], ["h_k1", "h_k2"], ["h_k2", "h_k3"], ["h_k3", "h_fridge"],
  ["h_b", "h_v1"], ["h_v1", "h_vanity"], ["h_b", "h_bd1"], ["h_bd1", "h_bd2"], ["h_bd2", "h_bedroom"], ["h_bedroom", "h_bedA"], ["h_bedroom", "h_bedP"],
  // corridors between the rooms (only Alex and the courier use them)
  ["o_door", "r_door"], ["o_door", "h_door"], ["r_door", "h_door"],
];
export const roomOf = (n) => NODES[n][0];
const pt = (n) => ({ node: n, room: NODES[n][0], x: NODES[n][1], y: NODES[n][2] });
const CORR_LEN = CORRIDOR * SPEED;
export const legLen = (a, b) => (a.room !== b.room ? CORR_LEN : Math.hypot(b.x - a.x, b.y - a.y));

// all-pairs shortest paths (Floyd-Warshall on ~40 nodes, once)
const IDS = Object.keys(NODES), IX = Object.fromEntries(IDS.map((k, i) => [k, i])), N = IDS.length;
const DIST = Array.from({ length: N }, (_, i) => Array.from({ length: N }, (_, j) => (i === j ? 0 : Infinity)));
const NEXT = Array.from({ length: N }, () => Array(N).fill(-1));
for (const [a, b] of EDGES) { const i = IX[a], j = IX[b], d = legLen(pt(a), pt(b)); DIST[i][j] = DIST[j][i] = d; NEXT[i][j] = j; NEXT[j][i] = i; }
for (let i = 0; i < N; i++) NEXT[i][i] = i;
for (let k = 0; k < N; k++) for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) if (DIST[i][k] + DIST[k][j] < DIST[i][j]) { DIST[i][j] = DIST[i][k] + DIST[k][j]; NEXT[i][j] = NEXT[i][k]; }
export function path(a, b) {
  if (NEXT[IX[a]][IX[b]] < 0) return null;
  const out = [a]; let i = IX[a]; const j = IX[b];
  while (i !== j) { i = NEXT[i][j]; out.push(IDS[i]); }
  return out;
}

// ---------------- what they do (free will) ----------------
// node: where; pose: how they look there; w: free-will weight (0 = only when the other one is doing something).
export const ACTS = {
  desk:     { alex: { node: "o_side", pose: "chief", w: 6 }, label: "at his desk" },
  watch:    { alex: { node: "r_watch", pose: "stand", dir: "up", w: 1 }, label: "reading the radar screens" },
  radar:    { alex: { node: "r_table", pose: "stand", dir: "up", w: 1 }, label: "at the radar table" },
  lounge:   { alex: { node: "r_sofaR", pose: "sit_side", dir: "left", w: 0.6 }, label: "snacks in the radar lounge" },
  couch:    { alex: { node: "h_couchA", pose: "sit_back", w: 1.5 }, label: "watching TV" },
  tiktok:   { perla: { node: "h_couchP", pose: "sit_back", w: 4 }, label: "TikTok on the couch" },
  kitchen:  { alex: { node: "h_kitchen", pose: "stand", dir: "right", w: 0.8 }, perla: { node: "h_kitchen", pose: "stand", dir: "right", w: 1.4 }, label: "in the kitchen" },
  fridge:   { alex: { node: "h_fridge", pose: "stand", dir: "up", w: 0.4 }, perla: { node: "h_fridge", pose: "stand", dir: "up", w: 0.9 }, label: "at the fridge" },
  bedroom:  { alex: { node: "h_bedroom", pose: "stand", dir: "left", w: 0.6 }, perla: { node: "h_bedroom", pose: "stand", dir: "left", w: 0.7 }, label: "in the bedroom" },
  skincare: { perla: { node: "h_vanity", pose: "sit_back", w: 1.7 }, label: "skincare at the vanity" },
  makeup:   { perla: { node: "h_vanity", pose: "sit_back", w: 1.7 }, label: "makeup at the vanity" },
  stretch:  { perla: { node: "h_stretch", pose: "stretch", w: 1.1 }, label: "stretching" },
  nap:      { alex: { node: "h_bedA", pose: "bed", w: 0.35 }, label: "a nap" },
  sleep:    { perla: { node: "h_bedP", pose: "bed", w: 0 }, label: "sleeping" }, // she joins him when he lies down
  together: { alex: { node: "h_couchA", pose: "couple" }, perla: { node: "h_couchP", pose: "couple" }, label: "on the couch together" },
  eat:      { alex: { node: "h_couchA", pose: "couple" }, perla: { node: "h_couchP", pose: "couple" }, label: "eating" },
};
// what the two of them do together on the couch, chosen per slot (or by a button)
export const COUCH_MODES = [["tv", "watching TV together", 4.5], ["movies", "movie night", 2.5], ["cuddle", "cuddling on the couch", 2], ["nap", "napping on the couch", 1]];
const MODE_LABEL = { ...Object.fromEntries(COUCH_MODES.map(([m, l]) => [m, l])), kiss: "kissing" };

// ---------------- the couple's buttons (Alex's screen and Perla's phone, shared through the daytrader /house queue) ----
export const BUTTONS = { alex: ["cuddle", "food", "nap", "sleep", "kiss", "movies"], perla: ["cuddle", "food", "nap", "sleep", "kiss", "movies", "makeup", "skincare"] };
export const EVENT_DUR = { cuddle: 90, kiss: 25, nap: 150, sleep: 240, movies: 180, makeup: 60, skincare: 60 }; // food: MEAL_DUR (below)
const BUTTON_ACT = { cuddle: { alex: "together", perla: "together", mode: "cuddle" }, kiss: { alex: "together", perla: "together", mode: "kiss" },
  nap: { alex: "together", perla: "together", mode: "nap" }, movies: { alex: "together", perla: "together", mode: "movies" },
  sleep: { alex: "nap", perla: "sleep" }, makeup: { perla: "makeup" }, skincare: { perla: "skincare" } };

// ---------------- food deliveries (from refs/v2/house-props-labeled.png) ----------------
// items: prop keys in art/v2/people.json; label: what the portrait says while they eat
export const MEALS = [
  { id: "pizza", label: "pizza night", items: ["pizza", "sodas"] },
  { id: "bbq", label: "BBQ night", items: ["bbq", "fries"] },
  { id: "charcuterie", label: "cheese and charcuterie", items: ["charcuterie", "pretzels"] },
  { id: "movie", label: "movie snacks", items: ["popcorn", "chips", "candy"] },
  { id: "sweets", label: "donuts and brownies", items: ["donuts", "brownies"] },
  { id: "cocoa", label: "hot chocolate and cookies", items: ["cocoa", "cookies"] },
  { id: "fries", label: "fries and sodas", items: ["fries", "bowl", "sodas"] },
];
export const ISLAND_FOOD = ["cookies", "donuts", "brownies", "candyjar", "pizza", "cocoa", "nuts"];
export const MEAL_WIN = 1200;   // at most one delivery every 20 minutes...
export const MEAL_P = 0.45;     // ...in 45% of them
export const MEAL_DUR = 330;    // from the doorbell to the last bite
export const FOOD_AFTER = 60;   // the plates stay a minute after they finish
const COURIER_PATH = ["h_door", "h_a", "h_b", "h_c", "h_stretch", "h_k1"];
export const COURIER_WALK = (() => { let s = 0; for (let i = 1; i < COURIER_PATH.length; i++) s += legLen(pt(COURIER_PATH[i - 1]), pt(COURIER_PATH[i])); return s / SPEED; })();
export const HAND_SEC = 2.5;

// ---------------- seeded free will ----------------
export function hash(...parts) {
  let h = 2166136261 >>> 0; const s = parts.join("|");
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
  h ^= h >>> 15; h = Math.imul(h, 2246822507) >>> 0; h ^= h >>> 13; h = Math.imul(h, 3266489909) >>> 0; h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}
const isStart = (who, j) => j % MAXSLOTS === 0 || hash(who, "start", j) < 0.3;
function slotStart(who, j) { let s = j; while (!isStart(who, s)) s--; return s; }
function weighted(r, opts) { const tot = opts.reduce((t, o) => t + o[1], 0); let x = r * tot; for (const [k, w] of opts) { if ((x -= w) < 0) return k; } return opts[opts.length - 1][0]; }

// the delivery of window w (or null): a different meal from the delivery before it. Each window owns a pair of meals
// (from its own seed) and serves one of them: the one the previous delivery's pair does not contain, so the two always
// differ; only when both pairs are the same two meals does it look one delivery further back (1 time in 21).
const mealCache = new Map();
const hasMeal = (w) => hash("meal", w) < MEAL_P;
function pairOf(w) { const M = MEALS.length, x = Math.floor(hash("menu", w) * M); return [x, (x + 1 + Math.floor(hash("menu2", w) * (M - 1))) % M]; }
function prevWin(w) { for (let k = w - 1; k > w - 80; k--) if (hasMeal(k)) return k; return null; }
function mealIdx(w) {
  const key = `i${w}`; if (mealCache.has(key)) return mealCache.get(key);
  const [x, y] = pairOf(w), p = prevWin(w); let i = x;
  if (p != null) { const q = pairOf(p); i = !q.includes(x) ? x : !q.includes(y) ? y : (mealIdx(p) === x ? y : x); }
  mealCache.set(key, i); return i;
}
export function delivery(w) {
  if (mealCache.has(w)) return mealCache.get(w);
  const d = hasMeal(w) ? { id: `meal-${w}`, at: w * MEAL_WIN + 90 + hash("mealt", w) * (MEAL_WIN - MEAL_DUR - FOOD_AFTER - 120), meal: MEALS[mealIdx(w)] } : null;
  if (mealCache.size > 4000) mealCache.clear();
  mealCache.set(w, d); return d;
}
// ORDER FOOD: a delivery right now, a meal different from the last one delivered before it
const orderCache = new Map();
function ordered(events) {
  const food = (events || []).filter((e) => e.action === "food").sort((a, b) => a.at - b.at);
  const key = food.map((e) => e.id).join(","); if (orderCache.has(key)) return orderCache.get(key);
  const out = [];
  for (const e of food) {
    const before = clockDeliveries(e.at - MEAL_WIN * 80, e.at - 1e-6).concat(out).filter((d) => d.at < e.at).sort((a, b) => b.at - a.at)[0];
    let i = Math.floor(hash("order", e.id) * MEALS.length); if (before && MEALS[i].id === before.meal.id) i = (i + 1) % MEALS.length;
    out.push({ id: e.id, at: e.at, meal: MEALS[i], ordered: e.who });
  }
  if (orderCache.size > 50) orderCache.clear();
  orderCache.set(key, out); return out;
}
function clockDeliveries(t0, t1) {
  const out = [];
  for (let w = Math.floor((t0 - MEAL_DUR - FOOD_AFTER) / MEAL_WIN); w * MEAL_WIN <= t1; w++) { const d = delivery(w); if (d && d.at <= t1 && d.at + MEAL_DUR + FOOD_AFTER >= t0) out.push(d); }
  return out;
}
// deliveries (the clock's and the ordered ones) whose time overlaps [t0, t1]
export function deliveries(t0, t1, events) {
  return clockDeliveries(t0, t1).concat(ordered(events).filter((d) => d.at <= t1 && d.at + MEAL_DUR + FOOD_AFTER >= t0)).sort((a, b) => a.at - b.at);
}
const latest = (list) => list.sort((a, b) => b.at - a.at)[0] || null;
const mealAt = (t, events) => latest(deliveries(t, t, events).filter((d) => d.at <= t && t < d.at + MEAL_DUR));
// the latest button press still running that concerns this person (food is a delivery, above)
export function buttonAt(who, t, events) {
  let best = null;
  for (const e of events || []) { const d = EVENT_DUR[e.action], m = BUTTON_ACT[e.action]; if (!d || !m || !m[who] || e.at > t || t >= e.at + d) continue; if (!best || e.at > best.at) best = e; }
  return best;
}

const pickCache = new Map();
function pick(who, s) {
  const key = `${who}:${s}`; if (pickCache.has(key)) return pickCache.get(key);
  const opts = Object.entries(ACTS).filter(([, a]) => a[who] && a[who].w > 0).map(([k, a]) => [k, a[who].w]);
  if (who === "perla") { // her free will looks at what Alex is doing when she decides
    const a = baseAct("alex", s * SLOT);
    if (a === "couch") opts.push(["together", 7]);
    if (a === "nap") opts.push(["sleep", 6]);
  }
  const act = weighted(hash(who, "pick", s), opts);
  if (pickCache.size > 5000) pickCache.clear();
  pickCache.set(key, act); return act;
}
const baseAct = (who, t) => pick(who, slotStart(who, Math.floor(t / SLOT)));
export function scheduleAct(who, t) {
  const s = slotStart(who, Math.floor(t / SLOT));
  let act = pick(who, s);
  if (who === "alex" && act === "couch" && scheduleAct("perla", t).act === "together") act = "together"; // she sat down next to him
  return { act, start: s * SLOT };
}
// a delivery or a button press overrides the schedule (the later one wins): both go to the couch to eat, or do what
// the button says
export function actAt(who, t, events) {
  const d = mealAt(t, events), e = buttonAt(who, t, events);
  if (e && (!d || e.at > d.at)) { const m = BUTTON_ACT[e.action]; return { act: m[who], start: e.at, mode: m.mode || null, ev: e }; }
  if (d) return { act: "eat", start: d.at, meal: d.meal, ev: null };
  return scheduleAct(who, t);
}
export const spec = (who, act) => (ACTS[act] && ACTS[act][who]) || ACTS.together[who];

// change points of a person's plan in (t0, t]
function changes(who, t0, t, events) {
  const out = [];
  for (let j = Math.floor(t0 / SLOT) + 1; j * SLOT <= t; j++) if (isStart(who, j)) out.push(j * SLOT);
  for (const d of deliveries(t0, t, events)) for (const c of [d.at, d.at + MEAL_DUR]) if (c > t0 && c <= t) out.push(c);
  for (const e of events || []) { const d = EVENT_DUR[e.action]; if (d) for (const c of [e.at, e.at + d]) if (c > t0 && c <= t) out.push(c); }
  return [...new Set(out)].sort((a, b) => a - b);
}

// ---------------- walking ----------------
function walkFrom(p, target, t) {
  const pts = p.node ? path(p.node, target).map(pt) : [p, ...path(p.next, target).map(pt)];
  return { t, pts, len0: p.remain };
}
function legs(w) { const L = []; for (let i = 1; i < w.pts.length; i++) L.push(i === 1 && w.len0 != null ? w.len0 : legLen(w.pts[i - 1], w.pts[i])); return L; }
// where on the walk at time t: {room,x,y,dir,moving,transit,next,remain,node,dist}
export function walkAt(w, t) {
  const L = legs(w); let d = Math.max(0, (t - w.t) * SPEED);
  const dist = d;
  for (let i = 0; i < L.length; i++) {
    const a = w.pts[i], b = w.pts[i + 1];
    if (d < L[i]) {
      const f = L[i] ? d / L[i] : 1;
      if (a.room !== b.room || a.transit) return { room: b.room, x: b.x, y: b.y, transit: true, moving: true, next: b.node, remain: L[i] - d, dist };
      const dx = b.x - a.x, dy = b.y - a.y;
      return { room: a.room, x: a.x + dx * f, y: a.y + dy * f, moving: true, dir: Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "right" : "left") : dy > 0 ? "down" : "up", next: b.node, dist };
    }
    d -= L[i];
  }
  const e = w.pts[w.pts.length - 1];
  return { room: e.room, x: e.x, y: e.y, node: e.node, moving: false, dist };
}

// one person at time t: replay the last LOOK seconds of their plan
export function personAt(who, t, events) {
  const t0 = t - LOOK;
  let cur = actAt(who, t0, events), node = spec(who, cur.act).node;
  let w = { t: t0, pts: [pt(node)] };
  for (const c of changes(who, t0, t, events)) {
    const a = actAt(who, c, events), n = spec(who, a.act).node;
    cur = a;
    if (n === node) continue;
    const here = walkAt(w, c);
    const from = here.moving ? (here.transit ? { room: here.room, x: here.x, y: here.y, transit: true, next: here.next, remain: here.remain } : { room: here.room, x: here.x, y: here.y, next: here.next }) : pt(here.node);
    w = walkFrom(from, n, c); node = n;
  }
  const fin = actAt(who, t, events); if (spec(who, fin.act).node === node) cur = fin; // e.g. couch -> together when she sits down next to him
  const now = walkAt(w, t), sp = spec(who, cur.act);
  return { who, act: cur.act, meal: cur.meal || null, mode: cur.mode || null, ev: cur.ev || null, since: cur.start, room: now.room, x: now.x, y: now.y, moving: now.moving, transit: !!now.transit,
    dir: now.moving ? now.dir : sp.dir || "down", pose: now.moving ? (now.transit ? "transit" : "walk") : sp.pose, step: now.dist / SPEED };
}

// the courier of the latest delivery: in through the front door with the bag, hands it over by the kitchen, back out
export function courierAt(t, events) {
  const d = latest(deliveries(t, t, events).filter((x) => x.at <= t)); if (!d) return null;
  const pts = COURIER_PATH.map(pt), dt = t - d.at, L = COURIER_WALK;
  if (dt < L) return { ...walkAt({ t: d.at, pts }, t), bag: true, meal: d.meal };
  if (dt < L + HAND_SEC) return { room: "home", x: NODES.h_k1[1], y: NODES.h_k1[2], dir: "left", moving: false, bag: true, handing: true, meal: d.meal };
  if (dt < 2 * L + HAND_SEC) return { ...walkAt({ t: d.at + L + HAND_SEC, pts: [...pts].reverse() }, t), bag: false, meal: d.meal };
  return null;
}
// the meal on the coffee table (from the hand-over until a minute after they finish), else null
export function foodOnTable(t, events) {
  const d = latest(deliveries(t, t, events).filter((x) => t >= x.at + COURIER_WALK + 1 && t < x.at + MEAL_DUR + FOOD_AFTER));
  return d ? d.meal : null;
}
// the kitchen island sometimes has something on it too (10-minute windows)
export function islandFood(t) {
  const w = Math.floor(t / 600);
  return hash("island", w) < 0.55 ? ISLAND_FOOD[Math.floor(hash("islandk", w) * ISLAND_FOOD.length)] : null;
}

// ---------------- the whole scene at time t ----------------
const COUPLE = new Set(["together", "eat"]);
export function worldAt(t, events = []) {
  const alex = personAt("alex", t, events), perla = personAt("perla", t, events);
  const arrived = (p) => !p.moving;
  let couple = null;
  if (COUPLE.has(alex.act) && COUPLE.has(perla.act) && arrived(alex) && arrived(perla) && alex.room === "home" && perla.room === "home") {
    let mode, label;
    const pressed = [alex, perla].filter((p) => p.mode).sort((a, b) => b.since - a.since)[0];
    if (perla.act === "eat" || alex.act === "eat") { mode = "eat"; label = (perla.meal || alex.meal).label; }
    else if (pressed) { mode = pressed.mode; label = MODE_LABEL[mode]; }
    else { [mode, label] = weighted(hash("couch", Math.floor(alex.since / SLOT)), COUCH_MODES.map((m) => [m, m[2]])); }
    const win = Math.floor(t / 12), kiss = mode === "kiss" || ((mode === "tv" || mode === "cuddle" || mode === "movies") && hash("kiss", win) < 0.35 && t - win * 12 < 3.5);
    couple = { mode, label, kiss, frame: Math.floor(t / (kiss ? 0.9 : 2.2)) % 2 };
  }
  for (const p of [alex, perla]) if (p.pose === "couple" && !couple) p.pose = "sit_back"; // waiting for the other one
  const atDesk = alex.act === "desk" && arrived(alex);
  // smoke break at the desk: a few seconds every minute or two
  const sw = Math.floor(t / 100), st = t - sw * 100 - 20;
  const smoke = atDesk && hash("smoke", sw) < 0.85 && st >= 0 && st < 7 ? (st < 1.2 ? 0 : st < 2.6 ? 1 : st < 5 ? 2 : 3) : -1;
  const sleep = alex.act === "nap" && perla.act === "sleep" && arrived(alex) && arrived(perla);
  // what the portrait shows
  let cam = null;
  if (perla.act === "tiktok" && arrived(perla)) cam = { kind: "tiktok", frame: Math.floor(t / 1.3) % 2, caption: "PERLA · TIKTOK" };
  if ((perla.act === "skincare" || perla.act === "makeup") && arrived(perla)) {
    const seq = perla.act === "skincare" ? [0, 0, 3] : [1, 2, 2, 3];
    cam = { kind: "vanity", frame: seq[Math.floor(t / 1.6) % seq.length], caption: perla.act === "skincare" ? "PERLA · SKINCARE" : "PERLA · MAKEUP" };
  }
  if (couple) cam = couple.kiss ? { kind: "kiss", frame: couple.frame, caption: "ALEX + PERLA" } : { kind: "couple", frame: couple.frame, caption: `ALEX + PERLA · ${couple.label.toUpperCase()}`, meal: couple.mode === "eat" ? (perla.meal || alex.meal) : null };
  if (smoke >= 0) cam = { kind: "smoke", frame: smoke, caption: "ALEX · SMOKE BREAK" };
  return {
    t, alex, perla, couple, atDesk, smoke, cam, sleep,
    courier: courierAt(t, events), food: foodOnTable(t, events), island: islandFood(t),
    movie: couple?.mode === "movies", nap: couple?.mode === "nap",
    tv: (alex.room === "home" && arrived(alex) && (alex.act === "couch" || COUPLE.has(alex.act))) || (arrived(perla) && (perla.act === "tiktok" || COUPLE.has(perla.act))),
  };
}
const WHERE = { desk: "his desk", watch: "the radar screens", radar: "the radar table", lounge: "the radar lounge", kitchen: "the kitchen", fridge: "the fridge", bedroom: "the bedroom",
  skincare: "the vanity", makeup: "the vanity", stretch: "the living room", nap: "bed", sleep: "bed", eat: "the couch, food is here" };
export function describe(p, w) {
  if (p.pose === "transit") return "walking between rooms";
  if (p.moving) return `on the way to ${WHERE[p.act] || "the couch"}`;
  if (w && w.couple && (p.act === "together" || p.act === "eat")) return w.couple.label;
  if (p.act === "eat") return `waiting for ${p.who === "alex" ? "Perla" : "Alex"} · ${p.meal.label}`;
  if (p.act === "together") return `waiting for ${p.who === "alex" ? "Perla" : "Alex"} on the couch`;
  if (p.act === "nap" && w && w.sleep) return "sleeping, Perla next to him";
  return ACTS[p.act]?.label || p.act;
}
