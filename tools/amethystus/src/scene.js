// Where things are in Alex's v2 office (refs/v2/office-v2.png snapped to 768x512 = art/v2/office.png). Every place is
// in office "units" (384x256, 1 unit = 2 art px), read off the picture. Live content is drawn INTO these places.
export const W = 384, H = 256;

// Desks: label as painted on the picture; head = the seated worker's head+shoulders patch (it bobs while typing; an
// empty-seat plate from art/v2/plates.png covers it while the worker is away); seat = feet when they stand up;
// mons = the two monitor screens as quads [top-left, top-right, bottom-right, bottom-left] (they are angled);
// hit = where a click makes that worker speak.
export const DESKS = [
  { id: "scan", job: "SCAN", head: [94, 107, 19, 19], seat: [103.5, 134], hit: [72, 94, 60, 40],
    mons: [[[76, 105.5], [88.5, 101], [88.5, 111.5], [76, 114.5]], [[116.5, 101], [128.5, 105], [128.5, 114.5], [116.5, 112]]] },
  { id: "vet", job: "VET", head: [175, 108, 19.5, 18], seat: [184.5, 134], hit: [154, 94, 60, 40],
    mons: [[[157.5, 105.5], [170, 101], [170, 112], [157.5, 115]], [[198, 101], [210.5, 105.5], [210.5, 114.5], [198, 112]]] },
  { id: "whales", job: "WHALES", head: [90.5, 147, 20.5, 18], seat: [101, 172], hit: [66, 133, 66, 39],
    mons: [[[71.5, 144], [84.5, 140], [84.5, 150], [71.5, 153]], [[115.5, 140], [128, 144.5], [128, 152], [115.5, 149.5]]] },
  { id: "size", job: "SIZE", head: [178, 147, 19.5, 18], seat: [188, 172], hit: [155, 133, 63, 39],
    mons: [[[160, 144], [172, 140], [172, 150.5], [160, 153]], [[201, 140], [213.5, 144.5], [213.5, 152], [201, 149.5]]] },
  { id: "social", job: "SOCIAL", head: [271, 147, 19.5, 18], seat: [280.5, 172], hit: [247, 136, 66, 36],
    mons: [[[251, 144], [264, 140], [264, 150.5], [251, 153]], [[295, 140], [309, 144.5], [309, 152.5], [295, 150]]] },
  { id: "risk", job: "RISK", head: [76.5, 187, 19, 19], seat: [85.5, 212], hit: [52, 173, 66, 39],
    mons: [[[57.5, 183], [70, 179], [70, 190.5], [57.5, 193.5]], [[100.5, 180.5], [113.5, 185], [113.5, 193], [100.5, 190.5]]] },
  { id: "grok", job: "GROK", head: [287.5, 187, 19.5, 19], seat: [297, 212], hit: [262, 173, 70, 39],
    mons: [[[267.5, 184], [280, 180.5], [280, 191], [267.5, 193.5]], null] }, // right monitor: the X screen stays as painted
];
// The CHIEF (Alex): head = his patch behind the laptop; hand = where notes are handed over (left end of his desk);
// side = where Alex stands when he gets up (right of the desk, by the lamp); visit = where Perla stands to see him.
export const CHIEF = { head: [266, 99, 18, 18], laptop: [270, 113.5, 16.5, 10], hand: [229, 124], led: [277.5, 116], ashtray: [246, 115] };
export const WALL = { x: 118, y: 36, w: 157, h: 44 };          // the big wall screen (inner; its corners carry ornaments)
export const TICKER = { x: 73, y: 19, w: 246, h: 9 };           // the ticker strip (inner)
export const STATUS = { x: 132, y: 84, w: 116, h: 8 };          // "LIVE DESK · …" line under the screen
export const MENU = { x: 324.5, y: 11.5, w: 53, h: 52.5 };      // RUN / PAUSE / STOP + Net profit box (outer)
export const DIALOG = { x: 30, y: 222, w: 323, h: 28 };         // the dialogue box (outer)

// Paths: seat -> the corridor in front of the row -> the aisle beside the chief's desk -> his desk's left end.
// Row 3 (RISK, GROK) uses the gap between the lounge chair and the GROK desk to reach the aisle.
const AISLE_X = 226;
export function layout() {
  return DESKS.map((d, i) => {
    const [sx, sy] = d.seat, cy = sy + 2, row3 = sy > 200, hy = CHIEF.hand[1] + (i % 3) * 3;
    const route = [{ x: sx, y: cy }];
    if (row3) route.push({ x: 253, y: cy }, { x: 253, y: 174 }, { x: AISLE_X, y: 174 });
    else route.push({ x: AISLE_X, y: cy });
    route.push({ x: AISLE_X, y: hy }, { x: CHIEF.hand[0], y: hy });
    return { ...d, seat: { x: sx, y: sy }, route };
  });
}
