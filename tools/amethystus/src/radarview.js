// RADAR: where the big money moves (art/v2/radar.png, Alex's radar room). The screens show LIVE data drawn in code:
// the big curved screen = which big wallets hold which coins, long (green) or short (red), with money flowing along
// the links; the four side screens = biggest longs, biggest shorts, long vs short per coin, the latest insider event.
// The radar table sweeps and lights a blip per big position. Two analysts sit at the desks.
import { W, H } from "./scene.js";
import { text, textWidth } from "./art.js";
import { drawPerson, sprite, drawWalker } from "./people.js";
import { hash } from "./world.js";
import { flames } from "./office.js";

const UP = "#3ee07a", DN = "#ff4d5e", INK = "#0b0a1c", DIM = "#8c86c8", GOLD = "#ffc94a", WHITE = "#ecebff";
export const CENTER = { x: 121, y: 21, w: 145, h: 56 };
export const SIDES = {
  longs: [[78.5, 31], [110, 25], [110, 45.5], [78.5, 51.5]],
  shorts: [[78.5, 61], [110, 55], [110, 75.5], [78.5, 82]],
  split: [[274.5, 25], [306.5, 31], [306.5, 52], [274.5, 45.5]],
  insiders: [[274.5, 55], [306.5, 61], [306.5, 82], [274.5, 76]],
};
const TABLE = { x: 192.5, y: 156, rx: 31, ry: 19 };
const ANALYSTS = [[107.5, 141], [278, 141]];
const CANDLES = [[13, 38], [65, 38], [92, 15], [292, 15], [320, 38], [369, 38], [9, 212], [376, 212], [99, 92], [251, 92], [194, 205], [202, 207]];

function quad(ctx, q, color) { ctx.fillStyle = color; ctx.beginPath(); ctx.moveTo(...q[0]); for (const p of q.slice(1)) ctx.lineTo(...p); ctx.closePath(); ctx.fill(); }
// draw into a side screen's own coordinates (w x h units, mapped onto the angled quad)
function inQuad(ctx, q, w, h, fn) {
  const [tl, tr, , bl] = q; ctx.save();
  ctx.transform((tr[0] - tl[0]) / w, (tr[1] - tl[1]) / w, (bl[0] - tl[0]) / h, (bl[1] - tl[1]) / h, tl[0], tl[1]); fn(); ctx.restore();
}
const right = (ctx, s, xr, y, c) => text(ctx, s, xr - textWidth(s), y, c);
// a side-screen row: coin left, size right, never touching (the screens are ~30 units, 7 pixel letters)
export const tiny = (usd) => (usd >= 1e9 ? `${Math.round(usd / 1e9)}B` : usd >= 1e6 ? `${Math.round(usd / 1e6)}M` : `${Math.round(usd / 1e3)}K`);
export function fitRow(coin, size, width = 30) { let c = coin.slice(0, 4); while (c.length > 1 && textWidth(c) + textWidth(size) + 2 > width) c = c.slice(0, -1); return c; }

function sideScreen(ctx, kind, R, t) {
  const q = SIDES[kind]; quad(ctx, q, "rgba(10,8,30,0.92)");
  inQuad(ctx, q, 32, 21, () => {
    if (kind === "longs" || kind === "shorts") {
      const rows = R.rows[kind], page = Math.floor(t / 4) % Math.max(1, Math.ceil(rows.length / 2)), col = kind === "longs" ? UP : DN;
      text(ctx, kind === "longs" ? "LONGS" : "SHORTS", 1, 1, col);
      ctx.fillStyle = "rgba(255,255,255,0.12)"; ctx.fillRect(1, 7, 30, 0.5);
      if (!rows.length) { text(ctx, R.ok ? "NONE" : "WAIT", 1, 9, DIM); return; }
      rows.slice(page * 2, page * 2 + 2).forEach(([coin, , usd], i) => { const sz = tiny(usd); text(ctx, fitRow(coin, sz), 1, 9 + i * 6, WHITE); right(ctx, sz, 31, 9 + i * 6, col); });
    }
    if (kind === "split") {
      text(ctx, "L", 1, 1, UP); text(ctx, "/", 5, 1, DIM); text(ctx, "S", 9, 1, DN);
      const tot = R.totals.long + R.totals.short; if (tot > 0) { ctx.fillStyle = UP; ctx.fillRect(14, 2, 17 * R.totals.long / tot, 3); ctx.fillStyle = DN; ctx.fillRect(14 + 17 * R.totals.long / tot, 2, 17 * R.totals.short / tot, 3); }
      R.coins.slice(0, 2).forEach((c, i) => {
        const y = 9 + i * 6; text(ctx, c.coin.slice(0, 4), 1, y, WHITE);
        ctx.fillStyle = UP; ctx.fillRect(17, y + 1, 14 * c.frac, 3); ctx.fillStyle = DN; ctx.fillRect(17 + 14 * c.frac, y + 1, 14 * (1 - c.frac), 3);
      });
      if (!R.coins.length) text(ctx, "WAIT", 1, 9, DIM);
    }
    if (kind === "insiders") {
      text(ctx, "INSIDER", 1, 1, GOLD);
      const e = R.insiders[0]; if (!e) { text(ctx, "QUIET", 1, 9, DIM); return; }
      const col = e.side === "short" ? DN : e.side === "long" ? UP : WHITE;
      const sz = e.usd ? tiny(e.usd) : ""; text(ctx, fitRow(e.coin || "NEW", sz), 1, 9, col); if (sz) right(ctx, sz, 31, 9, col);
      right(ctx, e.age, 31, 15, DIM);
    }
  });
}

// the big screen: wallets left, coins right, a link per position, money dots flowing along each link
function centerScreen(ctx, R, t) {
  const { x, y, w, h } = CENTER, G = R.graph;
  ctx.fillStyle = "rgba(8,6,24,0.72)"; ctx.beginPath(); ctx.roundRect(x, y, w, h, 3); ctx.fill();
  text(ctx, "BIG MONEY", x + 3, y + 2, GOLD);
  const tl = `L ${fmt(R.totals.long)}`, ts = `S ${fmt(R.totals.short)}`;
  right(ctx, ts, x + w - 3, y + 2, DN); right(ctx, tl, x + w - 6 - textWidth(ts), y + 2, UP);
  if (!G.wallets.length) { text(ctx, R.ok ? "NO BIG POSITIONS" : "READING THE TOP 100 WALLETS", x + 3, y + 26, DIM); return; }
  const n = Math.max(G.wallets.length, G.coins.length), top = y + 11, pitch = Math.min(8, (h - 20) / Math.max(1, n - 1 || 1));
  const wy = (i) => top + i * pitch + 2, cy = (i) => top + i * pitch + 2, x0 = x + 30, x1 = x + w - 26;
  ctx.save(); ctx.lineCap = "round";
  for (const l of G.links) {
    const a = [x0, wy(l.w)], b = [x1, cy(l.c)], col = l.side === "long" ? "62,224,122" : "255,77,94";
    ctx.strokeStyle = `rgba(${col},${0.25 + 0.45 * l.weight})`; ctx.lineWidth = 0.4 + 1.4 * l.weight;
    ctx.beginPath(); ctx.moveTo(...a); ctx.bezierCurveTo(a[0] + 30, a[1], b[0] - 30, b[1], ...b); ctx.stroke();
    const dots = 1 + Math.round(l.weight * 3);
    for (let k = 0; k < dots; k++) {
      const u = (t * (0.12 + 0.1 * l.weight) + k / dots + l.w * 0.13) % 1, v = 1 - u;
      const px = v * v * v * a[0] + 3 * v * v * u * (a[0] + 30) + 3 * v * u * u * (b[0] - 30) + u * u * u * b[0];
      const py = v * v * v * a[1] + 3 * v * v * u * a[1] + 3 * v * u * u * b[1] + u * u * u * b[1];
      ctx.fillStyle = `rgba(${col},0.95)`; ctx.fillRect(px - 0.75, py - 0.75, 1.5, 1.5);
    }
  }
  ctx.restore();
  G.wallets.forEach((wl, i) => { text(ctx, wl.label.slice(2, 6), x + 3, wy(i) - 2, WHITE); ctx.fillStyle = wl.long >= wl.short ? UP : DN; ctx.fillRect(x0 - 2, wy(i) - 1, 2, 2); });
  G.coins.forEach((c, i) => { text(ctx, c.coin.slice(0, 5), x1 + 3, cy(i) - 2, WHITE); });
  const f = R.flows[0];
  if (!f && R.ok) text(ctx, "QUIET: NO $2M MOVES YET", x + 3, y + h - 7, DIM);
  if (f) { const s = `${f.text} · ${f.age}`; ctx.fillStyle = "rgba(8,6,24,0.85)"; ctx.fillRect(x + 2, y + h - 8, Math.min(w - 4, textWidth(s) + 2), 7); text(ctx, s, x + 3, y + h - 7, f.side === "long" ? UP : DN); }
}
const fmt = (v) => { const a = Math.abs(v); return a >= 1e9 ? `${(a / 1e9).toFixed(1)}B` : a >= 1e6 ? `${Math.round(a / 1e6)}M` : `${Math.round(a / 1e3)}K`; };

function radarTable(ctx, R, t) {
  const { x, y, rx, ry } = TABLE, ang = (t * 0.9) % (Math.PI * 2);
  ctx.save(); ctx.beginPath(); ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2); ctx.clip();
  ctx.globalCompositeOperation = "lighter";
  for (let k = 0; k < 14; k++) { // the sweep and its fading trail
    const a0 = ang - k * 0.07; ctx.fillStyle = `rgba(190,110,255,${0.22 * (1 - k / 14)})`;
    ctx.beginPath(); ctx.moveTo(x, y); ctx.ellipse(x, y, rx, ry, 0, a0 - 0.07, a0); ctx.closePath(); ctx.fill();
  }
  ctx.strokeStyle = "rgba(230,190,255,0.8)"; ctx.lineWidth = 0.5; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + Math.cos(ang) * rx, y + Math.sin(ang) * ry); ctx.stroke();
  const blips = [...R.longs.map((p) => ({ ...p, s: 1 })), ...R.shorts.map((p) => ({ ...p, s: -1 }))].sort((a, b) => b.usd - a.usd).slice(0, 10);
  const mx = Math.max(1, ...blips.map((b) => b.usd));
  blips.forEach((b, i) => {
    const a = hash(b.coin, b.a) * Math.PI * 2, r = 0.3 + 0.62 * (1 - Math.sqrt(b.usd / mx)) + 0.05 * (i % 2);
    const since = ((ang - a) % (Math.PI * 2) + Math.PI * 2) % (Math.PI * 2), glow = Math.max(0.25, 1 - since / 2.5);
    ctx.fillStyle = b.s > 0 ? `rgba(62,224,122,${glow})` : `rgba(255,77,94,${glow})`;
    const s = 1 + Math.sqrt(b.usd / mx) * 1.5; ctx.fillRect(x + Math.cos(a) * rx * r - s / 2, y + Math.sin(a) * ry * r - s / 2, s, s);
  });
  ctx.restore();
}

// The meme team (Alex 2026-11-22: "put a team on the radar area, some meme coin traders"). Three traders at their own
// desk in the bottom-right corner, with a small screen. It shows real GMGN data once that is connected (S.memes);
// until then it says so, never invented numbers.
export const MEME_TEAM = [{ row: "scan", tag: "SNIPE", x: 316, y: 204, dir: "up" }, { row: "social", tag: "HYPE", x: 331, y: 210, dir: "up" }, { row: "grok", tag: "DEGEN", x: 346, y: 204, dir: "up" }];
const MEME_SCREEN = { x: 306, y: 160, w: 50, h: 20 };
function memeDesk(ctx, S, t) {
  const { x, y, w, h } = MEME_SCREEN, m = S.memes;
  ctx.fillStyle = "#2a1d3a"; ctx.fillRect(x + w / 2 - 1, y + h, 2, 4); // stand
  ctx.fillStyle = "rgba(8,6,24,0.92)"; ctx.beginPath(); ctx.roundRect(x, y, w, h, 2); ctx.fill();
  ctx.strokeStyle = "rgba(190,110,255,0.6)"; ctx.lineWidth = 0.5; ctx.stroke();
  text(ctx, "MEMES", x + 3, y + 2, "#c77dff");
  if (!m || !m.length) { text(ctx, "GMGN", x + 3, y + 9, WHITE); text(ctx, "SOON", x + 3, y + 15, DIM); }
  else m.slice(0, 2).forEach((c, i) => { const col = c.chg >= 0 ? UP : DN; text(ctx, String(c.sym).slice(0, 5), x + 3, y + 9 + i * 6, WHITE); right(ctx, `${c.chg >= 0 ? "+" : ""}${Math.round(c.chg)}%`, x + w - 3, y + 9 + i * 6, col); });
  for (let i = 0; i < 3; i++) { const blink = (Math.floor(t * 3 + i) % 3) === 0; ctx.fillStyle = blink ? "#3ee07a" : "#1d5c38"; ctx.fillRect(x + w - 16 + i * 4, y + 3, 2, 2); }
  for (const p of MEME_TEAM) { drawWalker(ctx, p.row, p.x, p.y, p.dir, t, p.x / 50); const tw = textWidth(p.tag);
    ctx.fillStyle = "rgba(8,6,24,0.8)"; ctx.fillRect(p.x - tw / 2 - 1, p.y + 2, tw + 2, 7); text(ctx, p.tag, p.x - tw / 2, p.y + 3, "#c77dff"); }
}

// SYMBIOTE crystal (Alex 2026-11-23: "a purple glowing crystal that comes from the ground in pixel art", next to the meme
// workers, "working as symbiote from the other app but updated and clean"). It breathes faster when coins are moving, flashes
// green on a win and red on a loss, and its counts are the autopilot's real counts (daytrader /memes).
export const CRYSTAL = { x: 284, y: 181 }; // on the floor left of the meme screen, never on the couch (Alex: "not on the couch")
const SHARDS = [ // pixel facets [dx, dy, w, h, shade] around the base point, drawn tall in the middle like a cluster from the ground
  [-2, -18, 4, 18, 2], [-1, -21, 2, 3, 3], [2, -12, 3, 12, 1], [3, -14, 1, 2, 2], [-5, -10, 3, 10, 1], [-5, -12, 1, 2, 2],
  [-1, -14, 1, 12, 3], [5, -6, 2, 6, 0], [-7, -5, 2, 5, 0]];
const SHADE = ["#4a1d7a", "#7b2fd0", "#a259ff", "#e6c8ff"];
export function crystal(ctx, S, t) {
  const { x, y } = CRYSTAL, sym = S.sym, ev = sym?.events || [], now = sym ? sym.now + (Date.now() - sym.got) : Date.now();
  const busy = ev.filter((e) => now - e.at < 120e3).length, last = ev[0], fresh = last && now - last.at < 20e3;
  const speed = 1.2 + Math.min(4, busy) * 0.6, pulse = 0.5 + 0.5 * Math.sin(t * speed * Math.PI);
  const tint = fresh && last.kind === "result" ? (last.chg > 0 ? "62,224,122" : "255,77,94") : "190,110,255";
  const g = ctx.createRadialGradient(x, y - 9, 1, x, y - 9, 16 + pulse * 4);
  g.addColorStop(0, `rgba(${tint},${0.45 + 0.25 * pulse})`); g.addColorStop(1, `rgba(${tint},0)`);
  ctx.fillStyle = g; ctx.fillRect(x - 22, y - 32, 44, 40);
  ctx.fillStyle = "#24132f"; ctx.fillRect(x - 9, y - 1, 18, 2); ctx.fillStyle = "#3a2150"; ctx.fillRect(x - 7, y - 2, 14, 1); // ground mound
  for (const [dx, dy, w, h, k] of SHARDS) { ctx.fillStyle = SHADE[k]; ctx.fillRect(x + dx, y + dy, w, h); }
  ctx.fillStyle = `rgba(255,240,255,${0.4 + 0.6 * pulse})`; ctx.fillRect(x - 1, y - 16 + Math.floor(pulse * 6), 1, 2); // inner light
  for (let i = 0; i < 3; i++) { const a = t * 0.9 + i * 2.1, r = 9 + 3 * Math.sin(t + i); // sparkles
    if ((Math.floor(t * 4 + i) % 4) !== 0) { ctx.fillStyle = "#e6c8ff"; ctx.fillRect(Math.round(x + Math.cos(a) * r), Math.round(y - 10 + Math.sin(a) * r * 0.6), 1, 1); } }
  const st = sym?.stats || {}, lab = "SYMBIOTE", tw = textWidth(lab), lx = x - 10, ly = y - 14; // labels on the floor to its left
  ctx.fillStyle = "rgba(8,6,24,0.85)"; ctx.fillRect(lx - tw - 1, ly, tw + 2, 7); text(ctx, lab, lx - tw, ly + 1, "#c77dff");
  const line = sym ? `${st.seen || 0} SEEN ${st.buys || 0} IN` : "WAKING", lw = textWidth(line);
  ctx.fillStyle = "rgba(8,6,24,0.85)"; ctx.fillRect(lx - lw - 1, ly + 7, lw + 2, 7); text(ctx, line, lx - lw, ly + 8, sym ? WHITE : DIM);
}
// The meme team throws calls: each trader says the latest real event of its kind for 25 s (SNIPE = calls, buys, results;
// HYPE = coins moving; DEGEN = what the filter refused or passed).
const SAYS = { SNIPE: ["call", "buy", "result"], HYPE: ["seen"], DEGEN: ["refused", "passed"] };
function short(e) {
  const s = String(e.sym || "").toUpperCase().slice(0, 6);
  if (e.kind === "result") return `${s} ${e.chg > 0 ? "+" : ""}${Math.round(e.chg)}%`;
  if (e.kind === "call") return `BUY ${s}`; if (e.kind === "buy") return `IN ${s}`;
  if (e.kind === "seen") return `${s} UP`; if (e.kind === "refused") return `NO ${s}`; return `OK ${s}`;
}
function calls(ctx, S, t) {
  const sym = S.sym; if (!sym) return; const now = sym.now + (Date.now() - sym.got);
  // one speaker at a time (they stand 15 px apart, two bubbles overlap), taking turns every 4 s
  const live = MEME_TEAM.map((p) => [p, sym.events.find((x) => SAYS[p.tag].includes(x.kind))]).filter(([, e]) => e && now - e.at <= 25e3);
  if (!live.length) return; const [p, e] = live[Math.floor(t / 4) % live.length];
  {
    const msg = short(e), w = textWidth(msg) + 4, bx = Math.round(p.x - w / 2), by = p.y - 26 - (Math.floor(t * 2) % 2);
    ctx.fillStyle = "rgba(245,240,255,0.95)"; ctx.fillRect(bx, by, w, 8); ctx.fillRect(p.x - 1, by + 8, 2, 2);
    text(ctx, msg, bx + 2, by + 1, e.kind === "result" ? (e.chg > 0 ? "#1d8f4e" : "#c2263a") : e.kind === "refused" ? "#c2263a" : "#3b1466");
  }
}
export function renderRadar(ctx, BG, S) {
  const t = S.t, R = S.radar, w = S.world;
  ctx.imageSmoothingEnabled = false;
  if (BG) ctx.drawImage(BG, 0, 0, W, H); else { ctx.fillStyle = "#160f20"; ctx.fillRect(0, 0, W, H); }
  flames(ctx, CANDLES, t, false);
  centerScreen(ctx, R, t);
  for (const k of Object.keys(SIDES)) sideScreen(ctx, k, R, t);
  radarTable(ctx, R, t);
  memeDesk(ctx, S, t);
  crystal(ctx, S, t);
  calls(ctx, S, t);
  ANALYSTS.forEach(([x, y], i) => sprite(ctx, `analyst.${i}`, x, y - (Math.floor(t * 2 + i * 0.6) % 2) * 0.5));
  for (const p of [w.alex, w.perla].filter((p) => p.room === "radar").sort((a, b) => a.y - b.y)) drawPerson(ctx, p, t);
}
