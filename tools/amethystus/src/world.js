// ALEX (the CHIEF) and PERLA: where they are and what they are doing, as a PURE function of the clock and the couple's
// button events. Free will is a seeded schedule (the same seed on every screen), so Alex's screen and Perla's phone
// show the same people in the same places. A button event overrides the schedule for its duration. Visual only:
// nothing here touches trading.
//
// The world is three rooms (office, radar, home), each in its own 384x256 units. Rooms are joined by door-to-door
// corridors (off screen, CORRIDOR seconds), so the layout on screen (side by side, stacked on a phone) never matters.
export const SPEED = 34;     // units per second, walking
export const CORRIDOR = 4;   // seconds between two rooms' doors
export const SLOT = 20;      // free will decides on 20 s slots
export const MAXSLOTS = 8;   // ...and never sticks with one plan for more than 8 slots
export const LOOK = 300;     // seconds of history each frame replays (walks are far shorter)

// ---------------- the map: nodes [room, x, y] and walkable edges ----------------
export const NODES = {
  // office: the door is the bottom-right corner (right of the dialogue box), the aisle runs past the servers
  o_door: ["office", 386, 238], o_a: ["office", 364, 238], o_b: ["office", 341, 219], o_c: ["office", 337, 150], o_side: ["office", 324, 119], o_visit: ["office", 331, 129],
  // radar: the door is bottom-left, between the plant and the lounge
  r_door: ["radar", 68, 258], r_a: ["radar", 68, 238], r_b: ["radar", 68, 180], r_c: ["radar", 140, 180], r_watch: ["radar", 127, 171],
  r_f: ["radar", 146, 202], r_table: ["radar", 192, 203], r_g: ["radar", 240, 202], r_lgap: ["radar", 140, 226], r_rgap: ["radar", 246, 226],
  r_sofaL: ["radar", 112, 224], r_sofaR: ["radar", 273, 224],
  // home: the front door is the bottom of the hallway
  h_door: ["home", 196, 258], h_a: ["home", 196, 236], h_b: ["home", 194, 162], h_c: ["home", 190, 152], h_stretch: ["home", 192, 128],
  h_g: ["home", 74, 155], h_h: ["home", 74, 136], h_couchA: ["home", 110, 141], h_couchP: ["home", 136, 141], h_couch: ["home", 123, 141],
  h_k1: ["home", 198, 95], h_kitchen: ["home", 222, 72], h_k2: ["home", 240, 104], h_k3: ["home", 309, 104], h_fridge: ["home", 318, 66],
  h_v1: ["home", 232, 172], h_vanity: ["home", 264, 155],
  h_bd1: ["home", 192, 196], h_bd2: ["home", 172, 202], h_bedroom: ["home", 146, 222], h_bedA: ["home", 97, 196], h_bedP: ["home", 118, 196],
};
const EDGES = [
  ["o_door", "o_a"], ["o_a", "o_b"], ["o_b", "o_c"], ["o_c", "o_side"], ["o_c", "o_visit"], ["o_side", "o_visit"],
  ["r_door", "r_a"], ["r_a", "r_b"], ["r_b", "r_c"], ["r_c", "r_watch"], ["r_c", "r_f"], ["r_f", "r_table"], ["r_table", "r_g"],
  ["r_f", "r_lgap"], ["r_lgap", "r_sofaL"], ["r_g", "r_rgap"], ["r_rgap", "r_sofaR"],
  ["h_door", "h_a"], ["h_a", "h_b"], ["h_b", "h_c"], ["h_c", "h_stretch"], ["h_c", "h_g"], ["h_g", "h_h"], ["h_h", "h_couchA"], ["h_couchA", "h_couch"], ["h_couch", "h_couchP"],
  ["h_stretch", "h_k1"], ["h_k1", "h_kitchen"], ["h_k1", "h_k2"], ["h_k2", "h_k3"], ["h_k3", "h_fridge"],
  ["h_b", "h_v1"], ["h_v1", "h_vanity"], ["h_b", "h_bd1"], ["h_bd1", "h_bd2"], ["h_bd2", "h_bedroom"], ["h_bedroom", "h_bedA"], ["h_bedroom", "h_bedP"],
  // corridors between the rooms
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

// ---------------- what they do ----------------
// node: where; pose: how they look there; w: free-will weight (0 = only by button); dur: event length (s).
export const ACTS = {
  desk:     { alex: { node: "o_side", pose: "chief", w: 6 }, label: "at his desk" },
  watch:    { alex: { node: "r_watch", pose: "stand", dir: "up", w: 1 }, label: "reading the radar screens" },
  radar:    { alex: { node: "r_table", pose: "stand", dir: "up", w: 1 }, label: "at the radar table" },
  lounge:   { alex: { node: "r_sofaR", pose: "sit_side", dir: "left", w: 0.7 }, perla: { node: "r_sofaL", pose: "sit_side", dir: "right", w: 1.4 }, label: "snacks in the radar lounge" },
  couch:    { alex: { node: "h_couchA", pose: "sit_back", w: 1.5 }, label: "watching TV" },
  tiktok:   { perla: { node: "h_couchP", pose: "sit_back", w: 4 }, label: "TikTok on the couch" },
  kitchen:  { alex: { node: "h_kitchen", pose: "stand", dir: "right", w: 0.8 }, perla: { node: "h_kitchen", pose: "stand", dir: "right", w: 1.2 }, label: "in the kitchen" },
  fridge:   { alex: { node: "h_fridge", pose: "stand", dir: "up", w: 0.4 }, perla: { node: "h_fridge", pose: "stand", dir: "up", w: 0.8 }, label: "at the fridge" },
  bedroom:  { alex: { node: "h_bedroom", pose: "stand", dir: "left", w: 0.8 }, perla: { node: "h_bedroom", pose: "stand", dir: "left", w: 0.6 }, label: "in the bedroom" },
  skincare: { perla: { node: "h_vanity", pose: "sit_back", w: 1.6 }, label: "skincare at the vanity", cam: "skincare" },
  makeup:   { perla: { node: "h_vanity", pose: "sit_back", w: 1.6 }, label: "makeup at the vanity", cam: "makeup" },
  stretch:  { perla: { node: "h_stretch", pose: "stretch", w: 1 }, label: "stretching" },
  visit:    { perla: { node: "o_visit", pose: "stand", dir: "left", w: 0 }, label: "visiting Alex at his desk" },
  together: { alex: { node: "h_couchA", pose: "couple" }, perla: { node: "h_couchP", pose: "couple" }, label: "watching TV together" },
  // the buttons (both screens; makeup and skincare also from Perla's link)
  cuddle:   { alex: { node: "h_couchA", pose: "couple" }, perla: { node: "h_couchP", pose: "couple" }, label: "cuddling on the couch", dur: 90 },
  kiss:     { alex: { node: "h_couchA", pose: "couple" }, perla: { node: "h_couchP", pose: "couple" }, label: "kissing", dur: 25 },
  nap:      { alex: { node: "h_couchA", pose: "couple" }, perla: { node: "h_couchP", pose: "couple" }, label: "napping on the couch", dur: 150 },
  sleep:    { alex: { node: "h_bedA", pose: "bed" }, perla: { node: "h_bedP", pose: "bed" }, label: "sleeping", dur: 240 },
  movies:   { alex: { node: "h_couchA", pose: "couple" }, perla: { node: "h_couchP", pose: "couple" }, label: "movie night", dur: 180 },
  food:     { alex: { node: "h_couchA", pose: "couple" }, perla: { node: "h_couchP", pose: "couple" }, label: "food is here", dur: 120 },
};
export const BUTTONS = { alex: ["cuddle", "food", "nap", "sleep", "kiss", "movies"], perla: ["cuddle", "food", "nap", "sleep", "kiss", "movies", "makeup", "skincare"] };
export const EVENT_DUR = { cuddle: 90, kiss: 25, nap: 150, sleep: 240, movies: 180, food: 120, makeup: 60, skincare: 60 };
const PERLA_ONLY = new Set(["makeup", "skincare"]);
export const FOOD_STAYS = 300; // the food stays on the coffee table this long after it arrives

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
const pickCache = new Map();
function pick(who, s) {
  const key = `${who}:${s}`; if (pickCache.has(key)) return pickCache.get(key);
  const opts = Object.entries(ACTS).filter(([, a]) => a[who] && a[who].w > 0).map(([k, a]) => [k, a[who].w]);
  let act;
  if (who === "perla") { // her free will looks at what Alex is doing when she decides
    const a = baseAct("alex", s * SLOT);
    if (a === "couch") opts.push(["together", 7]);
    if (a === "desk") opts.push(["visit", 1.6]);
    act = weighted(hash("perla", "pick", s), opts);
  } else act = weighted(hash(who, "pick", s), opts);
  if (pickCache.size > 5000) pickCache.clear();
  pickCache.set(key, act); return act;
}
const baseAct = (who, t) => pick(who, slotStart(who, Math.floor(t / SLOT)));
export function scheduleAct(who, t) {
  const s = slotStart(who, Math.floor(t / SLOT));
  let act = pick(who, s);
  if (who === "alex" && act === "couch" && scheduleAct("perla", t).act === "together") act = "together"; // she joined him
  return { act, start: s * SLOT };
}
// the latest button event still running that concerns this person
export function eventAct(who, t, events) {
  let best = null;
  for (const e of events || []) {
    const d = EVENT_DUR[e.action]; if (!d || e.at > t || t >= e.at + d) continue;
    if (who === "alex" && PERLA_ONLY.has(e.action)) continue;
    if (!best || e.at > best.at) best = e;
  }
  return best ? { act: best.action, start: best.at, ev: best } : null;
}
export const actAt = (who, t, events) => eventAct(who, t, events) || scheduleAct(who, t);
export const spec = (who, act) => (ACTS[act] && ACTS[act][who]) || ACTS.together[who];

// change points of a person's plan in (t0, t]
function changes(who, t0, t, events) {
  const out = [];
  for (let j = Math.floor(t0 / SLOT) + 1; j * SLOT <= t; j++) if (isStart(who, j)) out.push(j * SLOT);
  for (const e of events || []) { const d = EVENT_DUR[e.action]; if (!d) continue; for (const c of [e.at, e.at + d]) if (c > t0 && c <= t) out.push(c); }
  return [...new Set(out)].sort((a, b) => a - b);
}

// ---------------- walking ----------------
// A walk: points (room, x, y, node?) starting at time t; the first leg may be the rest of a corridor (len0).
function walkFrom(p, target, t) {
  let pts;
  if (p.node) pts = path(p.node, target).map(pt);
  else pts = [p, ...path(p.next, target).map(pt)];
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
  return { who, act: cur.act, ev: cur.ev || null, since: cur.start, room: now.room, x: now.x, y: now.y, moving: now.moving, transit: !!now.transit,
    dir: now.moving ? now.dir : sp.dir || "down", pose: now.moving ? (now.transit ? "transit" : "walk") : sp.pose, step: now.dist / SPEED, arrivedAt: now.moving ? null : t };
}

// the delivery person for a food order: in through the front door, hands the bag over by the couch, back out
const COURIER_PATH = ["h_door", "h_a", "h_b", "h_c", "h_stretch", "h_k1"];
export function courierAt(t, events) {
  const e = [...(events || [])].filter((x) => x.action === "food" && x.at <= t).sort((a, b) => b.at - a.at)[0]; if (!e) return null;
  const pts = COURIER_PATH.map(pt).filter((p) => p.room === "home"), inn = { t: e.at, pts }, L = legs(inn).reduce((s, x) => s + x, 0) / SPEED;
  const dt = t - e.at, HAND = 2.5;
  if (dt < L) return { ...walkAt(inn, t), bag: true, food: false };
  if (dt < L + HAND) return { room: "home", x: NODES.h_k1[1], y: NODES.h_k1[2], dir: "left", moving: false, bag: true, food: true, handing: true };
  const out = { t: e.at + L + HAND, pts: [...pts].reverse() };
  if (dt < 2 * L + HAND) return { ...walkAt(out, t), bag: false, food: true };
  return null;
}
export function foodOnTable(t, events) {
  const e = [...(events || [])].filter((x) => x.action === "food" && x.at <= t).sort((a, b) => b.at - a.at)[0]; if (!e) return false;
  const L = legs({ pts: COURIER_PATH.map(pt) }).reduce((s, x) => s + x, 0) / SPEED;
  return t >= e.at + L + 1 && t < e.at + L + FOOD_STAYS;
}

// ---------------- the whole scene at time t ----------------
const COUPLE = new Set(["together", "cuddle", "kiss", "nap", "movies", "food"]);
export function worldAt(t, events = []) {
  const alex = personAt("alex", t, events), perla = personAt("perla", t, events);
  const arrived = (p) => !p.moving;
  // both arrived on the couch for a couple plan -> one couple sprite; otherwise each sits on their own
  let couple = null;
  if (COUPLE.has(alex.act) && COUPLE.has(perla.act) && arrived(alex) && arrived(perla) && alex.room === "home" && perla.room === "home") {
    const mode = perla.ev ? perla.act : alex.act;
    const win = Math.floor(t / 12), kissing = mode === "kiss" || (mode !== "nap" && hash("kiss", win) < 0.35 && t - win * 12 < 3.5);
    couple = { mode, kiss: kissing, frame: Math.floor(t / (kissing ? 0.9 : 2.2)) % 2 };
  }
  for (const p of [alex, perla]) if (p.pose === "couple" && !couple) p.pose = "sit_back"; // waiting for the other one
  const atDesk = alex.act === "desk" && arrived(alex);
  // smoke break at the desk: a few seconds every minute or two
  const sw = Math.floor(t / 100), st = t - sw * 100 - 20;
  const smoke = atDesk && hash("smoke", sw) < 0.85 && st >= 0 && st < 7 ? (st < 1.2 ? 0 : st < 2.6 ? 1 : st < 5 ? 2 : 3) : -1;
  // what the CAM window shows
  let cam = null;
  if (perla.act === "tiktok" && arrived(perla) && perla.room === "home") cam = { kind: "tiktok", frame: Math.floor(t / 1.3) % 2, caption: "PERLA · TIKTOK" };
  if ((perla.act === "skincare" || perla.act === "makeup") && arrived(perla)) {
    const seq = perla.act === "skincare" ? [0, 0, 3] : [1, 2, 2, 3];
    cam = { kind: "vanity", frame: seq[Math.floor(t / 1.6) % seq.length], caption: perla.act === "skincare" ? "PERLA · SKINCARE" : "PERLA · MAKEUP" };
  }
  if (couple) cam = couple.kiss ? { kind: "kiss", frame: couple.frame, caption: "ALEX + PERLA" } : { kind: "couple", frame: couple.frame, caption: `ALEX + PERLA · ${ACTS[couple.mode].label.toUpperCase()}` };
  if (smoke >= 0) cam = { kind: "smoke", frame: smoke, caption: "ALEX · SMOKE BREAK" };
  return {
    t, alex, perla, couple, atDesk, smoke, cam,
    courier: courierAt(t, events), food: foodOnTable(t, events),
    movie: couple?.mode === "movies", nap: couple?.mode === "nap", sleep: alex.act === "sleep" && perla.act === "sleep" && arrived(alex) && arrived(perla),
    tv: (alex.room === "home" && (alex.act === "couch" || COUPLE.has(alex.act)) && arrived(alex)) || (perla.room === "home" && arrived(perla) && (perla.act === "tiktok" || COUPLE.has(perla.act))),
  };
}
const WHERE = { desk: "his desk", watch: "the radar screens", radar: "the radar table", lounge: "the radar lounge", kitchen: "the kitchen", fridge: "the fridge", bedroom: "the bedroom",
  skincare: "the vanity", makeup: "the vanity", stretch: "the living room", visit: "Alex's desk", sleep: "bed" };
export const describe = (p) => (p.pose === "transit" ? "walking between rooms" : p.moving ? `on the way to ${WHERE[p.act] || "the couch"}` : ACTS[p.act]?.label || p.act);
