// Drawing ALEX, PERLA, the couple, the courier and their little effects, in any room. Positions come from world.js;
// sprites from art/v2/people.png (his and her sheet) and the office walkers (the courier). Units: 1 = 2 art px.
let P = null, PM = null, WALK = null, WM = null;
export function usePeopleArt(people, meta, walkers, walkMeta) { P = people; PM = meta; WALK = walkers; WM = walkMeta; }
export const peopleMeta = () => PM;

export function sprite(ctx, key, x, y, clip = 1, flip = false) {
  const f = PM && PM[key]; if (!f || !P) return false;
  const [sx, sy, sw, sh, ax, ay] = f, ch = Math.round(sh * clip);
  if (flip) { ctx.save(); ctx.translate(x, 0); ctx.scale(-1, 1); ctx.drawImage(P, sx, sy, sw, ch, -ax / 2, y - (clip < 1 ? ch : ay) / 2, sw / 2, ch / 2); ctx.restore(); }
  else ctx.drawImage(P, sx, sy, sw, ch, x - ax / 2, y - (clip < 1 ? ch : ay) / 2, sw / 2, ch / 2);
  return true;
}
const shadow = (ctx, x, y, w = 11) => { ctx.fillStyle = "rgba(8,4,14,0.38)"; ctx.beginPath(); ctx.ellipse(x, y - 0.5, w / 2, 1.6, 0, 0, Math.PI * 2); ctx.fill(); };

// one person (not the couple sprite, not the CHIEF at his desk: the office paints him)
export function drawPerson(ctx, p, t) {
  if (!p || p.pose === "transit" || p.pose === "chief" || p.pose === "couple") return;
  const x = Math.round(p.x * 2) / 2, y = Math.round(p.y * 2) / 2, who = p.who;
  if (p.pose === "walk" || p.pose === "stand") {
    const f = p.pose === "walk" ? [0, 1, 2, 1][Math.floor(p.step * 6) % 4] : 1;
    shadow(ctx, x, y); sprite(ctx, `${who}.${p.dir}.${f}`, x, y); return;
  }
  if (p.pose === "stretch") { shadow(ctx, x, y); sprite(ctx, `${who}.stretch.${Math.floor(t / 1.7) % 2}`, x, y); return; }
  if (p.pose === "sit_back") { sprite(ctx, `${who}.up.1`, x, y, 0.56); return; }
  if (p.pose === "sit_side") { sprite(ctx, `${who}.${p.dir}.1`, x, y, 0.6); return; }
  if (p.pose === "bed") { sprite(ctx, `${who}.head`, x, y + 6); return; }
}
// any office walker (art/v2/walkers.png row by name) standing or idling anywhere, e.g. the radar's meme team
export function drawWalker(ctx, rowName, x, y, dir = "down", t = 0, bob = 0) {
  if (!WALK || !WM) return false; const [cw, ch] = WM.cell, row = WM.rows.indexOf(rowName); if (row < 0) return false;
  const di = { up: 0, down: 1, left: 2, right: 3 }[dir] ?? 1, f = 1, yy = y - (Math.floor(t * 2 + bob) % 2) * 0.5;
  shadow(ctx, x, y, 10); ctx.drawImage(WALK, (di * 3 + f) * cw, row * ch, cw, ch, x - cw / 4, yy - ch / 2, cw / 2, ch / 2); return true;
}
export function drawCouple(ctx, x, y, c) { if (c) sprite(ctx, `couple.${c.kiss ? 2 + c.frame : c.frame}`, x, y); }
export function drawCourier(ctx, c, t) {
  if (!c || c.transit || !WALK || !WM) return;
  const [cw, ch] = WM.cell, row = WM.rows.indexOf("courier"), di = { up: 0, down: 1, left: 2, right: 3 }[c.dir] ?? 1;
  const f = c.moving ? [0, 1, 2, 1][Math.floor((c.dist || 0) / 34 * 6) % 4] : 1, s = 1.25; // he is from the office sheet (chibi): a little taller here
  shadow(ctx, c.x, c.y, 10);
  ctx.drawImage(WALK, (di * 3 + f) * cw, row * ch, cw, ch, c.x - (cw / 4) * s, c.y - (ch / 2) * s, (cw / 2) * s, (ch / 2) * s);
  if (c.bag) sprite(ctx, "prop.bag", c.x + (c.dir === "left" ? -5 : 5), c.y - 7);
}

// ---------------- effects ----------------
const HEART = ["0110110", "1111111", "1111111", "0111110", "0011100", "0001000"];
export function heart(ctx, x, y, s = 0.5, color = "#ff5fa2") {
  ctx.fillStyle = color;
  HEART.forEach((r, j) => { for (let i = 0; i < r.length; i++) if (r[i] === "1") ctx.fillRect(x + (i - 3) * s, y + j * s, s, s); });
}
export function hearts(ctx, x, y, t, n = 4, spread = 14) {
  for (let i = 0; i < n; i++) {
    const age = (t * 0.45 + i / n) % 1, hx = x + Math.sin(i * 2.3 + t) * spread / 2, hy = y - age * 22;
    ctx.globalAlpha = Math.min(1, (1 - age) * 1.8); heart(ctx, hx, hy, 0.8, i % 2 ? "#ff4f98" : "#ff86c2"); ctx.globalAlpha = 1;
  }
}
const Z = ["1111", "0010", "0100", "1111"];
export function zzz(ctx, x, y, t) {
  for (let i = 0; i < 3; i++) {
    const age = (t * 0.35 + i / 3) % 1, s = 0.5 + age * 0.6; ctx.globalAlpha = 1 - age; ctx.fillStyle = "#cfd6ff";
    Z.forEach((r, j) => { for (let k = 0; k < 4; k++) if (r[k] === "1") ctx.fillRect(x + age * 8 + k * s, y - age * 14 + j * s, s, s); });
  }
  ctx.globalAlpha = 1;
}
export function sparkles(ctx, x, y, t, n = 5, r = 9) {
  for (let i = 0; i < n; i++) {
    const ph = (t * 1.3 + i * 0.37) % 1, a = Math.sin(ph * Math.PI);
    const sx = x + Math.cos(i * 2.4) * r * (0.5 + (i % 3) / 4), sy = y + Math.sin(i * 1.7) * r * 0.6;
    ctx.fillStyle = `rgba(255,240,210,${a})`; ctx.fillRect(sx - 0.25, sy - 1, 0.5, 2); ctx.fillRect(sx - 1, sy - 0.25, 2, 0.5);
  }
}
// phone light on her face and hands while she scrolls
export function phoneGlow(ctx, x, y, t) {
  const f = 0.6 + 0.4 * Math.sin(t * 5) * Math.sin(t * 1.3);
  ctx.save(); ctx.globalCompositeOperation = "lighter";
  ctx.fillStyle = `rgba(255,120,190,${0.10 + 0.08 * f})`; ctx.beginPath(); ctx.ellipse(x, y, 5, 3.5, 0, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = `rgba(255,190,230,${0.55 + 0.3 * f})`; ctx.fillRect(x - 0.75, y - 1, 1.5, 2);
  ctx.restore();
}
