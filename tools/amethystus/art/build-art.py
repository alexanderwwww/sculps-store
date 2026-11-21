# Builds the office art from Alex's approved images (refs/office-approved.png, refs/spritesheet-approved.png; his, made
# in ChatGPT, approved 2026-11-21). Run: python3 art/build-art.py   (needs Pillow, numpy, scipy)
#  - office-bg.png : the approved office snapped to its pixel grid (1536x1024 -> 384x256, 4x4 box average)
#  - walkers.png   : walk cycles cut from the sheet, background flood-filled away, 4 dirs x 3 frames per character,
#                    halved to the office's pixel scale. Desks without their own sheet character get a hue-shifted one.
import json, colorsys
from PIL import Image
import numpy as np
from scipy import ndimage

HERE = __file__.rsplit('/', 1)[0]
ref = lambda n: f"{HERE}/../refs/{n}"
office = Image.open(ref('office-approved.png')).convert('RGB')
office.resize((384, 256), Image.BOX).save(f"{HERE}/office-bg.png")

sheet = Image.open(ref('spritesheet-approved.png')).convert('RGB')
A = np.asarray(sheet).astype(int)
GROUPS = {'chief': (737, 840), 'whales': (850, 947), 'news': (959, 1057), 'chart': (1070, 1173), 'risk': (1180, 1283), 'size': (1295, 1400), 'grok': (1421, 1531)}
ROWS = {'up': (58, 113), 'down': (116, 171), 'left': (173, 228), 'right': (232, 287)}
CW, CH = 18, 28   # cell in the atlas (office pixels)

def cut(x0, y0, x1, y1):
    reg = A[y0:y1, x0:x1]
    bgmask = np.abs(reg - np.array([254, 254, 254])).sum(2) < 45
    lab, _ = ndimage.label(bgmask)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    outside = np.isin(lab, list(border))
    rgba = np.dstack([reg, np.where(outside, 0, 255)]).astype(np.uint8)
    im = Image.fromarray(rgba, 'RGBA')
    bb = im.getbbox(); im = im.crop(bb)
    w, h = im.size
    small = im.resize((max(1, round(w / 2)), max(1, round(h / 2))), Image.BOX)
    s = np.asarray(small).copy(); s[..., 3] = np.where(s[..., 3] > 110, 255, 0)
    return Image.fromarray(s, 'RGBA')

def shift_hue(im, src_lo, src_hi, dst):
    a = np.asarray(im).copy()
    for y in range(a.shape[0]):
        for x in range(a.shape[1]):
            r, g, b, al = a[y, x]
            if not al: continue
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if s > 0.28 and src_lo <= h * 360 <= src_hi:
                nr, ng, nb = colorsys.hsv_to_rgb(dst / 360, min(1, s * 1.05), v)
                a[y, x, :3] = [round(nr * 255), round(ng * 255), round(nb * 255)]
    return Image.fromarray(a, 'RGBA')

# office desk -> sheet character (+ recolour where the office character has no sheet twin)
CAST = {'chief': ('chief', None), 'scan': ('whales', (30, 70, 24)), 'vet': ('news', None), 'whales': ('whales', None), 'size': ('size', None),
        'social': ('grok', (240, 300, 118)), 'risk': ('risk', None), 'grok': ('grok', None)}
atlas = Image.new('RGBA', (CW * 3 * 4, CH * len(CAST)), (0, 0, 0, 0))
meta = {'cell': [CW, CH], 'dirs': ['up', 'down', 'left', 'right'], 'frames': 3, 'rows': list(CAST)}
for ci, (desk, (src, hue)) in enumerate(CAST.items()):
    gx0, gx1 = GROUPS[src]; fw = (gx1 - gx0) / 3
    for di, (dname, (y0, y1)) in enumerate(ROWS.items()):
        for f in range(3):
            spr = cut(int(gx0 + f * fw), y0, int(gx0 + (f + 1) * fw), y1)
            if hue: spr = shift_hue(spr, *hue)
            w, h = spr.size
            ox = (di * 3 + f) * CW + (CW - w) // 2; oy = ci * CH + (CH - h)
            atlas.alpha_composite(spr, (max(0, ox), max(0, oy)))
atlas.save(f"{HERE}/walkers.png")
json.dump(meta, open(f"{HERE}/walkers.json", 'w'))
print('ok', atlas.size)
