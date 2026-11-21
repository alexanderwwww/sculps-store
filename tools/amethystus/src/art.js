// Original pixel art for amethystus, drawn in code. Nothing here is traced or copied from any game.
// Palette: warm wood, plum walls, amethyst accents; one blue for the prediction line.
export const PAL = {
  ink: "#24182a", ink2: "#3a2742",
  wallTop: "#3d2b47", wall: "#5b3f66", wallLine: "#4e3659", wallLight: "#6c4d78", wains: "#43304d", trim: "#d6a85c", trimDark: "#a87b3c", base: "#2b1d31",
  floor1: "#b98656", floor2: "#ab7a4c", floor3: "#9c6c42", floorLine: "#7d5434", floorHi: "#cd9a68",
  rug: "#6e4596", rug2: "#8a5cb8", rugB: "#4d2e6e", rugHi: "#b48ad9",
  deskTop: "#e0bb8a", deskTop2: "#cfa575", deskFront: "#99673f", deskFront2: "#7f5232", deskShadow: "#5e3c26", drawer: "#b07a4b",
  mon: "#2f2a3a", mon2: "#4a4358", screen: "#121626", screen2: "#1b2136", glow: "#2c3f66",
  green: "#5fd48a", red: "#ef6a5a", blue: "#2f9bff", gold: "#f2c14e", amber: "#f4a640", white: "#fff4e0", grey: "#8f879c", dim: "#5d566b",
  leaf1: "#2f7a43", leaf2: "#4fa65a", leaf3: "#7cc96c", pot: "#b85a3c", pot2: "#8f4129",
  couch: "#c8643f", couch2: "#e08356", couch3: "#9b4a2d",
  metal: "#3a3f4e", metal2: "#545b6e", metal3: "#6f7790",
  chair: "#5a3778", chair2: "#7b4fa0", chairDark: "#3c2352",
  leather: "#4a2733", leather2: "#6b3a48",
  shadow: "rgba(30,14,30,0.28)",
  skyNight: "#1a2347", skyNight2: "#25306a", skyDay: "#8cc8f0", skyDay2: "#b8e0f8", skyDusk: "#e08a6a",
};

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

export function textWidth(s, scale = 1) { return String(s).length * 4 * scale - scale; }
export function text(ctx, s, x, y, color, scale = 1) {
  ctx.fillStyle = color; let cx = Math.round(x);
  for (const ch0 of String(s).toUpperCase()) {
    const g = G[ch0] ?? G["?"];
    for (let i = 0; i < 15; i++) if (g[i] === "#") ctx.fillRect(cx + (i % 3) * scale, Math.round(y) + Math.floor(i / 3) * scale, scale, scale);
    cx += 4 * scale;
  }
  return cx - x;
}

// ---------- characters: 12 x 16, letters map to the character's own colours ----------
// o outline, h hair, H hair shade, s skin, S skin shade, e eye, c shirt, C shirt shade, p pants, k shoes, t tie/accent
const FRONT = [
  "...oooooo...", "..ohhhhhho..", ".ohhhhhhhho.", ".ohssssssho.", ".osesssseso.", ".osssssssso.", "..oSssssSo..", "....oSSo....",
  "..occttcco..", ".occcttcccо.", ".ocCcttcCco.", ".osCcccccso.", "..oppppppo..", "..oppooppo..", "..oppooppo..", "..okkookko..",
];
const FRONT_B = FRONT.slice(0, 13).concat(["..oppooppo..", "..okkooppo..", "...oo.okko.."]);
const BACK = [
  "...oooooo...", "..ohhhhhho..", ".ohhhhhhhho.", ".ohhhhhhhho.", ".ohhHhhHhho.", ".oHhhhhhhHo.", "..oHHHHHHo..", "....oSSo....",
  "..occccccо..", ".occccccccо.", ".ocCccccCco.", ".osCccccCso.", "..oppppppo..", "..oppooppo..", "..oppooppo..", "..okkookko..",
];
const BACK_B = BACK.slice(0, 13).concat(["..oppooppo..", "..okkooppo..", "...oo.okko.."]);
const SIDE = [
  "...ooooo....", "..ohhhhho...", ".ohhhhhhho..", ".ohhhsssso..", ".ohhhsseso..", ".ohhsssssso.", "..ohSssso...", "....oSSo....",
  "...occcco...", "...occcco...", "...ocCsco...", "...occcco...", "...oppppo...", "...oppppo...", "...oppppo...", "...okkkko...",
];
const SIDE_B = SIDE.slice(0, 13).concat(["..opo.opo...", "..opo.opo...", "..oko..oko.."]);
export const SPRITES = { down: [FRONT, FRONT_B], up: [BACK, BACK_B], right: [SIDE, SIDE_B] };

export function drawGrid(ctx, grid, x, y, colors, flip = false, rows = grid.length) {
  const w = grid[0].length;
  for (let r = 0; r < rows; r++) {
    const row = grid[r];
    for (let c = 0; c < w; c++) {
      let ch = row[c]; if (ch === "о") ch = "o"; // tolerate a look-alike letter
      if (ch === "." || ch === " ") continue;
      const col = colors[ch]; if (!col) continue;
      ctx.fillStyle = col; ctx.fillRect(Math.round(x) + (flip ? w - 1 - c : c), Math.round(y) + r, 1, 1);
    }
  }
}

export function charColors(look) {
  return { o: PAL.ink, h: look.hair, H: look.hair2, s: look.skin, S: look.skin2, e: PAL.ink, c: look.shirt, C: look.shirt2, p: look.pants, k: PAL.ink2, t: look.tie || look.shirt };
}

// ---------- props ----------
export function box(ctx, x, y, w, h, fill, line = PAL.ink) {
  ctx.fillStyle = line; ctx.fillRect(x, y, w, h);
  ctx.fillStyle = fill; ctx.fillRect(x + 1, y + 1, w - 2, h - 2);
}
export function px(ctx, x, y, c) { ctx.fillStyle = c; ctx.fillRect(x, y, 1, 1); }
export function line(ctx, x0, y0, x1, y1, c) {
  x0 = Math.round(x0); y0 = Math.round(y0); x1 = Math.round(x1); y1 = Math.round(y1);
  const dx = Math.abs(x1 - x0), dy = -Math.abs(y1 - y0), sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1; let e = dx + dy;
  ctx.fillStyle = c;
  for (;;) { ctx.fillRect(x0, y0, 1, 1); if (x0 === x1 && y0 === y1) break; const e2 = 2 * e; if (e2 >= dy) { e += dy; x0 += sx; } if (e2 <= dx) { e += dx; y0 += sy; } }
}

const PLANT = [
  "......ll......", "....l.LL.l....", "...lLlLLlLl...", "..lLLlLLlLLl..", ".lLlllLLlllLl.", "lLl.lLLLLl.lLl", ".l.lLLlLLLl.l.",
  "..lLl.lL.lLl..", ".lL..lLLl..Ll.", "..l..lLLl..l..", "....ooooooo...", "...oppppppppo..", "...oPppppppPo..", "....oPpppPo...", "....oPPPPPo...", ".....ooooo....",
];
export function plant(ctx, x, y, sway = 0) {
  const leaves = { l: PAL.leaf1, L: PAL.leaf2 };
  drawGrid(ctx, PLANT.slice(0, 10), x + sway, y, leaves);
  for (const [xx, yy] of [[6, 2], [3, 4], [9, 5], [6, 6]]) px(ctx, x + xx + sway, y + yy, PAL.leaf3);
  drawGrid(ctx, PLANT.slice(10).map((r) => r.slice(0, 14)), x, y + 10, { o: PAL.ink, p: PAL.pot, P: PAL.pot2 });
}

// The amethyst crystal mark (original): three facets, two highlights.
const CRYSTAL = [
  "....oo....", "...oLLo...", "..oLlLDo..", ".oLlLLDDo.", ".oLlLLDDo.", ".olLLLDDo.", ".olLLLDDo.", "..olLLDo..", "...olDo...", "....oo....",
];
export function crystal(ctx, x, y) { drawGrid(ctx, CRYSTAL, x, y, { o: PAL.ink, L: PAL.rug2, l: PAL.rugHi, D: PAL.rug }); }
