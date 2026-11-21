// Where things are in Alex's approved office (refs/office-approved.png snapped to 384x256, art/office-bg.png).
// Every rectangle is in office pixels, read off the approved picture. Live content is drawn INTO these places.
export const W = 384, H = 256;

// Desks: label as painted on the picture; head = the seated worker's head+shoulders patch (it bobs while typing,
// an empty chair covers it while the worker is away); seat = feet; mons = the two monitor screens (inner, axis-aligned).
export const DESKS = [
  { id: "scan", job: "SCAN", head: [97, 103, 21, 21], seat: [107, 133], mons: [[82, 104, 11, 7], [125, 102, 10, 8]] },
  { id: "vet", job: "VET", head: [185, 106, 21, 20], seat: [195, 135], mons: [[168, 104, 11, 7], [211, 102, 10, 8]] },
  { id: "whales", job: "WHALES", head: [91, 147, 22, 19], seat: [102, 176], mons: [[73, 145, 11, 7], [119, 144, 10, 8]] },
  { id: "size", job: "SIZE", head: [177, 147, 22, 19], seat: [188, 176], mons: [[162, 146, 11, 7], [207, 144, 10, 8]] },
  { id: "social", job: "SOCIAL", head: [271, 148, 22, 18], seat: [282, 176], mons: [[254, 144, 11, 7], [301, 143, 10, 8]] },
  { id: "risk", job: "RISK", head: [72, 189, 22, 19], seat: [83, 218], mons: [[56, 184, 11, 8], [101, 184, 10, 8]] },
  { id: "grok", job: "GROK", head: [289, 188, 22, 19], seat: [300, 218], mons: [[273, 184, 11, 8], null] }, // right monitor: the X screen stays as painted
];
export const CHIEF = { head: [272, 99, 17, 14], hand: [240, 124] };
export const WALL = { x: 122, y: 38, w: 150, h: 44 };          // the big wall screen (inner)
export const TICKER = { x: 75, y: 18, w: 245, h: 12 };          // the ticker strip (inner)
export const STATUS = { x: 132, y: 84, w: 122, h: 9 };          // "LIVE DESK · …" line under the screen
export const MENU = { x: 326, y: 10, w: 56, h: 54 };            // RUN / PAUSE / STOP + Net profit box (outer)
export const DIALOG = { x: 31, y: 222, w: 322, h: 28 };         // the dialogue box (outer)
const HALL_X = 240, HAND_Y = 126;

// Paths: seat -> the corridor in front of the row -> the hall by the chief's desk -> his desk side.
export function layout() {
  return DESKS.map((d, i) => {
    const [sx, sy] = d.seat, cy = sy + 2;
    const route = [{ x: sx, y: cy }, { x: HALL_X, y: cy }, { x: HALL_X, y: HAND_Y + (i % 3) * 4 }, { x: HALL_X + 3, y: HAND_Y + (i % 3) * 4 }];
    return { ...d, seat: { x: sx, y: sy }, route };
  });
}
