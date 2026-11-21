// The office scene: layout (pure data) + the renderer (canvas 2D, 1 world pixel = 1 canvas pixel, scaled up by CSS).
import { PAL, text, textWidth, SPRITES, drawGrid, charColors, box, px, line, plant, crystal } from "./art.js";

export const W = 432, H = 248;

const LOOKS = {
  whales: { hair: "#1f3a44", hair2: "#16282f", skin: "#f0c49c", skin2: "#d6a27a", shirt: "#2f8f9d", shirt2: "#226b76", pants: "#3a3550" },
  news: { hair: "#8a3b22", hair2: "#6a2a17", skin: "#c98e66", skin2: "#a8714d", shirt: "#d9a53b", shirt2: "#b0832a", pants: "#40384f" },
  chart: { hair: "#e3b85a", hair2: "#c0953c", skin: "#f3cfae", skin2: "#d9ae8a", shirt: "#3f6fc4", shirt2: "#2f5498", pants: "#2f2a3a" },
  risk: { hair: "#231c26", hair2: "#141016", skin: "#8d5a3b", skin2: "#71452c", shirt: "#c2453b", shirt2: "#962f28", pants: "#2f2a3a" },
  size: { hair: "#d9d2c6", hair2: "#b3ab9e", skin: "#f0c49c", skin2: "#d6a27a", shirt: "#4e9a4a", shirt2: "#3a7637", pants: "#3a3550" },
  grok: { hair: "#e8e8ee", hair2: "#b9b9c4", skin: "#d8a47c", skin2: "#b9845c", shirt: "#1d1d24", shirt2: "#0e0e12", pants: "#2a2a33" },
  chief: { hair: "#3b2618", hair2: "#26170e", skin: "#e9b98f", skin2: "#cc9a70", shirt: "#4b2f6b", shirt2: "#3a2354", pants: "#2a1f33", tie: "#f2c14e" },
};

// Desks: x,y = top-left of the desk top. Bubble anchors are world coords (bottom-center of the bubble).
export const DESKS = [
  { id: "whales", job: "WHALES", x: 28, y: 88 }, { id: "news", job: "NEWS", x: 108, y: 88 }, { id: "chart", job: "CHART", x: 188, y: 88 },
  { id: "risk", job: "RISK", x: 28, y: 158 }, { id: "size", job: "SIZE", x: 108, y: 158 }, { id: "grok", job: "GROK", x: 188, y: 158 },
];
export const CHIEF = { id: "chief", job: "CHIEF", x: 300, y: 128, w: 108, seat: { x: 354, y: 128 } };
const AISLE1 = 140, AISLE2 = 207, HALL_X = 282, HAND_Y = 176;

export function layout() {
  return DESKS.map((d, i) => {
    const seat = { x: d.x + 40, y: d.y + 34 }, row2 = d.y > 120;
    const route = [{ x: seat.x, y: row2 ? AISLE2 : AISLE1 }, { x: HALL_X, y: row2 ? AISLE2 : AISLE1 }, { x: HALL_X, y: HAND_Y }, { x: 312 + i * 14, y: HAND_Y }];
    return { ...d, seat, route, look: LOOKS[d.id], bubble: { x: d.x + 34, y: d.y - 13 } };
  });
}
export const CHIEF_BUBBLE = { x: 354, y: 100 };

// ---------- pieces ----------
function floor(ctx) {
  for (let y = 60; y < H; y += 8) {
    const off = ((y / 8) % 2) * 12;
    for (let x = -off; x < W; x += 24) {
      const k = ((x * 7 + y * 13) >>> 0) % 3;
      ctx.fillStyle = [PAL.floor1, PAL.floor2, PAL.floor3][k]; ctx.fillRect(x, y, 24, 8);
      ctx.fillStyle = PAL.floorLine; ctx.fillRect(x, y + 7, 24, 1); ctx.fillRect(x + 23, y, 1, 8);
      ctx.fillStyle = PAL.floorHi; ctx.fillRect(x + 2, y + 1, 6, 1);
      if (k === 1) { ctx.fillStyle = PAL.floor3; ctx.fillRect(x + 12, y + 3, 5, 1); }
    }
  }
}
function rug(ctx, x, y, w, h) {
  box(ctx, x, y, w, h, PAL.rugB); ctx.fillStyle = PAL.rug; ctx.fillRect(x + 3, y + 3, w - 6, h - 6);
  ctx.fillStyle = PAL.rug2;
  for (let i = x + 6; i < x + w - 6; i += 6) { ctx.fillRect(i, y + 5, 3, 1); ctx.fillRect(i, y + h - 6, 3, 1); }
  for (let j = y + 8; j < y + h - 8; j += 6) { ctx.fillRect(x + 5, j, 1, 3); ctx.fillRect(x + w - 6, j, 1, 3); }
  ctx.fillStyle = PAL.rugHi; ctx.fillRect(x + 1, y + 1, w - 2, 1);
}
function wall(ctx, env) {
  ctx.fillStyle = PAL.wallTop; ctx.fillRect(0, 0, W, 4);
  ctx.fillStyle = PAL.wall; ctx.fillRect(0, 4, W, 40);
  for (let x = 8; x < W; x += 16) { ctx.fillStyle = PAL.wallLine; ctx.fillRect(x, 4, 1, 40); ctx.fillStyle = PAL.wallLight; ctx.fillRect(x + 1, 4, 1, 40); }
  ctx.fillStyle = PAL.trim; ctx.fillRect(0, 44, W, 2); ctx.fillStyle = PAL.trimDark; ctx.fillRect(0, 46, W, 1);
  ctx.fillStyle = PAL.wains; ctx.fillRect(0, 47, W, 11);
  for (let x = 4; x < W; x += 24) { ctx.fillStyle = PAL.wallLine; ctx.fillRect(x, 49, 18, 1); ctx.fillRect(x, 49, 1, 7); }
  ctx.fillStyle = PAL.base; ctx.fillRect(0, 58, W, 2);
  ctx.fillStyle = PAL.shadow; ctx.fillRect(0, 60, W, 2);
  // window with the Athens sky
  const h = env.athensH + env.athensM / 60, night = h < 6.5 || h >= 18.5, dusk = !night && (h < 8 || h > 17);
  box(ctx, 26, 9, 46, 32, PAL.trimDark);
  ctx.fillStyle = night ? PAL.skyNight : dusk ? PAL.skyDusk : PAL.skyDay; ctx.fillRect(28, 11, 42, 28);
  ctx.fillStyle = night ? PAL.skyNight2 : PAL.skyDay2; ctx.fillRect(28, 27, 42, 12);
  if (night) { for (const [sx, sy] of [[32, 14], [44, 18], [60, 13], [52, 22], [38, 24], [66, 20]]) px(ctx, sx, sy, (env.t * 2 + sx) % 5 < 4 ? PAL.white : PAL.grey); px(ctx, 62, 16, PAL.gold); px(ctx, 63, 16, PAL.gold); px(ctx, 62, 17, PAL.gold); }
  else { ctx.fillStyle = PAL.white; ctx.fillRect(34 + ((env.t * 2) % 30), 16, 8, 2); ctx.fillRect(36 + ((env.t * 2) % 30), 15, 4, 1); }
  // city skyline in the window
  ctx.fillStyle = night ? "#121833" : "#6d8fb0";
  for (const [bx, bh] of [[28, 8], [33, 12], [39, 6], [44, 14], [51, 9], [57, 11], [63, 7], [67, 10]]) ctx.fillRect(bx, 39 - bh, 5, bh);
  if (night) for (const [lx, ly] of [[34, 30], [46, 28], [46, 32], [58, 31], [52, 34], [68, 33]]) px(ctx, lx, ly, PAL.gold);
  ctx.fillStyle = PAL.trimDark; ctx.fillRect(48, 11, 2, 28); ctx.fillRect(28, 24, 42, 1);
  ctx.fillStyle = PAL.trim; ctx.fillRect(25, 41, 48, 2);
  // clock (Athens time)
  const cx = 94, cy = 24;
  for (let a = 0; a < 64; a++) { const r = 9; px(ctx, Math.round(cx + Math.cos(a / 64 * 6.283) * r), Math.round(cy + Math.sin(a / 64 * 6.283) * r), PAL.ink); }
  ctx.fillStyle = PAL.white; for (let yy = -8; yy <= 8; yy++) { const ww = Math.floor(Math.sqrt(64 - yy * yy)); ctx.fillRect(cx - ww, cy + yy, ww * 2 + 1, 1); }
  for (let k = 0; k < 12; k++) px(ctx, Math.round(cx + Math.cos(k / 12 * 6.283) * 7), Math.round(cy + Math.sin(k / 12 * 6.283) * 7), PAL.grey);
  const ha = ((h % 12) / 12) * 6.283 - 1.5708, ma = (env.athensM / 60) * 6.283 - 1.5708;
  line(ctx, cx, cy, cx + Math.cos(ha) * 4, cy + Math.sin(ha) * 4, PAL.ink);
  line(ctx, cx, cy, cx + Math.cos(ma) * 6, cy + Math.sin(ma) * 6, PAL.rug);
  px(ctx, cx, cy, PAL.red);
  // banner with the amethyst crystal
  box(ctx, 312, 6, 28, 34, PAL.rugB); ctx.fillStyle = PAL.rug; ctx.fillRect(314, 8, 24, 30);
  ctx.fillStyle = PAL.rugB; for (let i = 0; i < 7; i++) { ctx.fillRect(312 + i * 4, 40, 2, 2 + (i % 2) * 2); }
  ctx.fillStyle = PAL.trim; ctx.fillRect(309, 5, 34, 2);
  crystal(ctx, 321, 15);
  // bookshelf
  box(ctx, 350, 12, 46, 46, PAL.deskFront2); ctx.fillStyle = PAL.deskFront; ctx.fillRect(352, 14, 42, 42);
  const books = ["#c2453b", "#3f6fc4", "#d9a53b", "#4e9a4a", "#7b4fa0", "#e3e0d8", "#2f8f9d"];
  for (let s = 0; s < 3; s++) {
    ctx.fillStyle = PAL.deskFront2; ctx.fillRect(352, 27 + s * 14, 42, 2);
    let bx = 354; for (let b = 0; bx < 390; b++) { const bw = 2 + ((b * 7 + s * 3) % 3), bh = 9 + ((b + s) % 3); ctx.fillStyle = books[(b * 3 + s * 2) % books.length]; ctx.fillRect(bx, 27 + s * 14 - bh, bw, bh); bx += bw + (b % 4 === 3 ? 2 : 0); }
  }
  plant(ctx, 403, 38, Math.round(Math.sin(env.t * 0.8) * 0.6));
}

function miniLine(ctx, x, y, w, h, series, color) {
  const s = (series || []).slice(-w); if (s.length < 2) { text(ctx, "...", x + 2, y + h / 2 - 2, PAL.dim); return; }
  let lo = Math.min(...s), hi = Math.max(...s); if (hi - lo < 1e-12) { hi += 1; lo -= 1; }
  const yy = (v) => y + h - 1 - Math.round(((v - lo) / (hi - lo)) * (h - 1));
  const c = color || (s[s.length - 1] >= s[0] ? PAL.green : PAL.red);
  let prev = yy(s[0]);
  for (let i = 1; i < s.length; i++) { const v = yy(s[i]); ctx.fillStyle = c; const a = Math.min(prev, v), b = Math.max(prev, v); ctx.fillRect(x + i - 1 + (w - s.length), a, 1, b - a + 1); prev = v; }
  px(ctx, x + w - 1, prev, PAL.white);
}
function screenContent(ctx, x, y, w, h, scr, t) {
  if (!scr) return;
  if (scr.kind === "line") miniLine(ctx, x + 1, y + 3, w - 2, h - 4, scr.series, scr.color);
  if (scr.kind === "bars") {
    const b = (scr.bars || []).slice(0, Math.floor((w - 2) / 2));
    const mx = Math.max(1, ...b.map((e) => e.usd));
    b.forEach((e, i) => { const hh = Math.max(1, Math.round((e.usd / mx) * (h - 4))); ctx.fillStyle = e.side === "buy" ? PAL.green : PAL.red; ctx.fillRect(x + w - 3 - i * 2, y + h - 1 - hh, 1, hh); });
    if (!b.length) text(ctx, "...", x + 2, y + 6, PAL.dim);
  }
  if (scr.kind === "text") {
    (scr.rows || []).slice(0, 5).forEach((len, i) => { ctx.fillStyle = i === 0 ? PAL.gold : PAL.grey; ctx.fillRect(x + 2, y + 2 + i * 3, Math.max(3, Math.min(w - 4, len)), 1); });
    if ((t * 2) % 2 < 1) px(ctx, x + 2 + Math.min(w - 5, (scr.rows || [8])[0] || 8), y + 2, PAL.white);
  }
  if (scr.kind === "candles") {
    const cs = (scr.candles || []).slice(-Math.floor((w - 8) / 2)); if (cs.length < 2) return;
    const lo = Math.min(...cs.map((c) => c.l)), hi = Math.max(...cs.map((c) => c.h)), yy = (v) => y + h - 2 - Math.round(((v - lo) / (hi - lo || 1)) * (h - 4));
    cs.forEach((c, i) => { ctx.fillStyle = c.c >= c.o ? PAL.green : PAL.red; ctx.fillRect(x + 1 + i * 2, yy(c.h), 1, yy(c.l) - yy(c.h) + 1); });
    if (scr.dir) { const y0 = yy(cs[cs.length - 1].c); line(ctx, x + w - 8, y0, x + w - 2, y0 - scr.dir * 3, PAL.blue); }
  }
  if (scr.kind === "fib") {
    [0.236, 0.382, 0.5, 0.618, 0.786].forEach((r, i) => { ctx.fillStyle = r === 0.618 ? PAL.gold : PAL.dim; ctx.fillRect(x + 2, y + 3 + i * 3, w - 4, 1); });
    if (scr.mark != null) { const i = [0.236, 0.382, 0.5, 0.618, 0.786].indexOf(scr.mark); if (i >= 0) ctx.fillStyle = PAL.blue, ctx.fillRect(x + w - 6, y + 2 + i * 3, 3, 3); }
  }
  if (scr.kind === "gauge") {
    const f = Math.max(0, Math.min(1, scr.frac || 0));
    box(ctx, x + 2, y + h - 6, w - 4, 4, PAL.screen2, PAL.dim);
    ctx.fillStyle = f > 0.66 ? PAL.red : f > 0.33 ? PAL.amber : PAL.green; ctx.fillRect(x + 3, y + h - 5, Math.max(1, Math.round((w - 6) * f)), 2);
    text(ctx, scr.label || "", x + 2, y + 2, scr.ok ? PAL.green : PAL.red);
  }
  if (scr.kind === "x") {
    // an X mark, drawn as two thick diagonals (not any company's logo artwork)
    for (let i = 0; i < 9; i++) { px(ctx, x + 8 + i, y + 3 + i, PAL.white); px(ctx, x + 9 + i, y + 3 + i, PAL.white); px(ctx, x + 16 - i, y + 3 + i, PAL.grey); }
    if (scr.vote) text(ctx, scr.vote > 0 ? "^" : "v", x + w - 5, y + 2, scr.vote > 0 ? PAL.green : PAL.red);
  }
}
function monitor(ctx, x, y, w, h, scr, env, glow) {
  box(ctx, x, y, w, h, PAL.mon);
  ctx.fillStyle = env.off ? "#0b0c12" : PAL.screen; ctx.fillRect(x + 2, y + 2, w - 4, h - 4);
  if (!env.off) {
    ctx.fillStyle = PAL.screen2; ctx.fillRect(x + 2, y + 2, w - 4, 1);
    screenContent(ctx, x + 2, y + 2, w - 4, h - 4, scr, env.t);
    if (glow) { ctx.fillStyle = "rgba(90,140,255,0.10)"; ctx.fillRect(x - 2, y + h, w + 4, 3); }
  }
  ctx.fillStyle = PAL.mon2; ctx.fillRect(x + 1, y + 1, w - 2, 1);
  ctx.fillStyle = PAL.mon; ctx.fillRect(x + Math.floor(w / 2) - 2, y + h, 4, 3); ctx.fillRect(x + Math.floor(w / 2) - 5, y + h + 2, 10, 2);
}
function desk(ctx, d, data, env) {
  const { x, y } = d, w = 68;
  ctx.fillStyle = PAL.shadow; ctx.fillRect(x + 2, y + 26, w, 4);
  box(ctx, x, y, w, 16, PAL.deskTop); ctx.fillStyle = PAL.deskTop2; ctx.fillRect(x + 1, y + 12, w - 2, 3);
  box(ctx, x, y + 15, w, 12, PAL.deskFront); ctx.fillStyle = PAL.deskFront2; ctx.fillRect(x + 1, y + 24, w - 2, 2);
  box(ctx, x + w - 15, y + 17, 12, 8, PAL.drawer, PAL.deskFront2); px(ctx, x + w - 9, y + 20, PAL.trim);
  // brass name plate with the job, on the left of the desk front (the worker sits right of centre)
  const tw = textWidth(d.job) + 4; box(ctx, x + 3, y + 17, tw, 8, PAL.gold, PAL.trimDark); ctx.fillStyle = "#ffe08a"; ctx.fillRect(x + 4, y + 18, tw - 2, 1); text(ctx, d.job, x + 5, y + 19, PAL.ink);
  monitor(ctx, x + 5, y - 12, 28, 18, data.screens?.[0], env, true);
  monitor(ctx, x + 35, y - 12, 28, 18, data.screens?.[1], env, true);
  // keyboard, mouse, mug
  box(ctx, x + 29, y + 8, 22, 5, "#d8d4e0", PAL.ink2); ctx.fillStyle = "#a9a4b6"; for (let i = 0; i < 5; i++) ctx.fillRect(x + 31 + i * 4, y + 10, 2, 1);
  box(ctx, x + 53, y + 8, 4, 5, "#d8d4e0", PAL.ink2);
  box(ctx, x + 58, y + 6, 5, 6, d.look.shirt, PAL.ink); px(ctx, x + 63, y + 8, PAL.ink);
  if (d.id === "news") { box(ctx, x + 3, y + 3, 10, 9, PAL.white, PAL.grey); ctx.fillStyle = PAL.grey; ctx.fillRect(x + 5, y + 5, 6, 1); ctx.fillRect(x + 5, y + 7, 4, 1); ctx.fillRect(x + 5, y + 9, 5, 1); }
  if (d.id === "grok") { box(ctx, x + 3, y + 3, 9, 9, "#1d1d24", PAL.ink); text(ctx, "X", x + 6, y + 5, PAL.white); }
}
function chair(ctx, cx, fy, color = PAL.chair, color2 = PAL.chair2) {
  box(ctx, cx - 7, fy - 9, 14, 8, color); ctx.fillStyle = color2; ctx.fillRect(cx - 5, fy - 8, 10, 2);
  ctx.fillStyle = PAL.metal; ctx.fillRect(cx - 1, fy - 1, 2, 2); ctx.fillRect(cx - 5, fy + 1, 10, 1);
  px(ctx, cx - 6, fy + 2, PAL.ink); px(ctx, cx + 5, fy + 2, PAL.ink); px(ctx, cx, fy + 2, PAL.ink);
}
function person(ctx, w, look, t) {
  const fx = Math.round(w.x), fy = Math.round(w.y), col = charColors(look);
  const seated = w.state === "work" || w.state === "idle" && false;
  ctx.fillStyle = PAL.shadow; ctx.fillRect(fx - 5, fy - 1, 10, 2);
  if (w.state === "work") {
    // seated, seen from behind: head and shoulders above a small chair back, elbows moving while typing
    const bob = Math.floor(t * 6 + w.seat.x) % 2;
    drawGrid(ctx, SPRITES.up[0], fx - 6, fy - 20, col, false, 12);
    ctx.fillStyle = PAL.ink; ctx.fillRect(fx - 8, fy - 12 + bob, 3, 4); ctx.fillRect(fx + 5, fy - 12 + (1 - bob), 3, 4);
    ctx.fillStyle = look.shirt; ctx.fillRect(fx - 7, fy - 11 + bob, 2, 2); ctx.fillRect(fx + 5, fy - 11 + (1 - bob), 2, 2);
    box(ctx, fx - 6, fy - 9, 12, 6, PAL.chair); ctx.fillStyle = PAL.chair2; ctx.fillRect(fx - 4, fy - 8, 8, 1);
    ctx.fillStyle = PAL.metal; ctx.fillRect(fx - 1, fy - 3, 2, 2); ctx.fillRect(fx - 5, fy - 1, 10, 1);
    px(ctx, fx - 5, fy, PAL.ink); px(ctx, fx + 4, fy, PAL.ink); px(ctx, fx, fy, PAL.ink);
    return;
  }
  const dir = w.dir === "left" ? "right" : w.dir, flip = w.dir === "left";
  const moving = w.state === "walk_to_chief" || w.state === "walk_back";
  const frame = moving ? Math.floor(w.step * 6) % 2 : 0;
  drawGrid(ctx, SPRITES[dir][frame], fx - 6, fy - 16 - (moving && frame ? 1 : 0), col, flip);
  if (w.carrying || w.state === "hand") {
    const hy = w.state === "hand" ? fy - 22 - Math.min(3, Math.floor(w.t * 4)) : fy - 21;
    box(ctx, fx - 3, hy, 7, 6, PAL.white, PAL.ink); ctx.fillStyle = PAL.grey; ctx.fillRect(fx - 2, hy + 2, 5, 1); ctx.fillRect(fx - 2, hy + 4, 3, 1);
  }
}
function chiefZone(ctx, env, chief) {
  rug(ctx, 286, 104, 138, 96);
  const { x, y, w } = CHIEF, cx = CHIEF.seat.x;
  // tall leather chair behind the chief
  box(ctx, cx - 10, y - 26, 20, 22, PAL.leather); ctx.fillStyle = PAL.leather2; ctx.fillRect(cx - 8, y - 24, 16, 3); ctx.fillRect(cx - 8, y - 18, 1, 12); ctx.fillRect(cx + 7, y - 18, 1, 12);
  px(ctx, cx - 5, y - 20, PAL.trim); px(ctx, cx + 4, y - 20, PAL.trim);
  // the chief (front view, seated): leans back when paused, looks down when stopped
  const col = charColors(LOOKS.chief), lean = env.office === "PAUSED" ? -1 : 0;
  drawGrid(ctx, SPRITES.down[0], cx - 6, y - 17 + lean + (env.office === "STOPPED" ? 1 : 0), col, false, 14);
  ctx.fillStyle = PAL.trim; ctx.fillRect(cx - 10, y - 26, 20, 1);
  // desk
  ctx.fillStyle = PAL.shadow; ctx.fillRect(x + 3, y + 26, w, 5);
  box(ctx, x, y, w, 16, PAL.deskTop); ctx.fillStyle = PAL.deskTop2; ctx.fillRect(x + 1, y + 12, w - 2, 3);
  box(ctx, x, y + 15, w, 12, PAL.deskFront); ctx.fillStyle = PAL.deskFront2; ctx.fillRect(x + 1, y + 24, w - 2, 2);
  ctx.fillStyle = PAL.trimDark; ctx.fillRect(x + 6, y + 17, w - 12, 1); ctx.fillRect(x + 6, y + 23, w - 12, 1);
  const tw = textWidth("CHIEF") + 6; box(ctx, x + w / 2 - tw / 2, y + 18, tw, 7, PAL.gold, PAL.trimDark); text(ctx, "CHIEF", x + w / 2 - tw / 2 + 3, y + 19, PAL.ink);
  // laptop (back side towards us, crystal dot), lamp, phone, the pile of notes the desks really delivered
  box(ctx, cx - 9, y + 1, 18, 9, "#b9b4c4", PAL.ink2); px(ctx, cx, y + 5, PAL.rug2); px(ctx, cx, y + 4, PAL.rugHi);
  box(ctx, x + 8, y + 3, 10, 7, "#2a2530", PAL.ink); ctx.fillStyle = PAL.dim; ctx.fillRect(x + 10, y + 5, 6, 1); ctx.fillRect(x + 10, y + 7, 3, 1);
  const lit = !env.off;
  if (lit) { ctx.fillStyle = "rgba(255,210,120,0.16)"; ctx.fillRect(x + w - 28, y - 10, 26, 22); ctx.fillStyle = "rgba(255,210,120,0.10)"; ctx.fillRect(x + w - 32, y - 14, 34, 30); }
  box(ctx, x + w - 20, y - 4, 10, 5, lit ? PAL.gold : PAL.trimDark); ctx.fillStyle = PAL.metal; ctx.fillRect(x + w - 16, y + 1, 2, 7); ctx.fillRect(x + w - 19, y + 8, 8, 2);
  // the chief's hands on the desk; holding a note up while he reads one
  if (chief.reading > 0) { box(ctx, cx - 5, y - 6, 10, 8, PAL.white, PAL.ink); ctx.fillStyle = PAL.grey; ctx.fillRect(cx - 3, y - 4, 6, 1); ctx.fillRect(cx - 3, y - 2, 4, 1); }
  ctx.fillStyle = LOOKS.chief.skin; ctx.fillRect(cx - 8, y + 1, 3, 2); ctx.fillRect(cx + 5, y + 1, 3, 2);
  const n = Math.min(8, chief.notes);
  for (let i = 0; i < n; i++) box(ctx, x + 26 + (i % 2), y + 9 - i, 9, 4, i % 2 ? PAL.white : "#f3e9d0", PAL.grey);
  // decision lamp: green long / red short / amber stand aside
  const dc = env.office === "STOPPED" ? PAL.dim : chief.side === "buy" ? PAL.green : chief.side === "sell" ? PAL.red : PAL.amber;
  box(ctx, x + w - 8, y + 9, 5, 5, dc, PAL.ink);
}
function serverRack(ctx, x, y, env) {
  box(ctx, x, y, 22, 52, PAL.metal); ctx.fillStyle = PAL.metal2; ctx.fillRect(x + 1, y + 1, 20, 3);
  for (let i = 0; i < 7; i++) {
    const yy = y + 6 + i * 6; box(ctx, x + 2, yy, 18, 5, "#262a35", PAL.ink);
    const act = env.activity[i % env.activity.length] || 0, on = !env.off && ((env.t * 8 + i * 3) % 7 < 3.5 + act * 3);
    px(ctx, x + 4, yy + 2, on ? PAL.green : "#1c3a26"); px(ctx, x + 6, yy + 2, !env.off && act > 0.5 ? PAL.amber : "#3d2c12");
    ctx.fillStyle = "#3b4150"; ctx.fillRect(x + 9, yy + 2, 9, 1);
  }
  ctx.fillStyle = PAL.shadow; ctx.fillRect(x + 2, y + 52, 22, 3);
}
function lounge(ctx, env) {
  rug(ctx, 92, 210, 112, 38);
  // couch (seen from above-front), coffee table, two armchairs-free plants
  box(ctx, 104, 232, 64, 14, PAL.couch3); box(ctx, 104, 220, 64, 14, PAL.couch);
  ctx.fillStyle = PAL.couch2; ctx.fillRect(106, 222, 60, 2); for (const cx of [124, 146]) { ctx.fillStyle = PAL.couch3; ctx.fillRect(cx, 222, 1, 10); }
  box(ctx, 100, 222, 7, 20, PAL.couch2); box(ctx, 165, 222, 7, 20, PAL.couch2);
  box(ctx, 120, 210, 32, 8, "#7a5a8e", PAL.ink); ctx.fillStyle = "#9a7aae"; ctx.fillRect(121, 211, 30, 1);
  box(ctx, 128, 211, 5, 4, PAL.white, PAL.grey); box(ctx, 139, 212, 8, 3, PAL.gold, PAL.trimDark);
  plant(ctx, 80, 216, Math.round(Math.sin(env.t * 0.7 + 1) * 0.6)); plant(ctx, 178, 218, 0);
  // coffee counter with a steaming machine
  box(ctx, 4, 210, 40, 14, PAL.deskTop); box(ctx, 4, 223, 40, 25, PAL.deskFront); ctx.fillStyle = PAL.deskFront2; ctx.fillRect(5, 244, 38, 2);
  box(ctx, 9, 199, 13, 14, PAL.metal2); ctx.fillStyle = PAL.ink; ctx.fillRect(12, 204, 7, 4); px(ctx, 19, 202, PAL.red);
  box(ctx, 13, 209, 5, 4, PAL.white, PAL.ink2);
  if (!env.off) for (let i = 0; i < 3; i++) { const sy = 196 - ((env.t * 6 + i * 4) % 10); px(ctx, 15 + Math.round(Math.sin(env.t * 3 + i) * 1), Math.round(sy), "rgba(255,255,255,0.55)"); }
  box(ctx, 28, 204, 10, 8, "#e9e2d0", PAL.ink); ctx.fillStyle = PAL.red; ctx.fillRect(30, 206, 6, 2);
  // water cooler near the chief
  box(ctx, 300, 216, 12, 24, "#d8dbe6", PAL.ink); box(ctx, 301, 204, 10, 13, "#7ec3ee", PAL.ink); ctx.fillStyle = "#b8e2fa"; ctx.fillRect(303, 206, 2, 9); plant(ctx, 318, 222, 0); plant(ctx, 236, 220, 0);
}

// ---------- the wall screen: selected market, candles, the ONE blue prediction line ----------
function wallScreen(ctx, wl, env) {
  const x = 116, y = 3, w = 188, h = 54;
  ctx.fillStyle = PAL.shadow; ctx.fillRect(x + 2, y + h, w, 3);
  box(ctx, x, y, w, h, "#1c1824"); box(ctx, x + 2, y + 2, w - 4, h - 4, env.off ? "#08090d" : "#0c0f1a", "#2b2636");
  if (env.off) { text(ctx, "STOPPED", x + w / 2 - textWidth("STOPPED") / 2, y + h / 2 - 2, PAL.dim); return; }
  const ix = x + 4, iy = y + 4, iw = w - 8;
  text(ctx, wl.title || "", ix + 1, iy + 1, PAL.white);
  if (wl.price) { const s = wl.price; text(ctx, s, ix + iw - textWidth(s) - 1, iy + 1, wl.chg >= 0 ? PAL.green : PAL.red); }
  if (wl.sub) text(ctx, wl.sub, ix + 1, iy + 8, PAL.grey);
  const cy = iy + 15, ch = h - 4 - 15 - 3, cs = (wl.candles || []).slice(-34), pts = (wl.pred && wl.pred.points) || [];
  if (cs.length < 2) { text(ctx, wl.note || "LOADING", ix + 2, cy + ch / 2 - 2, PAL.dim); return; }
  let lo = Math.min(...cs.map((c) => c.l), ...pts.map((p) => p.price)), hi = Math.max(...cs.map((c) => c.h), ...pts.map((p) => p.price));
  if (wl.pred && wl.pred.target) { lo = Math.min(lo, wl.pred.target.price); hi = Math.max(hi, wl.pred.target.price); }
  const pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad;
  const yy = (v) => cy + ch - 1 - Math.round(((v - lo) / (hi - lo)) * (ch - 1));
  // grid
  ctx.fillStyle = "#161b2b"; for (let k = 1; k < 4; k++) ctx.fillRect(ix, cy + Math.round((ch * k) / 4), iw, 1);
  const pitch = 4;
  cs.forEach((c, i) => {
    const cx = ix + 1 + i * pitch, up = c.c >= c.o; ctx.fillStyle = up ? PAL.green : PAL.red;
    ctx.fillRect(cx + 1, yy(c.h), 1, yy(c.l) - yy(c.h) + 1);
    const a = yy(Math.max(c.o, c.c)), b = yy(Math.min(c.o, c.c)); ctx.fillRect(cx, a, 3, Math.max(1, b - a + 1));
  });
  const lastX = ix + 1 + (cs.length - 1) * pitch + 1, lastY = yy(cs[cs.length - 1].c);
  ctx.fillStyle = "rgba(255,255,255,0.18)"; ctx.fillRect(ix, lastY, iw, 1);
  if (wl.pred && wl.pred.target) { const ty = yy(wl.pred.target.price); ctx.fillStyle = PAL.gold; for (let xx = lastX + 2; xx < ix + iw; xx += 3) ctx.fillRect(xx, ty, 2, 1); }
  if (pts.length) {
    const step = Math.max(2, Math.floor((ix + iw - lastX - 4) / pts.length));
    let px0 = lastX, py0 = lastY;
    pts.forEach((p, i) => { const nx = lastX + (i + 1) * step, ny = yy(p.price); line(ctx, px0, py0, nx, ny, PAL.blue); line(ctx, px0, py0 + 1, nx, ny + 1, "#1d5fa8"); px0 = nx; py0 = ny; });
    const blink = (env.t * 2) % 2 < 1.4; if (blink) { ctx.fillStyle = PAL.blue; ctx.fillRect(px0 - 1, py0 - 1, 3, 3); px(ctx, px0, py0, PAL.white); }
  }
  ctx.fillStyle = "rgba(255,255,255,0.04)"; ctx.fillRect(x + 2, y + 2, w - 4, 6);
}

// ---------- frame ----------
export function render(ctx, S) {
  const env = { t: S.t, off: S.office === "STOPPED", office: S.office, athensH: S.athensH, athensM: S.athensM, activity: S.activity || [0] };
  ctx.imageSmoothingEnabled = false;
  floor(ctx); wall(ctx, env); wallScreen(ctx, S.wall || {}, env);
  serverRack(ctx, 406, 192, env);
  plant(ctx, 4, 64, 0); plant(ctx, 270, 62, Math.round(Math.sin(env.t * 0.9) * 0.6));
  chiefZone(ctx, env, S.chief || { notes: 0 });
  lounge(ctx, env);
  const L = S.layout;
  // draw desks then people in feet order so the closest overlaps the farthest
  const items = [];
  for (const d of L) items.push({ y: d.y + 26, f: () => desk(ctx, d, S.desks[d.id] || {}, env) });
  for (const w of S.workers) { const d = L.find((x) => x.id === w.id); items.push({ y: w.y + (w.state === "work" ? 0.5 : 0), f: () => person(ctx, w, d.look, S.t) }); }
  items.sort((a, b) => a.y - b.y).forEach((it) => it.f());
  if (env.off) { ctx.fillStyle = "rgba(18,10,30,0.38)"; ctx.fillRect(0, 0, W, H); }
}
