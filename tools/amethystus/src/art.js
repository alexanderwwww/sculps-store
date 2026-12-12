// Small drawing helpers for the office: a 3x5 bitmap font (with wide M/W/N) and pixel lines.
// ---------- 3x5 bitmap font ----------
const G = {
  A: ".#.#.####.##.#", B: "##.#.###.#.###.", C: ".###..#..#...##", D: "##.#.##.##.###.", E: "####..##.#..###", F: "####..##.#..#..",
  G: ".###..#.##.#.##", H: "#.##.####.##.#", I: "###.#..#..#.###", J: "..#..#..##.#.#.", K: "#.##.###.#.##.#", L: "#..#..#..#..###",
  M: "#.#######.##.#", N: "##.#.##.##.##.#", O: ".#.#.##.##.#.#.", P: "##.#.###.#..#..", Q: ".#.#.##.###..##", R: "##.#.###.#.##.#",
  S: ".###...#...###.", T: "###.#..#..#..#.", U: "#.##.##.##.####", V: "#.##.##.##.#.#.", W: "#.##.#######.#", X: "#.##.#.#.#.##.#",
  Y: "#.##.#.#..#..#.", Z: "###..#.#.#..###",
  0: "####.##.##.####", 1: ".#.##..#..#.###", 2: "##...#.#.#..###", 3: "##...#.#...###.", 4: "#.##.####..#..#", 5: "####..##...###.",
  6: ".###..####.####", 7: "###..#.#..#..#.", 8: "####.#####.####", 9: "####.####..###.",
  ".": "...........", ",": ".........#.#..", "/": "..#..#.#.#..#..", ":": "....#.....#....", "-": "......###......", "+": "....#.###.#....",
  "%": "#.#..#.#.#..#.#", $: ".####..#..####.", "(": ".#.#..#..#...#.", ")": ".#...#..#..#.#.", "·": ".......#.......", " ": "...............",
  "^": "....#.###......", v: "...###.#.......", "!": ".#..#..#.....#.", "?": "##...#.#.....#.", "'": ".#..#..........", "×": "....#.#.#.#.#..",
};
// pad any short definitions (written row-major, 3 wide) to 15
for (const k of Object.keys(G)) G[k] = (G[k] + "...............").slice(0, 15);
// a few glyphs above were written with an 'A'-style 14-char row set: fix them explicitly
G.A = ".#.#.####.##.#".padEnd(15, "."); G.A = ".#." + "#.#" + "###" + "#.#" + "#.#";
G.H = "#.#" + "#.#" + "###" + "#.#" + "#.#";
G.M = "#.#" + "###" + "###" + "#.#" + "#.#";
G.W = "#.#" + "#.#" + "###" + "###" + "#.#";
G["."] = "..." + "..." + "..." + "..." + ".#.";
G[","] = "..." + "..." + "..." + ".#." + "#..";

// wide glyphs (5 or 4 columns) where 3 columns cannot read: M, W, N
const WIDE = { M: ["#...#", "##.##", "#.#.#", "#...#", "#...#"], W: ["#...#", "#...#", "#.#.#", "#.#.#", ".#.#."], N: ["#..#", "##.#", "#.##", "#..#", "#..#"] };
const gw = (ch) => (WIDE[ch] ? WIDE[ch][0].length : 3);
export function textWidth(s, scale = 1) { let w = 0; for (const ch of String(s).toUpperCase()) w += (gw(ch) + 1) * scale; return w - scale; }
export function text(ctx, s, x, y, color, scale = 1) {
  ctx.fillStyle = color; let cx = Math.round(x);
  for (const ch0 of String(s).toUpperCase()) {
    if (WIDE[ch0]) { const rows = WIDE[ch0]; rows.forEach((r, ry) => { for (let rx = 0; rx < r.length; rx++) if (r[rx] === "#") ctx.fillRect(cx + rx * scale, Math.round(y) + ry * scale, scale, scale); }); cx += (rows[0].length + 1) * scale; continue; }
    const g = G[ch0] ?? G["?"];
    for (let i = 0; i < 15; i++) if (g[i] === "#") ctx.fillRect(cx + (i % 3) * scale, Math.round(y) + Math.floor(i / 3) * scale, scale, scale);
    cx += 4 * scale;
  }
  return cx - x;
}

export function px(ctx, x, y, c) { ctx.fillStyle = c; ctx.fillRect(x, y, 1, 1); }
export function line(ctx, x0, y0, x1, y1, c) {
  x0 = Math.round(x0); y0 = Math.round(y0); x1 = Math.round(x1); y1 = Math.round(y1);
  const dx = Math.abs(x1 - x0), dy = -Math.abs(y1 - y0), sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1; let e = dx + dy;
  ctx.fillStyle = c;
  for (;;) { ctx.fillRect(x0, y0, 1, 1); if (x0 === x1 && y0 === y1) break; const e2 = 2 * e; if (e2 >= dy) { e += dy; x0 += sx; } if (e2 <= dx) { e += dx; y0 += sy; } }
}

