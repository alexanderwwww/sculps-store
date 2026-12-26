# Mysterious Archive Black Friday ad: white ground, every piece floating in moving rows, offer type over it.
import glob, math, os, random, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = int(sys.argv[1]), int(sys.argv[2])
OUT = sys.argv[3]
FPS, SEC = 30, 15
D = os.path.dirname(os.path.abspath(__file__))
random.seed(7)
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
SANS = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
SANSB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"

cuts = []
for f in sorted(glob.glob(os.path.join(D, "cut", "*.png"))):
    im = Image.open(f).convert("RGBA")
    if im.getbbox() and im.width > 40 and im.height > 40: cuts.append(im)
random.shuffle(cuts)

ROWS = 5 if H > W * 1.5 else 4
rowh = int(H / ROWS)
item_h = int(rowh * 0.72)

def prep(im):
    s = item_h / max(im.width, im.height) * (1.0 if im.height >= im.width else 0.95)
    im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    # soft contact shadow so pieces sit on the white
    sh = Image.new("RGBA", (im.width + 60, im.height + 60), (0, 0, 0, 0))
    a = im.split()[3].point(lambda v: int(v * 0.18))
    blk = Image.new("RGBA", im.size, (0, 0, 0, 255)); blk.putalpha(a)
    sh.paste(blk, (30, 42), blk)
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    sh.alpha_composite(im, (30, 30))
    return sh

rows = []
per = math.ceil(len(cuts) / ROWS)
for r in range(ROWS):
    items = [prep(c) for c in cuts[r * per:(r + 1) * per]] or [prep(cuts[0])]
    gap = int(W * 0.04)
    strip_w = sum(i.width + gap for i in items)
    items = items + items; strip_w *= 2            # two copies: shifting by half the strip loops seamlessly
    while strip_w < W * 2.2:
        items = items + items; strip_w *= 2
    strip = Image.new("RGBA", (strip_w, rowh), (0, 0, 0, 0))
    x = 0
    for it in items:
        strip.alpha_composite(it, (x, (rowh - it.height) // 2)); x += it.width + gap
    speed = (70 + 25 * r) * (1 if r % 2 == 0 else -1) * W / 1080
    rows.append((strip, strip_w, speed))

logo = Image.open(os.path.join(D, "logo.png")).convert("RGBA")
lw = int(W * 0.62); logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)

def ease(t): return 0 if t <= 0 else 1 if t >= 1 else t * t * (3 - 2 * t)
def win(t, a, b, f=0.35): return min(ease((t - a) / f), ease((b - t) / f))

def font(p, s): return ImageFont.truetype(p, int(s))
def ctext(dr, y, txt, fnt, fill, track=0):
    if track:
        ws = [dr.textlength(ch, font=fnt) for ch in txt]; tw = sum(ws) + track * (len(txt) - 1); x = (W - tw) / 2
        for ch, w in zip(txt, ws): dr.text((x, y), ch, font=fnt, fill=fill); x += w + track
    else:
        tw = dr.textlength(txt, font=fnt); dr.text(((W - tw) / 2, y), txt, font=fnt, fill=fill)

U = W / 1080
f_bf = font(SERIF, 150 * U); f_k = font(SANS, 30 * U); f_big = font(SERIF, 190 * U); f_mid = font(SANSB, 40 * U); f_code = font(SANSB, 54 * U); f_url = font(SANS, 34 * U)

def panel(alpha):
    # a white card over the moving wall so the type reads, like a gallery label
    p = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(p)
    ph = int(H * 0.36); y0 = (H - ph) // 2
    d.rectangle([0, y0, W, y0 + ph], fill=(255, 255, 255, int(236 * alpha)))
    d.line([0, y0, W, y0], fill=(0, 0, 0, int(40 * alpha)), width=1); d.line([0, y0 + ph, W, y0 + ph], fill=(0, 0, 0, int(40 * alpha)), width=1)
    return p, y0, ph

def layer(t):
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); a_all = 0
    scenes = [(0.6, 4.6), (4.9, 8.4), (8.7, 11.6), (11.9, 15.2)]
    for i, (a, b) in enumerate(scenes):
        al = win(t, a, b)
        if al <= 0: continue
        p, y0, ph = panel(al); L.alpha_composite(p); a_all = max(a_all, al)
        T = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(T); k = (0, 0, 0, 255); g = (110, 110, 110, 255)
        cy = y0 + ph / 2
        if i == 0:
            ctext(d, cy - 150 * U, "MYSTERIOUS ARCHIVE · NEW YORK", f_k, g, 6 * U)
            ctext(d, cy - 95 * U, "BLACK", f_bf, k, 10 * U); ctext(d, cy + 50 * U, "FRIDAY", f_bf, k, 10 * U)
        elif i == 1:
            ctext(d, cy - 175 * U, "EVERYTHING", f_k, g, 8 * U)
            ctext(d, cy - 135 * U, "25% OFF", f_big, k, 4 * U)
            ctext(d, cy + 85 * U, "CODE  CHROMEFRIDAY", f_code, k, 6 * U)
        elif i == 2:
            ctext(d, cy - 175 * U, "BUY ANY 2 PIECES", f_k, g, 8 * U)
            ctext(d, cy - 135 * U, "50% OFF", f_big, k, 4 * U)
            ctext(d, cy + 85 * U, "YOUR WHOLE ORDER", f_mid, k, 6 * U)
        else:
            T.alpha_composite(logo, ((W - logo.width) // 2, int(cy - logo.height * 0.72)))
            ctext(d, cy + 70 * U, "MYSTERIOUSARCHIVE.COM", f_url, k, 5 * U)
            ctext(d, cy + 125 * U, "ENDS MONDAY", f_k, g, 8 * U)
        T.putalpha(T.split()[3].point(lambda v, al=al: int(v * al))); L.alpha_composite(T)
    return L, a_all

ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
for n in range(FPS * SEC):
    t = n / FPS
    fr = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    slow = 1 - 0.55 * ease((t - 12) / 2)               # the wall eases down for the end card
    for r, (strip, sw, sp) in enumerate(rows):
        off = (t * sp * slow) % sw
        x = -off if sp > 0 else -(sw - off)
        y = r * rowh
        xx = int(-((t * abs(sp) * slow) % (sw / 2))) if sp > 0 else int(-(sw / 2) + ((t * abs(sp) * slow) % (sw / 2)))
        fr.alpha_composite(strip, (xx, y))
    L, _ = layer(t); fr.alpha_composite(L)
    ff.stdin.write(fr.convert("RGB").tobytes())
    if n in (int(2.5 * FPS), int(6.5 * FPS), int(10 * FPS), int(14 * FPS)): fr.convert("RGB").save(OUT.replace(".mp4", f"-f{n}.jpg"), quality=85)
ff.stdin.close(); ff.wait()
print("done", OUT)
