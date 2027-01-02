# Builds the v2 art (three rooms) from Alex's ChatGPT images in refs/v2 (all 1536x1024). Run from anywhere:
#   python3 art/build-art-v2.py        (needs Pillow, numpy, scipy)
# Every room is snapped to 768x512 (half of the source: the images' own pixel grid is ~2 source px, so this keeps their
# detail; the old 384x256 snap smeared the marble). The game logic stays in 384x256 "units" (1 unit = 2 art px).
# Outputs in art/v2/:
#   office.png radar.png home.png        the three rooms (768x512)
#   plates.png + plates.json              empty-seat patches for the 7 desks and the CHIEF (Alex away from his desk)
#   walkers.png + walkers.json            office walk cycles (office-sheet-v2.png), 4 dirs x 3 frames, cell 36x56 art px
#   people.png + people.json              ALEX and PERLA (alex-perla-sprites.png): walks, stretch, couch, kiss, smoking,
#                                         bed heads; analysts (refs/spritesheet-approved idle backs); props (bag, food)
#   cam.png + cam.json                    close-ups for the CAM window (TikTok, vanity, smoking, kiss) at half source size
import json, colorsys, os
from PIL import Image
import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, '..', 'refs')
OUT = os.path.join(HERE, 'v2'); os.makedirs(OUT, exist_ok=True)
ref = lambda *p: os.path.join(REF, *p)
out = lambda n: os.path.join(OUT, n)

# ---------------- rooms ----------------
ROOMS = {'office': 'office-v2.png', 'radar': 'radar-room.png', 'home': 'house-map-purple.png'}
for name, f in ROOMS.items():
    Image.open(ref('v2', f)).convert('RGB').resize((768, 512), Image.BOX).save(out(f'{name}.png'))

# ---------------- empty seats (plates) ----------------
# R = the worker's head and shoulders (units), erased by blending each row between the pixels just left and right of it
# (rows are horizontal features here: desk rim, desk top, panel). K = parts of R that stay as painted (the chair back
# below the rim, the CHIEF's laptop). The CHIEF's chair is tufted leather, so his patch is mirrored from both sides.
DESKS = {  # id: (R, K)
    'scan':   ([94, 107, 19, 19], [98.5, 121.5, 11.5, 4.5]),
    'vet':    ([175, 108, 19.5, 18], [179.5, 121.5, 11, 4.5]),
    'whales': ([90.5, 147, 20.5, 18], [95, 161, 11.5, 4]),
    'size':   ([178, 147, 19.5, 18], [182, 161, 11.5, 4]),
    'social': ([271, 147, 19.5, 18], [275, 161, 11.5, 4]),
    'risk':   ([76.5, 187, 19, 19], [80.5, 201, 11, 5]),
    'grok':   ([287.5, 187, 19.5, 19], [291.5, 201, 11.5, 5]),
}
CHIEF_R, CHIEF_K = [265.5, 98.5, 19, 18.5], [270, 113.5, 16.5, 3.5]
office = np.asarray(Image.open(out('office.png')).convert('RGB')).astype(float)
px = lambda v: int(round(v * 2))

def plate_rows(img, R, K):
    x, y, w, h = map(px, R); p = img[y:y + h, x:x + w].copy()
    L, Rr = img[y:y + h, x - 1], img[y:y + h, x + w]
    for c in range(w):
        t = (c + 1) / (w + 1); p[:, c] = L * (1 - t) + Rr * t
    if K: keep(p, img, x, y, w, h, K)
    return p

def keep(p, img, x, y, w, h, K):  # restore K (clipped to the patch) from the painting
    kx, ky, kw, kh = map(px, K); x0, y0, x1, y1 = max(kx, x), max(ky, y), min(kx + kw, x + w), min(ky + kh, y + h)
    p[y0 - y:y1 - y, x0 - x:x1 - x] = img[y0:y1, x0:x1]

def plate_mirror(img, R, K):
    x, y, w, h = map(px, R); p = img[y:y + h, x:x + w].copy(); half = w // 2
    for c in range(w):
        p[:, c] = img[y:y + h, x - 1 - c] if c < half else img[y:y + h, x + w + (w - 1 - c)]
    keep(p, img, x, y, w, h, K)
    return p

plates = {d: plate_rows(office, R, K) for d, (R, K) in DESKS.items()}
plates['chief'] = plate_mirror(office, CHIEF_R, CHIEF_K)
pw = sum(p.shape[1] for p in plates.values()) + len(plates); ph = max(p.shape[0] for p in plates.values())
atlas = Image.new('RGB', (pw, ph)); meta = {}; cx = 0
for d, p in plates.items():
    R = DESKS[d][0] if d in DESKS else CHIEF_R
    atlas.paste(Image.fromarray(np.clip(p, 0, 255).astype(np.uint8)), (cx, 0))
    meta[d] = {'x': px(R[0]) / 2, 'y': px(R[1]) / 2, 'w': p.shape[1], 'h': p.shape[0], 'sx': cx}
    cx += p.shape[1] + 1
atlas.save(out('plates.png')); json.dump(meta, open(out('plates.json'), 'w'))

# ---------------- cutting sprites off a white sheet ----------------
def cut(A, box, tol=45, bg=(254, 254, 254), fringe=2):
    x0, y0, x1, y1 = box; reg = A[y0:y1, x0:x1]
    bgm = np.abs(reg - np.array(bg)).sum(2) < tol
    lab, _ = ndimage.label(bgm)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    outside = np.isin(lab, list(border))
    lum = reg.mean(2)
    for _ in range(fringe):  # light anti-aliased pixels touching the background would show as white halos
        edge = ndimage.binary_dilation(outside) & ~outside & (lum > 185)
        outside |= edge
    im = Image.fromarray(np.dstack([reg, np.where(outside, 0, 255)]).astype(np.uint8), 'RGBA')
    bb = im.getbbox(); return im.crop(bb)

def shrink(im, s):
    w, h = im.size; nw, nh = max(1, round(w * s)), max(1, round(h * s))
    a = im.convert('RGBa').resize((nw, nh), Image.BOX).convert('RGBA')
    q = np.asarray(a).copy(); q[..., 3] = np.where(q[..., 3] > 120, 255, 0)
    return Image.fromarray(q, 'RGBA')

def recolor(im, lo, hi, dst=None, sat=None, val=None):
    a = np.asarray(im).copy()
    for y in range(a.shape[0]):
        for x in range(a.shape[1]):
            r, g, b, al = a[y, x]
            if not al: continue
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if s > 0.25 and lo <= h * 360 <= hi:
                nh = (dst / 360) if dst is not None else h
                ns = s if sat is None else s * sat
                nv = v if val is None else min(1, v * val)
                nr, ng, nb = colorsys.hsv_to_rgb(nh, ns, nv); a[y, x, :3] = [round(nr * 255), round(ng * 255), round(nb * 255)]
    return Image.fromarray(a, 'RGBA')

class Atlas:
    """Packs RGBA frames into rows; every frame records its anchor (bottom-centre) so the page draws feet on the floor."""
    def __init__(self, width): self.W, self.rows, self.meta, self.x, self.y, self.rh = width, [], {}, 0, 0, 0; self.items = []
    def add(self, key, im, anchor=None):
        w, h = im.size
        if self.x + w > self.W: self.x, self.y, self.rh = 0, self.y + self.rh + 1, 0
        self.items.append((im, self.x, self.y))
        ax, ay = anchor if anchor else (w / 2, h)
        self.meta[key] = [self.x, self.y, w, h, round(ax, 1), round(ay, 1)]
        self.x += w + 1; self.rh = max(self.rh, h)
    def save(self, name):
        H = self.y + self.rh; img = Image.new('RGBA', (self.W, H), (0, 0, 0, 0))
        for im, x, y in self.items: img.alpha_composite(im, (x, y))
        img.save(out(name + '.png')); json.dump(self.meta, open(out(name + '.json'), 'w'), separators=(',', ':'))
        return img.size

# ---------------- office walkers (office-sheet-v2.png), same cast as v1 ----------------
sheet = np.asarray(Image.open(ref('v2', 'office-sheet-v2.png')).convert('RGB')).astype(int)
GROUPS = {'chief': (738, 838), 'whales': (852, 946), 'news': (961, 1056), 'chart': (1071, 1172), 'risk': (1181, 1282), 'size': (1295, 1398), 'grok': (1420, 1530)}
ROWS = {'up': (62, 113), 'down': (119, 170), 'left': (175, 226), 'right': (233, 285)}
CAST = {'chief': ('chief', None), 'scan': ('whales', (30, 70, 24)), 'vet': ('news', None), 'whales': ('whales', None), 'size': ('size', None),
        'social': ('grok', (240, 300, 118)), 'risk': ('risk', None), 'grok': ('grok', None), 'courier': ('chart', None)}
CW, CH = 36, 56
wk = Image.new('RGBA', (CW * 12, CH * len(CAST)), (0, 0, 0, 0))
for ci, (who, (src, hue)) in enumerate(CAST.items()):
    gx0, gx1 = GROUPS[src]; fw = (gx1 - gx0) / 3
    for di, (dname, (y0, y1)) in enumerate(ROWS.items()):
        for f in range(3):
            spr = cut(sheet, (int(gx0 + f * fw), y0, int(gx0 + (f + 1) * fw), y1), fringe=1)
            if hue: spr = recolor(spr, hue[0], hue[1], hue[2])
            w, h = spr.size
            if w > CW or h > CH: spr = spr.resize((min(w, CW), min(h, CH)), Image.NEAREST); w, h = spr.size
            wk.alpha_composite(spr, ((di * 3 + f) * CW + (CW - w) // 2, ci * CH + (CH - h)))
wk.save(out('walkers.png'))
json.dump({'cell': [CW, CH], 'dirs': ['up', 'down', 'left', 'right'], 'frames': 3, 'rows': list(CAST)}, open(out('walkers.json'), 'w'))

# ---------------- ALEX and PERLA (alex-perla-sprites.png) ----------------
AP = np.asarray(Image.open(ref('v2', 'alex-perla-sprites.png')).convert('RGB')).astype(int)
S_MAP = 0.252   # walk frames are ~222 px tall -> 56 art px = 28 units, the height of a person next to these rooms' doors
people = Atlas(1024)
WALK = {
    'alex': {'up': [(56, 9, 161, 236), (181, 9, 286, 236), (304, 9, 409, 236)],
             'down': [(476, 7, 580, 234), (588, 7, 683, 234), (690, 7, 788, 234)],
             'right': [(836, 12, 942, 228), (954, 12, 1050, 228), (1060, 12, 1158, 228)]},
    'perla': {'up': [(61, 258, 154, 489), (179, 258, 271, 489), (292, 258, 385, 489)],
              'down': [(481, 258, 574, 489), (583, 258, 674, 489), (688, 258, 779, 489)],
              'left': [(838, 268, 936, 486), (945, 268, 1042, 486), (1049, 268, 1137, 486)],
              'right': [(1221, 266, 1315, 487), (1316, 266, 1409, 487), (1416, 266, 1514, 487)]},
}
for who, dirs in WALK.items():
    for d, boxes in dirs.items():
        for i, b in enumerate(boxes):
            im = shrink(cut(AP, b), S_MAP); people.add(f'{who}.{d}.{i}', im)
            if who == 'alex' and d == 'right': people.add(f'alex.left.{i}', im.transpose(Image.FLIP_LEFT_RIGHT))  # his sheet has two right-facing groups
# Perla standing / stretching (front-facing, drawn a little larger on the sheet: same on-screen height as her walk)
for i, b in enumerate([(428, 772, 526, 1023), (563, 754, 665, 1023)]):
    people.add(f'perla.stretch.{i}', shrink(cut(AP, b), 0.223))
# the couple on the couch from behind (2) and kissing (2): same scale as the walks
for i, b in enumerate([(596, 551, 815, 710), (829, 552, 1041, 708), (1056, 555, 1280, 707), (1299, 556, 1529, 706)]):
    people.add(f'couple.{i}', shrink(cut(AP, b), S_MAP))
# ALEX smoking (4): at his desk he is a bust behind the laptop, same scale (his head = the painted CHIEF's head)
SMOKE = [(3, 519, 143, 711), (144, 519, 276, 711), (277, 519, 418, 711), (418, 530, 563, 710)]
for i, b in enumerate(SMOKE): people.add(f'smoke.{i}', shrink(cut(AP, b), 0.25))
# heads on the pillows (sleep): the top of their front-facing frame
for who, b in (('alex', (476, 7, 580, 234)), ('perla', (481, 258, 574, 489))):
    full = cut(AP, b); w, h = full.size; head = full.crop((0, 0, w, int(h * 0.36)))
    people.add(f'{who}.head', shrink(head, S_MAP))
# radar analysts: seated from behind (v1 sheet idle frames, the only backs on any sheet), person only (the radar room
# paints its own chairs), recoloured so they are not mistaken for the office desks' people
V1 = np.asarray(Image.open(ref('spritesheet-approved.png')).convert('RGB')).astype(int)
a1 = cut(V1, (504, 60, 574, 121)); a1 = recolor(a1, 180, 230, None, sat=0.15, val=1.25)          # SIZE -> silver hair
a2 = cut(V1, (222, 60, 288, 121)); a2 = recolor(a2, 290, 345, 8, sat=1.0)                          # NEWS -> red hair
for i, a in enumerate((a1, a2)):
    w, h = a.size; people.add(f'analyst.{i}', shrink(a.crop((0, 0, w, int(h * 0.7))), 0.62))
# props: the delivery bag and the food that appears on the coffee table (house-props.png)
HP = np.asarray(Image.open(ref('v2', 'house-props.png')).convert('RGB')).astype(int)
PROPS = {'bag': ((962, 938, 1024, 1008), 0.3), 'strawberries': ((643, 943, 718, 1002), 0.34), 'hearts': ((883, 943, 952, 1003), 0.32),
         'popcorn': ((563, 858, 634, 930), 0.36), 'cake': ((638, 864, 708, 930), 0.32), 'cocoa': ((570, 945, 632, 1005), 0.3)}
for k, (b, s) in PROPS.items(): people.add(f'prop.{k}', shrink(cut(HP, b, bg=(253, 253, 253)), s))
# the food that gets delivered (SNACKS & FOOD on house-props-labeled.png): boxes found on the sheet, scaled so a pizza
# box is about the size of the coffee table's own popcorn bowl
LP = np.asarray(Image.open(ref('v2', 'house-props-labeled.png')).convert('RGB')).astype(int)
FOOD = {'pizza': ((12, 787, 114, 881), 0.3), 'bbq': ((111, 788, 210, 856), 0.3), 'fries': ((219, 794, 258, 840), 0.3), 'bowl': ((267, 794, 336, 843), 0.3),
        'popcorn': ((345, 787, 406, 852), 0.3), 'chips': ((416, 788, 521, 846), 0.28), 'cookies': ((531, 792, 598, 841), 0.3), 'donuts': ((607, 788, 672, 837), 0.3),
        'brownies': ((680, 787, 739, 843), 0.3), 'sodas': ((19, 890, 112, 933), 0.28), 'candy': ((276, 855, 357, 924), 0.28), 'candyjar': ((367, 863, 411, 919), 0.3),
        'charcuterie': ((421, 852, 551, 924), 0.3), 'pretzels': ((560, 853, 591, 919), 0.3), 'nuts': ((596, 877, 643, 919), 0.3), 'cocoa': ((648, 855, 746, 918), 0.28)}
for k, (b, s) in FOOD.items(): people.add(f'food.{k}', shrink(cut(LP, b, fringe=1), s))
print('people', people.save('people'))

# ---------------- CAM close-ups (half source size) ----------------
cam = Atlas(1024)
CAMS = {'tiktok': [(28, 787, 191, 998), (210, 787, 369, 998)],
        'vanity': [(726, 789, 912, 988), (927, 790, 1115, 988), (1128, 792, 1316, 991), (1326, 791, 1520, 991)],
        'smoke': SMOKE, 'kiss': [(1056, 555, 1280, 707), (1299, 556, 1529, 706)], 'couple': [(596, 551, 815, 710), (829, 552, 1041, 708)]}
for k, boxes in CAMS.items():
    for i, b in enumerate(boxes): cam.add(f'{k}.{i}', shrink(cut(AP, b), 0.5))
print('cam', cam.save('cam'))
print('ok')
