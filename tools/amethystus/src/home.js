// HOME: Alex's house at Christmas (art/v2/home.png, his purple house map). Fireplace and candles breathe, the tree
// twinkles, the TV glows when someone watches (a movie glow on movie night), the bedroom dims when they sleep, a
// delivered meal sits on the coffee table while they eat, the kitchen island sometimes has food on it.
// People come from world.js; drawing from people.js.
import { W, H } from "./scene.js";
import { NODES } from "./world.js";
import { drawPerson, drawCouple, drawCourier, sprite, hearts, zzz, sparkles, phoneGlow } from "./people.js";
import { flames } from "./office.js";

const FIRE = { x: 126, y: 57, w: 26, h: 14 };
const TV = [[20, 70], [35, 66], [35, 123], [20, 129]];
const BEDROOM = [[12, 162], [157, 162], [157, 247], [12, 247]];
const CANDLES = [[68, 19], [70, 31], [100, 62.5], [158, 62.5], [97, 21], [161, 21], [37, 96], [31, 111], [31, 126], [140, 186], [159, 177], [246, 133], [282, 131], [335, 98], [292, 21]];
const TREE = []; { // lights on the tree: deterministic points inside its triangle
  let s = 7; const r = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  while (TREE.length < 30) { const v = r(), y = 37 + v * 40, half = 2 + v * 17, x = 80 + (r() * 2 - 1) * half; TREE.push([x, y, r()]); }
}
const BULBS = [[254, 117], [258.5, 116.5], [263.5, 116.5], [268.5, 116.5], [273, 117], [253, 122], [253, 127], [253, 132], [253, 137], [274, 122], [274, 127], [274, 132], [274, 137]];
// where a meal's dishes go on the coffee table (front edge, bottom-centre anchors), by how many dishes there are
const TABLE = { 1: [123], 2: [111, 135], 3: [105, 122, 139] }, TABLE_Y = 121.5, ISLAND = [256, 75];

function poly(ctx, pts) { ctx.beginPath(); ctx.moveTo(...pts[0]); for (const p of pts.slice(1)) ctx.lineTo(...p); ctx.closePath(); }

export function renderHome(ctx, BG, S) {
  const t = S.t, w = S.world;
  ctx.imageSmoothingEnabled = false;
  if (BG) ctx.drawImage(BG, 0, 0, W, H); else { ctx.fillStyle = "#1b1020"; ctx.fillRect(0, 0, W, H); }
  ctx.save(); ctx.globalCompositeOperation = "lighter";
  // fireplace: a warm breathing glow and dancing sparks
  const f = 0.55 + 0.25 * Math.sin(t * 9) * Math.sin(t * 3.7) + 0.2 * Math.sin(t * 17);
  const g = ctx.createRadialGradient(FIRE.x, FIRE.y, 1, FIRE.x, FIRE.y, 26);
  g.addColorStop(0, `rgba(255,150,50,${0.30 * f})`); g.addColorStop(1, "rgba(255,120,40,0)"); ctx.fillStyle = g; ctx.fillRect(FIRE.x - 30, FIRE.y - 24, 60, 46);
  for (let i = 0; i < 7; i++) { const age = (t * 0.9 + i / 7) % 1, sx = FIRE.x - 10 + ((i * 37) % 20) + Math.sin(t * 6 + i) * 1.5; ctx.fillStyle = `rgba(255,${180 + i * 8},90,${(1 - age) * 0.9})`; ctx.fillRect(sx, FIRE.y + 4 - age * 12, 0.5, 0.5 + (1 - age)); }
  // the tree
  for (const [x, y, ph] of TREE) { const a = 0.5 + 0.5 * Math.sin(t * (2 + ph * 3) + ph * 20); if (a < 0.35) continue; ctx.fillStyle = ph < 0.33 ? `rgba(255,215,120,${a})` : ph < 0.66 ? `rgba(255,90,120,${a})` : `rgba(255,255,240,${a})`; ctx.fillRect(x - 0.5, y - 0.5, 1, 1); ctx.fillStyle = `rgba(255,200,120,${a * 0.18})`; ctx.fillRect(x - 1.5, y - 1.5, 3, 3); }
  const star = 0.6 + 0.4 * Math.sin(t * 2.2); ctx.fillStyle = `rgba(255,230,140,${0.25 * star})`; ctx.beginPath(); ctx.arc(80, 33, 5, 0, Math.PI * 2); ctx.fill();
  // TV: a soft flicker when someone watches; movie night is brighter and changes colour with the scenes
  if (w.tv) {
    const scene = Math.floor(t / 4), hue = w.movie ? [210, 25, 280, 190, 40][scene % 5] : 260, flick = 0.75 + 0.25 * Math.sin(t * 11) * Math.sin(t * 2.3);
    poly(ctx, TV); ctx.fillStyle = `hsla(${hue},80%,60%,${(w.movie ? 0.35 : 0.18) * flick})`; ctx.fill();
    const cone = ctx.createRadialGradient(36, 96, 2, 36, 96, w.movie ? 70 : 48); cone.addColorStop(0, `hsla(${hue},80%,65%,${(w.movie ? 0.16 : 0.08) * flick})`); cone.addColorStop(1, "hsla(0,0%,0%,0)");
    ctx.fillStyle = cone; ctx.fillRect(36, 40, 110, 110);
  }
  // vanity bulbs when she sits there
  const atVanity = !w.perla.moving && (w.perla.act === "skincare" || w.perla.act === "makeup");
  for (const [x, y] of BULBS) { const a = atVanity ? 0.35 + 0.2 * Math.sin(t * 3 + x) : 0.1; ctx.fillStyle = `rgba(255,235,190,${a})`; ctx.beginPath(); ctx.arc(x, y, 1.6, 0, Math.PI * 2); ctx.fill(); }
  ctx.restore();
  flames(ctx, CANDLES, t, false);
  // the delivered meal on the coffee table; popcorn for a movie; something on the kitchen island now and then
  if (w.food) { const xs = TABLE[w.food.items.length] || TABLE[3]; w.food.items.slice(0, 3).forEach((k, i) => sprite(ctx, `food.${k}`, xs[i], TABLE_Y)); }
  else if (w.movie) sprite(ctx, "food.popcorn", 134, TABLE_Y);
  if (w.island) sprite(ctx, `food.${w.island}`, ISLAND[0], ISLAND[1]);
  // people, back to front
  const list = [];
  for (const p of [w.alex, w.perla]) if (p.room === "home" && !(w.couple && (p.pose === "couple"))) list.push({ y: p.y, draw: () => drawPerson(ctx, p, t), p });
  if (w.couple) list.push({ y: NODES.h_couch[2], draw: () => drawCouple(ctx, NODES.h_couch[1], NODES.h_couch[2], w.couple) });
  if (w.courier && w.courier.room === "home") list.push({ y: w.courier.y, draw: () => drawCourier(ctx, w.courier, t) });
  list.sort((a, b) => a.y - b.y).forEach((o) => o.draw());
  // effects
  const [cx, cy] = [NODES.h_couch[1], NODES.h_couch[2] - 20];
  if (w.couple && w.couple.mode !== "nap" && w.couple.mode !== "eat") hearts(ctx, cx, cy, t, w.couple.kiss || w.couple.mode === "cuddle" ? 5 : 2);
  if (w.couple && w.couple.mode === "eat") sparkles(ctx, 122, 112, t, 4, 12);
  if (w.nap) zzz(ctx, cx + 6, cy - 2, t);
  if (w.perla.act === "tiktok" && !w.perla.moving && !w.couple) phoneGlow(ctx, w.perla.x + 1, w.perla.y - 11, t);
  if (atVanity) sparkles(ctx, 264, 128, t, 6, 10);
  // the bedroom dims while they sleep (the lamps keep a glow)
  if (w.sleep) {
    ctx.save(); poly(ctx, BEDROOM); ctx.fillStyle = "rgba(10,6,30,0.55)"; ctx.fill();
    ctx.globalCompositeOperation = "lighter"; for (const [x, y] of [[66, 191], [146, 186]]) { ctx.fillStyle = "rgba(255,190,110,0.10)"; ctx.beginPath(); ctx.arc(x, y, 9, 0, Math.PI * 2); ctx.fill(); }
    ctx.restore(); zzz(ctx, 112, 186, t);
  }
}
