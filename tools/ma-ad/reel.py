# Mysterious Archive Black Friday reel from Alex's clean panels (catalogue/mysterious-archive/reel-panels).
# White ground, each panel slowly pushes in, crossfades; offer type sits in the white above and below.
# usage: python3 reel.py W H out.mp4
import os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

W, H, OUT = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
FPS = 30
ROOT = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(ROOT, "..", "..", "catalogue", "mysterious-archive", "reel-panels")
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
SANS = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
SANSB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
U = W / 1080
band = int(H * (0.17 if H / W > 1.5 else 0.13))           # white space for type above and below

def fit(name):
    im = Image.open(os.path.join(P, name)).convert("RGB")
    s = min(W / im.width, (H - 2 * band) / im.height)
    return im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)

panels = {n: fit(n) for n in ("1-grid.jpg", "2-belts-a.jpg", "3-belts-b.jpg", "4-belts-c.jpg")}
# (start, end, panel, top line, top style, bottom line, bottom style)
SC = [
    (0.0, 3.6, "1-grid.jpg", "BLACK FRIDAY", "big", "THE ARCHIVE · NEW YORK", "small"),
    (3.6, 7.2, "2-belts-a.jpg", "25% OFF EVERYTHING", "mid", "CODE  CHROMEFRIDAY", "code"),
    (7.2, 10.8, "3-belts-b.jpg", "BUY ANY 2 PIECES", "mid", "50% OFF YOUR WHOLE ORDER", "code"),
    (10.8, 14.4, "4-belts-c.jpg", "BLACK FRIDAY", "mid", "ENDS MONDAY", "small"),
    (14.4, 18.0, "1-grid.jpg", "25% OFF  ·  2 PIECES 50% OFF", "code", "MYSTERIOUSARCHIVE.COM", "url"),
]
SEC = SC[-1][1]
FONTS = {"big": ImageFont.truetype(SERIF, int(118 * U)), "mid": ImageFont.truetype(SERIF, int(78 * U)),
         "code": ImageFont.truetype(SANSB, int(40 * U)), "small": ImageFont.truetype(SANS, int(30 * U)), "url": ImageFont.truetype(SANS, int(36 * U))}
TRACK = {"big": 8, "mid": 3, "code": 6, "small": 8, "url": 5}

def ease(t): return 0 if t <= 0 else 1 if t >= 1 else t * t * (3 - 2 * t)

def text(dr, cy, s, style, alpha):
    f = FONTS[style]; tr = TRACK[style] * U
    ws = [dr.textlength(c, font=f) for c in s]; tw = sum(ws) + tr * (len(s) - 1)
    asc, desc = f.getmetrics(); x = (W - tw) / 2; y = cy - (asc + desc) / 2
    col = (0, 0, 0, int(255 * alpha)) if style != "small" else (110, 110, 110, int(255 * alpha))
    for c, w in zip(s, ws): dr.text((x, y), c, font=f, fill=col); x += w + tr

def scene_frame(sc, t):
    a, b, name, top, ts, bot, bs = sc
    k = (t - a) / (b - a)
    im = panels[name]; z = 1.0 + 0.06 * k                  # slow push-in
    zi = im.resize((int(im.width * z), int(im.height * z)), Image.BILINEAR)
    cw, ch = im.width, im.height
    zi = zi.crop(((zi.width - cw) // 2, (zi.height - ch) // 2, (zi.width - cw) // 2 + cw, (zi.height - ch) // 2 + ch))
    fr = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    fr.paste(zi, ((W - cw) // 2, (H - ch) // 2))
    T = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(T)
    ta = ease((t - a - 0.25) / 0.5) * (1 - ease((t - b + 0.45) / 0.35))
    py0 = (H - ch) // 2
    text(d, py0 / 2 + 6 * U * (1 - ta), top, ts, ta)
    text(d, H - py0 / 2 - 6 * U * (1 - ta), bot, bs, ease((t - a - 0.55) / 0.5) * (1 - ease((t - b + 0.45) / 0.35)))
    fr.alpha_composite(T)
    return fr

ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
XF = 0.4
for n in range(int(FPS * SEC)):
    t = n / FPS
    i = max(j for j, s in enumerate(SC) if s[0] <= t)
    fr = scene_frame(SC[i], t)
    if i + 1 < len(SC) and t > SC[i][1] - XF:                # crossfade into the next panel
        nxt = scene_frame(SC[i + 1], t); fr = Image.blend(fr, nxt, ease((t - (SC[i][1] - XF)) / XF))
    if t < 0.35: fr = Image.blend(Image.new("RGBA", (W, H), (255, 255, 255, 255)), fr, ease(t / 0.35))
    ff.stdin.write(fr.convert("RGB").tobytes())
    if n in (int(1.8 * FPS), int(5.4 * FPS), int(9 * FPS), int(12.6 * FPS), int(16.5 * FPS)):
        fr.convert("RGB").save(OUT.replace(".mp4", f"-f{n}.jpg"), quality=85)
ff.stdin.close(); ff.wait(); print("done", OUT)
