// The office renderer. The room is Alex's v2 office (art/v2/office.png, 768x512, his ChatGPT picture); everything that
// moves or carries a number is drawn on top of it from live data: the wall chart, the desk monitors, the workers'
// typing and walking (walk cycles cut from his v2 sheet), the CHIEF (Alex) at his desk or away, his smoke breaks,
// candles, server lights. Drawing is in office units (384x256); the caller scales the context (1 unit = 2 art px).
import { W, H, CHIEF, WALL, TICKER, STATUS, DESKS, layout } from "./scene.js";
import { text, line, px } from "./art.js";
export { W, H, layout };

const C = { screen: "#090c17", grid: "#161a2e", up: "#3ee07a", dn: "#ff4d5e", blue: "#2f9bff", blue2: "#1a5fb0", white: "#e8e6ff", grey: "#8b88b8",
  gold: "#ffc94a", amber: "#ffa63d", ink: "#0d0b16", ticker: "#050402", status: "#070a07" };

let BG = null, WALK = null, META = null, PL = null, PLM = null, PEOPLE = null, PM = null;
export const WALL_LABELS = []; // text on the wall screen, drawn as crisp HTML over the pixels by main.js
export const img = (src) => new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = () => rej(new Error(`art ${src}`)); i.src = src; });
export async function loadArt(base = "art/v2/") {
  [BG, WALK, META, PL, PLM] = await Promise.all([img(`${base}office.png`), img(`${base}walkers.png`), fetch(`${base}walkers.json`).then((r) => r.json()),
    img(`${base}plates.png`), fetch(`${base}plates.json`).then((r) => r.json())]);
}
export function usePeople(atlas, meta) { PEOPLE = atlas; PM = meta; }
// An empty seat as a pure function (kept for the plates' tests and any seat without a baked plate): every row of the
// patch blends the pixels just left and right of it (desk rim, desk top, panel), so the painted worker disappears.
export function inpaintRows(px, W0, x, y, w, h) {
  const out = new Uint8ClampedArray(w * h * 4);
  for (let r = 0; r < h; r++) {
    const L = ((y + r) * W0 + (x - 1)) * 4, R = ((y + r) * W0 + (x + w)) * 4;
    for (let c = 0; c < w; c++) { const t = (c + 1) / (w + 1), o = (r * w + c) * 4; for (let k = 0; k < 3; k++) out[o + k] = Math.round(px[L + k] * (1 - t) + px[R + k] * t); out[o + 3] = 255; }
  }
  return out;
}
function plate(ctx, id) { const p = PLM && PLM[id]; if (p && PL) ctx.drawImage(PL, p.sx, 0, p.w, p.h, p.x, p.y, p.w / 2, p.h / 2); }

function lineChart(ctx, x, y, w, h, series, color) {
  const s = (series || []).slice(-w); if (s.length < 2) { px(ctx, x + 1, y + h - 2, C.grey); return; }
  let lo = Math.min(...s), hi = Math.max(...s); if (hi - lo < 1e-12) { hi += 1; lo -= 1; }
  const yy = (v) => y + h - 1 - Math.round(((v - lo) / (hi - lo)) * (h - 1));
  const col = color || (s[s.length - 1] >= s[0] ? C.up : C.dn);
  let prev = yy(s[0]); const off = w - s.length;
  ctx.fillStyle = col;
  for (let i = 1; i < s.length; i++) { const v = yy(s[i]); const a = Math.min(prev, v), b = Math.max(prev, v); ctx.fillRect(x + off + i, a, 1, b - a + 1); prev = v; }
}
// A desk monitor is an angled quad: fill it (covering the painted fake chart), then draw in its own little grid
// (2 px per unit, so the lines are as fine as the art) mapped onto the quad.
export function quadBox(q) { const xs = q.map((p) => p[0]), ys = q.map((p) => p[1]); return { x: Math.min(...xs), y: Math.min(...ys), w: Math.max(...xs) - Math.min(...xs), h: Math.max(...ys) - Math.min(...ys) }; }
function monitor(ctx, q, scr, env) {
  if (!q) return;
  const [tl, tr, br, bl] = q;
  ctx.fillStyle = env.off ? "#050508" : C.screen;
  ctx.beginPath(); ctx.moveTo(...tl); ctx.lineTo(...tr); ctx.lineTo(...br); ctx.lineTo(...bl); ctx.closePath(); ctx.fill();
  if (env.off || !scr) return;
  const w = Math.max(4, Math.round((tr[0] - tl[0]) * 2)), h = Math.max(4, Math.round((bl[1] - tl[1]) * 2));
  ctx.save(); ctx.transform((tr[0] - tl[0]) / w, (tr[1] - tl[1]) / w, (bl[0] - tl[0]) / h, (bl[1] - tl[1]) / h, tl[0], tl[1]);
  const x = 1, y = 1, ww = w - 2, hh = h - 2;
  if (scr.kind === "line") lineChart(ctx, x, y + 1, ww, hh - 2, scr.series, scr.color);
  if (scr.kind === "bars") {
    const b = (scr.bars || []).slice(0, ww); const mx = Math.max(1, ...b.map((e) => e.usd));
    b.forEach((e, i) => { const k = Math.max(1, Math.round((e.usd / mx) * (hh - 1))); ctx.fillStyle = e.side === "buy" ? C.up : C.dn; ctx.fillRect(x + ww - 1 - i, y + hh - k, 1, k); });
  }
  if (scr.kind === "text") (scr.rows || []).slice(0, Math.ceil(hh / 3)).forEach((len, i) => { ctx.fillStyle = i === 0 ? C.gold : C.grey; ctx.fillRect(x + 1, y + 1 + i * 3, Math.max(2, Math.min(ww - 2, len * 2)), 1); });
  if (scr.kind === "candles") {
    const cs = (scr.candles || []).slice(-Math.floor(ww / 2)); if (cs.length >= 2) {
      const lo = Math.min(...cs.map((c) => c.l)), hi = Math.max(...cs.map((c) => c.h)), yy = (v) => y + hh - 1 - Math.round(((v - lo) / (hi - lo || 1)) * (hh - 1));
      cs.forEach((c, i) => { ctx.fillStyle = c.c >= c.o ? C.up : C.dn; ctx.fillRect(x + ww - (cs.length - i) * 2, yy(c.h), 1, yy(c.l) - yy(c.h) + 1); });
    }
  }
  if (scr.kind === "fib") [0.236, 0.382, 0.5, 0.618, 0.786].forEach((r0, i) => { ctx.fillStyle = r0 === scr.mark ? C.blue : r0 === 0.618 ? C.gold : "#2c2a5a"; ctx.fillRect(x + 1, y + 1 + i * Math.max(2, Math.floor((hh - 1) / 5)), ww - 2, 1); });
  if (scr.kind === "gauge") {
    const f = Math.max(0, Math.min(1, scr.frac || 0)); ctx.fillStyle = "#2c2a5a"; ctx.fillRect(x + 1, y + hh - 3, ww - 2, 2);
    ctx.fillStyle = f > 0.66 ? C.dn : f > 0.33 ? C.amber : C.up; ctx.fillRect(x + 1, y + hh - 3, Math.max(1, Math.round((ww - 2) * f)), 2);
    text(ctx, scr.ok ? "OK" : "NO", x + 2, y + 2, scr.ok ? C.up : C.dn, 2);
  }
  ctx.restore();
}

// The wall screen: the selected market's live 5-minute candles and the ONE blue prediction line, price labels at right.
function wall(ctx, wl, env) {
  const { x, y, w, h } = WALL, k = 4; // corners stay as painted (ornaments)
  ctx.fillStyle = env.off ? "#050508" : C.screen;
  ctx.beginPath(); ctx.moveTo(x + k, y); ctx.lineTo(x + w - k, y); ctx.lineTo(x + w, y + k); ctx.lineTo(x + w, y + h - k); ctx.lineTo(x + w - k, y + h); ctx.lineTo(x + k, y + h); ctx.lineTo(x, y + h - k); ctx.lineTo(x, y + k); ctx.closePath(); ctx.fill();
  WALL_LABELS.length = 0;
  if (env.off) { WALL_LABELS.push({ cls: "title", x: x + 5, y: y + 2, t: "STOPPED" }); return; }
  WALL_LABELS.push({ cls: "title", x: x + 5, y: y + 1.5, t: `${wl.title || ""}${wl.sub ? "  ·  " + wl.sub : ""}` });
  const cx = x + 4, cy = y + 9, cw = w - 32, ch = h - 12, labX = x + w - 27;
  const cs = (wl.candles || []).slice(-Math.floor((cw - 30) / 3)), pts = (wl.pred && wl.pred.points) || [];
  for (let i = 0; i < 4; i++) { ctx.fillStyle = C.grid; ctx.fillRect(cx, cy + Math.round((ch * (i + 0.5)) / 4), cw, 1); }
  if (cs.length < 2) { WALL_LABELS.push({ cls: "price", x: cx + 4, y: cy + ch / 2 - 3, t: wl.note || "LOADING" }); return; }
  let lo = Math.min(...cs.map((c) => c.l), ...pts.map((p) => p.price)), hi = Math.max(...cs.map((c) => c.h), ...pts.map((p) => p.price));
  if (wl.pred && wl.pred.target && wl.pred.direction) { lo = Math.min(lo, wl.pred.target.price); hi = Math.max(hi, wl.pred.target.price); }
  const pad = (hi - lo) * 0.08 || 1; lo -= pad; hi += pad;
  const yy = (v) => cy + ch - 1 - Math.round(((v - lo) / (hi - lo)) * (ch - 1));
  cs.forEach((c, i) => {
    const xx = cx + i * 3, up = c.c >= c.o; ctx.fillStyle = up ? C.up : C.dn;
    ctx.fillRect(xx + 1, yy(c.h), 0.5, yy(c.l) - yy(c.h) + 1);
    const a = yy(Math.max(c.o, c.c)), b = yy(Math.min(c.o, c.c)); ctx.fillRect(xx, a, 2, Math.max(1, b - a + 1));
  });
  const lastX = cx + (cs.length - 1) * 3 + 1, lastY = yy(cs[cs.length - 1].c);
  if (wl.pred && wl.pred.target && wl.pred.direction) { const ty = yy(wl.pred.target.price); ctx.fillStyle = C.gold; for (let xx = lastX + 3; xx < cx + cw; xx += 3) ctx.fillRect(xx, ty, 2, 0.5); }
  if (pts.length) {
    const step = Math.max(1, Math.floor((cx + cw - lastX - 3) / pts.length));
    let x0 = lastX, y0 = lastY;
    for (let i = 0; i < pts.length; i++) { const nx = lastX + (i + 1) * step, ny = yy(pts[i].price); line(ctx, x0, y0 + 1, nx, ny + 1, C.blue2); line(ctx, x0, y0, nx, ny, C.blue); x0 = nx; y0 = ny; }
    const glow = (env.t * 2) % 2 < 1.3;
    ctx.fillStyle = glow ? "rgba(47,155,255,0.45)" : "rgba(47,155,255,0.2)"; ctx.fillRect(x0 - 2, y0 - 2, 5, 5); ctx.fillStyle = C.white; ctx.fillRect(x0 - 1, y0 - 1, 2, 2);
  }
  const lastLy = wl.last ? Math.max(cy, Math.min(cy + ch - 6, yy(wl.last) - 3)) : -99;
  for (let i = 0; i < 4; i++) { const v = hi - ((hi - lo) * (i + 0.5)) / 4, ly = yy(v) - 3; if (Math.abs(ly - lastLy) > 5) WALL_LABELS.push({ cls: "price", x: labX, y: ly, t: fmtShort(v) }); }
  if (wl.last) { ctx.fillStyle = wl.chg >= 0 ? "#167a45" : "#8a1f2b"; ctx.fillRect(labX - 2, lastLy, 26, 6); WALL_LABELS.push({ cls: "last", x: labX - 1, y: lastLy, t: fmtShort(wl.last) }); }
}
const fmtShort = (v) => (v >= 1000 ? Math.round(v).toLocaleString("en-US") : v >= 10 ? v.toFixed(2) : v.toFixed(4));

function walker(ctx, row, w) {
  if (!WALK || !META) return;
  const [cw, ch] = META.cell, di = { up: 0, down: 1, left: 2, right: 3 }[w.dir] ?? 1;
  const moving = w.state === "walk_to_chief" || w.state === "walk_back";
  const f = moving ? [0, 1, 2, 1][Math.floor(w.step * 7) % 4] : 1;
  const fx = Math.round(w.x * 2) / 2, fy = Math.round(w.y * 2) / 2;
  ctx.fillStyle = "rgba(6,4,10,0.4)"; ctx.fillRect(fx - 5, fy - 1, 10, 2);
  ctx.drawImage(WALK, (di * 3 + f) * cw, row * ch, cw, ch, fx - cw / 4, fy - ch / 2, cw / 2, ch / 2);
  if (w.carrying || w.state === "hand") { const hy = fy - ch / 2 - (w.state === "hand" ? 3 : 0); ctx.fillStyle = C.ink; ctx.fillRect(fx - 3, hy - 1, 7, 6); ctx.fillStyle = "#fffbea"; ctx.fillRect(fx - 2, hy, 5, 4); ctx.fillStyle = C.grey; ctx.fillRect(fx - 1, hy + 1, 3, 1); }
}
// a little RPG emote above a head: "…" while speaking, "!" with a new fact
export function emote(ctx, x, y, kind, t) {
  const bob = Math.floor(t * 3) % 2;
  ctx.fillStyle = C.ink; ctx.fillRect(x - 5, y - 8 - bob, 11, 8);
  ctx.fillStyle = "#fffbea"; ctx.fillRect(x - 4, y - 7 - bob, 9, 6);
  ctx.fillStyle = C.ink; ctx.fillRect(x - 1, y - bob, 2, 1);
  if (kind === "!") { ctx.fillStyle = C.dn; ctx.fillRect(x, y - 6 - bob, 1, 3); ctx.fillRect(x, y - 2 - bob, 1, 1); }
  else { ctx.fillStyle = C.ink; for (let i = 0; i < 3; i++) if (Math.floor(t * 4) % 4 > i) ctx.fillRect(x - 3 + i * 3, y - 4 - bob, 1, 1); }
}
// candle flames (soft glow that breathes) and server lights that blink with the feeds' traffic
const FLAMES = [[68.5, 65.5], [75, 61.5], [81.5, 65.5], [311, 65.5], [317.5, 61], [324, 65.5], [31, 10], [88, 12], [295, 12], [352, 10], [4.5, 130], [9.5, 127], [13.5, 130]];
export function flames(ctx, list, t, off) {
  if (off) return;
  ctx.save(); ctx.globalCompositeOperation = "lighter";
  list.forEach(([fx, fy], i) => {
    const r = 0.55 + 0.45 * Math.sin(t * (7 + (i % 3)) + i * 1.7) * Math.sin(t * 3.1 + i);
    ctx.fillStyle = `rgba(255,170,60,${0.10 + 0.10 * r})`; ctx.beginPath(); ctx.arc(fx, fy, 4 + r * 1.5, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = `rgba(255,230,150,${0.25 + 0.3 * r})`; ctx.fillRect(fx - 0.5, fy - 1 - r * 0.5, 1, 1.5);
  });
  ctx.restore();
}
const LEDS = []; for (let i = 0; i < 18; i++) LEDS.push([347 + (i % 3) * 13 + ((i * 7) % 5) * 0.5, 84 + Math.floor(i / 3) * 12 + (i % 3) * 5]);
function life(ctx, env) {
  flames(ctx, FLAMES, env.t, env.off);
  LEDS.forEach(([lx, ly], i) => { const act = env.activity[i % env.activity.length] || 0; if (!env.off && Math.sin(env.t * (3 + (i % 5)) + i) > 0.55 - act) { ctx.fillStyle = i % 3 ? "#4be3ff" : C.up; ctx.fillRect(lx, ly, 1.5, 0.5); } });
}
// rising smoke: a puff from the chief's mouth while he exhales, and the cigarette's thin line in the ashtray
export function smoke(ctx, x, y, t, n = 6, strength = 1) {
  for (let i = 0; i < n; i++) {
    const age = (t * 0.6 + i / n) % 1, a = (1 - age) * 0.45 * strength;
    const sx = x + Math.sin(t * 1.3 + i * 2.1 + age * 5) * (1 + age * 3), sy = y - age * 16;
    ctx.fillStyle = `rgba(205,200,215,${a})`; const r = 0.6 + age * 2.4; ctx.fillRect(sx - r / 2, sy - r / 2, r, r);
  }
}
// ALEX at his desk: the painted CHIEF is him. Away -> the empty tufted chair. Smoke break -> his smoking frames
// (cut from his own sheet at the CHIEF's size) behind the laptop, with smoke rising from the mouth.
function chief(ctx, S, env) {
  const c = S.chief || {};
  if (c.present === false) { plate(ctx, "chief"); return; }
  if (c.smoke >= 0 && PEOPLE && PM) {
    const f = PM[`smoke.${c.smoke}`]; if (f) {
      plate(ctx, "chief");
      const [sx, sy, sw, sh, ax] = f, hx = CHIEF.head[0] + CHIEF.head[2] / 2;
      ctx.drawImage(PEOPLE, sx, sy, sw, sh, hx - ax / 2, CHIEF.head[1] - 1.5, sw / 2, sh / 2);
      const [lx, ly, lw, lh] = CHIEF.laptop; if (BG) ctx.drawImage(BG, lx * 2, ly * 2, lw * 2, lh * 2, lx, ly, lw, lh);
      if (c.smoke === 2) smoke(ctx, hx + 4, CHIEF.head[1] + 6, env.t, 8, 1.2);
    }
  }
  if (c.reading > 0) { const [hx, hy] = CHIEF.head, py = hy + 12; ctx.fillStyle = C.ink; ctx.fillRect(hx + 1, py, 9, 7); ctx.fillStyle = "#fffbea"; ctx.fillRect(hx + 2, py + 1, 7, 5); ctx.fillStyle = C.grey; ctx.fillRect(hx + 3, py + 2, 5, 0.5); ctx.fillRect(hx + 3, py + 4, 3, 0.5); }
}

// draw(…) for extra people standing in the office (Alex or Perla walking in): main.js passes a callback
export function render(ctx, S) {
  const env = { t: S.t, off: S.office === "STOPPED", activity: S.activity || [0] };
  ctx.imageSmoothingEnabled = false;
  if (BG) ctx.drawImage(BG, 0, 0, W, H); else { ctx.fillStyle = "#121014"; ctx.fillRect(0, 0, W, H); }
  ctx.fillStyle = C.ticker; ctx.fillRect(TICKER.x, TICKER.y, TICKER.w, TICKER.h);
  ctx.fillStyle = C.status; ctx.fillRect(STATUS.x, STATUS.y, STATUS.w, STATUS.h);
  wall(ctx, S.wall || {}, env);
  life(ctx, env);
  smoke(ctx, CHIEF.ashtray[0], CHIEF.ashtray[1], env.t * 0.7, 4, 0.5);
  const L = S.layout;
  L.forEach((d, i) => {
    const data = S.desks[d.id] || {};
    d.mons.forEach((m, k) => monitor(ctx, m, data.screens?.[k], env));
    const w = S.workers[i];
    if (w.state === "work" && BG) {
      const [hx, hy, hw, hh] = d.head, nod = Math.floor(S.t * 2.2 + i * 0.37) % 2;
      if (nod) ctx.drawImage(BG, hx * 2, hy * 2, hw * 2, hh * 2, hx, hy - 0.5, hw, hh);
    } else if (w.state !== "idle") plate(ctx, d.id);
  });
  chief(ctx, S, env);
  const side = S.chief?.side; ctx.fillStyle = env.off ? "#444" : side === "buy" ? C.up : side === "sell" ? C.dn : C.amber; ctx.fillRect(CHIEF.led[0], CHIEF.led[1], 1, 1);
  const away = S.workers.map((w, i) => ({ w, i })).filter(({ w }) => w.state !== "work" && w.state !== "idle").sort((a, b) => a.w.y - b.w.y);
  const extra = (S.people || []).slice().sort((a, b) => a.y - b.y);
  for (const { w, i } of away) walker(ctx, META ? META.rows.indexOf(L[i].id) : 0, w);
  if (S.drawPeople) S.drawPeople(ctx, extra);
  L.forEach((d, i) => {
    const w = S.workers[i], seated = w.state === "work" || w.state === "idle"; const [hx, hy, hw] = d.head;
    const cx = seated ? hx + Math.floor(hw / 2) : Math.round(w.x), cy = seated ? hy : Math.round(w.y) - 28;
    if (S.speaker === d.id) emote(ctx, cx, cy - (seated ? 0 : 6), "…", S.t);
  });
  if (S.speaker === "chief" && S.chief?.present !== false) emote(ctx, CHIEF.head[0] + 9, CHIEF.head[1] - 1, "…", S.t);
  if (env.off) { ctx.fillStyle = "rgba(8,4,22,0.55)"; ctx.fillRect(0, 0, W, H); }
}
