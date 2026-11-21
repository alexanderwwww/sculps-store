// The office renderer. The room is Alex's approved picture (art/office-bg.png, snapped to its pixel grid); everything
// that moves or carries a number is drawn on top of it from live data: the wall chart, the desk monitors, the workers'
// typing and walking (walk cycles cut from his approved sprite sheet), torches, server lights.
import { W, H, CHIEF, WALL, TICKER, STATUS, DESKS, layout } from "./scene.js";
import { text, textWidth, line, px } from "./art.js";
export { W, H, layout };

const C = { screen: "#0a0a1f", grid: "#17163a", up: "#3ee07a", dn: "#ff4d5e", blue: "#2f9bff", blue2: "#1a5fb0", white: "#e8e6ff", grey: "#8b88b8",
  gold: "#ffc94a", amber: "#ffa63d", chair: "#24212f", chair2: "#3a3550", chairHi: "#5a5478", ink: "#0d0b16", ticker: "#081c1c", status: "#120e2a" };

let BG = null, WALK = null, META = null;
export const WALL_LABELS = []; // text on the wall screen, drawn as crisp HTML over the pixels by main.js
const img = (src) => new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = () => rej(new Error(`art ${src}`)); i.src = src; });
export async function loadArt(base = "art/") {
  [BG, WALK, META] = await Promise.all([img(`${base}office-bg.png`), img(`${base}walkers.png`), fetch(`${base}walkers.json`).then((r) => r.json())]);
  makePlates();
}
// Clean plates: what each seat looks like with nobody in it. Every row of the worker's patch is filled by blending the
// pixels just left and right of it (the desk edge, the desk top, the floor), so the painted worker disappears.
const PLATES = {};
export function inpaintRows(px, W0, x, y, w, h) {
  const out = new Uint8ClampedArray(w * h * 4);
  for (let r = 0; r < h; r++) {
    const L = ((y + r) * W0 + (x - 1)) * 4, R = ((y + r) * W0 + (x + w)) * 4;
    for (let c = 0; c < w; c++) { const t = (c + 1) / (w + 1), o = (r * w + c) * 4; for (let k = 0; k < 3; k++) out[o + k] = Math.round(px[L + k] * (1 - t) + px[R + k] * t); out[o + 3] = 255; }
  }
  return out;
}
function makePlates() {
  if (typeof document === "undefined" || !BG) return;
  const cv = document.createElement("canvas"); cv.width = W; cv.height = H; const c2 = cv.getContext("2d"); c2.drawImage(BG, 0, 0);
  const px0 = c2.getImageData(0, 0, W, H).data;
  for (const d of DESKS) { const [x, y, w, h] = d.head; const p = document.createElement("canvas"); p.width = w; p.height = h; p.getContext("2d").putImageData(new ImageData(inpaintRows(px0, W, x, y, w, h), w, h), 0, 0); PLATES[d.id] = p; }
}

function lineChart(ctx, x, y, w, h, series, color) {
  const s = (series || []).slice(-w); if (s.length < 2) { px(ctx, x + 1, y + h - 2, C.grey); return; }
  let lo = Math.min(...s), hi = Math.max(...s); if (hi - lo < 1e-12) { hi += 1; lo -= 1; }
  const yy = (v) => y + h - 1 - Math.round(((v - lo) / (hi - lo)) * (h - 1));
  const col = color || (s[s.length - 1] >= s[0] ? C.up : C.dn);
  let prev = yy(s[0]); const off = w - s.length;
  ctx.fillStyle = col;
  for (let i = 1; i < s.length; i++) { const v = yy(s[i]); const a = Math.min(prev, v), b = Math.max(prev, v); ctx.fillRect(x + off + i, a, 1, b - a + 1); prev = v; }
}
function monitor(ctx, r, scr, env) {
  if (!r) return;
  const [x, y, w, h] = r;
  ctx.fillStyle = env.off ? "#050508" : C.screen; ctx.fillRect(x, y, w, h);
  if (env.off || !scr) return;
  if (scr.kind === "line") lineChart(ctx, x, y + 1, w, h - 2, scr.series, scr.color);
  if (scr.kind === "bars") {
    const b = (scr.bars || []).slice(0, w); const mx = Math.max(1, ...b.map((e) => e.usd));
    b.forEach((e, i) => { const hh = Math.max(1, Math.round((e.usd / mx) * (h - 1))); ctx.fillStyle = e.side === "buy" ? C.up : C.dn; ctx.fillRect(x + w - 1 - i, y + h - hh, 1, hh); });
  }
  if (scr.kind === "text") (scr.rows || []).slice(0, Math.ceil(h / 2)).forEach((len, i) => { ctx.fillStyle = i === 0 ? C.gold : C.grey; ctx.fillRect(x + 1, y + 1 + i * 2, Math.max(2, Math.min(w - 2, len)), 1); });
  if (scr.kind === "candles") {
    const cs = (scr.candles || []).slice(-w); if (cs.length < 2) return;
    const lo = Math.min(...cs.map((c) => c.l)), hi = Math.max(...cs.map((c) => c.h)), yy = (v) => y + h - 1 - Math.round(((v - lo) / (hi - lo || 1)) * (h - 1));
    cs.forEach((c, i) => { ctx.fillStyle = c.c >= c.o ? C.up : C.dn; ctx.fillRect(x + w - cs.length + i, yy(c.h), 1, yy(c.l) - yy(c.h) + 1); });
  }
  if (scr.kind === "fib") [0.236, 0.382, 0.5, 0.618, 0.786].forEach((r0, i) => { ctx.fillStyle = r0 === scr.mark ? C.blue : r0 === 0.618 ? C.gold : "#2c2a5a"; ctx.fillRect(x + 1, y + 1 + i * Math.max(1, Math.floor((h - 1) / 5)), w - 2, 1); });
  if (scr.kind === "gauge") {
    const f = Math.max(0, Math.min(1, scr.frac || 0)); ctx.fillStyle = "#2c2a5a"; ctx.fillRect(x + 1, y + h - 2, w - 2, 1);
    ctx.fillStyle = f > 0.66 ? C.dn : f > 0.33 ? C.amber : C.up; ctx.fillRect(x + 1, y + h - 2, Math.max(1, Math.round((w - 2) * f)), 1);
    text(ctx, scr.ok ? "OK" : "NO", x + 1, y, scr.ok ? C.up : C.dn);
  }
}

// The wall screen: the selected market's live 5-minute candles and the ONE blue prediction line, price labels at right.
function wall(ctx, wl, env) {
  const { x, y, w, h } = WALL;
  ctx.fillStyle = env.off ? "#050508" : C.screen; ctx.fillRect(x, y, w, h);
  WALL_LABELS.length = 0;
  if (env.off) { WALL_LABELS.push({ cls: "title", x: x + 3, y: y + 2, t: "STOPPED" }); return; }
  WALL_LABELS.push({ cls: "title", x: x + 3, y: y + 1.5, t: `${wl.title || ""}${wl.sub ? "  ·  " + wl.sub : ""}` });
  const cx = x + 3, cy = y + 9, cw = w - 30, ch = h - 11, labX = x + w - 26;
  const cs = (wl.candles || []).slice(-Math.floor((cw - 30) / 3)), pts = (wl.pred && wl.pred.points) || [];
  for (let k = 0; k < 4; k++) { ctx.fillStyle = C.grid; ctx.fillRect(cx, cy + Math.round((ch * (k + 0.5)) / 4), cw, 1); }
  if (cs.length < 2) { WALL_LABELS.push({ cls: "price", x: cx + 4, y: cy + ch / 2 - 3, t: wl.note || "LOADING" }); return; }
  let lo = Math.min(...cs.map((c) => c.l), ...pts.map((p) => p.price)), hi = Math.max(...cs.map((c) => c.h), ...pts.map((p) => p.price));
  if (wl.pred && wl.pred.target && wl.pred.direction) { lo = Math.min(lo, wl.pred.target.price); hi = Math.max(hi, wl.pred.target.price); }
  const pad = (hi - lo) * 0.08 || 1; lo -= pad; hi += pad;
  const yy = (v) => cy + ch - 1 - Math.round(((v - lo) / (hi - lo)) * (ch - 1));
  cs.forEach((c, i) => {
    const xx = cx + i * 3, up = c.c >= c.o; ctx.fillStyle = up ? C.up : C.dn;
    ctx.fillRect(xx + 1, yy(c.h), 1, yy(c.l) - yy(c.h) + 1);
    const a = yy(Math.max(c.o, c.c)), b = yy(Math.min(c.o, c.c)); ctx.fillRect(xx, a, 2, Math.max(1, b - a + 1));
  });
  const lastX = cx + (cs.length - 1) * 3 + 1, lastY = yy(cs[cs.length - 1].c);
  if (wl.pred && wl.pred.target && wl.pred.direction) { const ty = yy(wl.pred.target.price); ctx.fillStyle = C.gold; for (let xx = lastX + 3; xx < cx + cw; xx += 3) ctx.fillRect(xx, ty, 2, 1); }
  if (pts.length) {
    const step = Math.max(1, Math.floor((cx + cw - lastX - 3) / pts.length));
    let x0 = lastX, y0 = lastY;
    for (let i = 0; i < pts.length; i++) { const nx = lastX + (i + 1) * step, ny = yy(pts[i].price); line(ctx, x0, y0 + 1, nx, ny + 1, C.blue2); line(ctx, x0, y0, nx, ny, C.blue); x0 = nx; y0 = ny; }
    const glow = (env.t * 2) % 2 < 1.3;
    ctx.fillStyle = glow ? "rgba(47,155,255,0.45)" : "rgba(47,155,255,0.2)"; ctx.fillRect(x0 - 2, y0 - 2, 5, 5); ctx.fillStyle = C.white; ctx.fillRect(x0 - 1, y0 - 1, 2, 2);
  }
  const lastLy = wl.last ? Math.max(cy, Math.min(cy + ch - 6, yy(wl.last) - 3)) : -99;
  for (let k = 0; k < 4; k++) { const v = hi - ((hi - lo) * (k + 0.5)) / 4, ly = yy(v) - 3; if (Math.abs(ly - lastLy) > 5) WALL_LABELS.push({ cls: "price", x: labX, y: ly, t: fmtShort(v) }); }
  if (wl.last) { ctx.fillStyle = wl.chg >= 0 ? "#167a45" : "#8a1f2b"; ctx.fillRect(labX - 2, lastLy, 26, 6); WALL_LABELS.push({ cls: "last", x: labX - 1, y: lastLy, t: fmtShort(wl.last) }); }
}
const fmtShort = (v) => (v >= 1000 ? Math.round(v).toLocaleString("en-US") : v >= 10 ? v.toFixed(2) : v.toFixed(4));

// The worker is away: paint the desk that is beside the seat over where they sat, then the empty chair back.
function emptyChair(ctx, d) {
  const [x, y, w, h] = d.head;
  if (PLATES[d.id]) ctx.drawImage(PLATES[d.id], x, y);
  const cx = x + Math.floor(w / 2), top = y + h - 9;
  ctx.fillStyle = C.ink; ctx.fillRect(cx - 6, top, 12, 9); ctx.fillRect(cx - 5, top - 1, 10, 1);
  ctx.fillStyle = C.chair; ctx.fillRect(cx - 5, top, 10, 8);
  ctx.fillStyle = C.chair2; ctx.fillRect(cx - 4, top + 1, 8, 2);
  ctx.fillStyle = C.chairHi; ctx.fillRect(cx - 4, top + 1, 1, 5);
}
function walker(ctx, row, w) {
  if (!WALK || !META) return;
  const [cw, ch] = META.cell, di = { up: 0, down: 1, left: 2, right: 3 }[w.dir] ?? 1;
  const moving = w.state === "walk_to_chief" || w.state === "walk_back";
  const f = moving ? [0, 1, 2, 1][Math.floor(w.step * 7) % 4] : 1;
  const fx = Math.round(w.x), fy = Math.round(w.y);
  ctx.fillStyle = "rgba(10,6,30,0.35)"; ctx.fillRect(fx - 5, fy - 1, 10, 2);
  ctx.drawImage(WALK, (di * 3 + f) * cw, row * ch, cw, ch, fx - Math.floor(cw / 2), fy - ch, cw, ch);
  if (w.carrying || w.state === "hand") { const hy = fy - ch - (w.state === "hand" ? 3 : 0); ctx.fillStyle = C.ink; ctx.fillRect(fx - 3, hy - 1, 7, 6); ctx.fillStyle = "#fffbea"; ctx.fillRect(fx - 2, hy, 5, 4); ctx.fillStyle = C.grey; ctx.fillRect(fx - 1, hy + 1, 3, 1); }
}
// a little RPG emote above a head: "…" while speaking, "!" with a new fact
function emote(ctx, x, y, kind, t) {
  const bob = Math.floor(t * 3) % 2;
  ctx.fillStyle = C.ink; ctx.fillRect(x - 5, y - 8 - bob, 11, 8);
  ctx.fillStyle = "#fffbea"; ctx.fillRect(x - 4, y - 7 - bob, 9, 6);
  ctx.fillStyle = C.ink; ctx.fillRect(x - 1, y - bob, 2, 1);
  if (kind === "!") { ctx.fillStyle = C.dn; ctx.fillRect(x, y - 6 - bob, 1, 3); ctx.fillRect(x, y - 2 - bob, 1, 1); }
  else { ctx.fillStyle = C.ink; for (let i = 0; i < 3; i++) if (Math.floor(t * 4) % 4 > i) ctx.fillRect(x - 3 + i * 3, y - 4 - bob, 1, 1); }
}
function life(ctx, env) {
  for (const [tx, ty] of [[69, 66], [356, 72]]) for (let i = 0; i < 4; i++) {
    const r = Math.sin(env.t * 13 + i * 2.1 + tx) * 0.5 + 0.5; ctx.fillStyle = i % 2 ? C.gold : C.amber;
    ctx.fillRect(tx - 2 + i, ty - Math.round(r * 3) - (i === 1 || i === 2 ? 2 : 0), 1, 1);
  }
  const leds = [[26, 140], [26, 152], [26, 166], [26, 180], [26, 194], [39, 132], [39, 146], [39, 160], [373, 134], [373, 150], [373, 166], [373, 182], [362, 104], [362, 116]];
  leds.forEach(([lx, ly], i) => { const act = env.activity[i % env.activity.length] || 0; if (!env.off && Math.sin(env.t * (3 + (i % 5)) + i) > 0.55 - act) { ctx.fillStyle = i % 3 ? "#4be3ff" : C.up; ctx.fillRect(lx, ly, 2, 1); } });
}

export function render(ctx, S) {
  const env = { t: S.t, off: S.office === "STOPPED", activity: S.activity || [0] };
  ctx.imageSmoothingEnabled = false;
  if (BG) ctx.drawImage(BG, 0, 0); else { ctx.fillStyle = "#1a1035"; ctx.fillRect(0, 0, W, H); }
  ctx.fillStyle = C.ticker; ctx.fillRect(TICKER.x, TICKER.y, TICKER.w, TICKER.h);
  ctx.fillStyle = C.status; ctx.fillRect(STATUS.x, STATUS.y, STATUS.w, STATUS.h);
  wall(ctx, S.wall || {}, env);
  life(ctx, env);
  const L = S.layout;
  L.forEach((d, i) => {
    const data = S.desks[d.id] || {};
    d.mons.forEach((m, k) => monitor(ctx, m, data.screens?.[k], env));
    const w = S.workers[i];
    if (w.state === "work" && BG) {
      const [hx, hy, hw, hh] = d.head, nod = Math.floor(S.t * 2.2 + i * 0.37) % 2;
      if (nod) ctx.drawImage(BG, hx, hy, hw, hh, hx, hy - 1, hw, hh);
    } else if (w.state !== "idle") emptyChair(ctx, d);
  });
  if (S.chief?.reading > 0) { const [hx, hy] = CHIEF.head; ctx.fillStyle = C.ink; ctx.fillRect(hx + 4, hy + 8, 9, 7); ctx.fillStyle = "#fffbea"; ctx.fillRect(hx + 5, hy + 9, 7, 5); ctx.fillStyle = C.grey; ctx.fillRect(hx + 6, hy + 10, 5, 1); ctx.fillRect(hx + 6, hy + 12, 3, 1); }
  const side = S.chief?.side; ctx.fillStyle = env.off ? "#444" : side === "buy" ? C.up : side === "sell" ? C.dn : C.amber; ctx.fillRect(294, 94, 2, 2);
  const away = S.workers.map((w, i) => ({ w, i })).filter(({ w }) => w.state !== "work" && w.state !== "idle").sort((a, b) => a.w.y - b.w.y);
  for (const { w, i } of away) walker(ctx, META ? META.rows.indexOf(L[i].id) : 0, w);
  L.forEach((d, i) => {
    const w = S.workers[i], seated = w.state === "work" || w.state === "idle"; const [hx, hy, hw] = d.head;
    const cx = seated ? hx + Math.floor(hw / 2) : Math.round(w.x), cy = seated ? hy : Math.round(w.y) - 28;
    if (S.speaker === d.id) emote(ctx, cx, cy - (seated ? 0 : 6), "…", S.t);
  });
  if (S.speaker === "chief") emote(ctx, CHIEF.head[0] + 8, CHIEF.head[1] - 2, "…", S.t);
  if (env.off) { ctx.fillStyle = "rgba(8,4,22,0.55)"; ctx.fillRect(0, 0, W, H); }
}
