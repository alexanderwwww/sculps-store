# 1-min Dukascopy candles -> 30-min bars [t_ms, o, h, l, c] like the gold c.json
import sys, glob, json, numpy as np
src, out = sys.argv[1], sys.argv[2]
rows = np.concatenate([a for a in (np.load(f) for f in sorted(glob.glob(src + '/*.npy'))) if len(a)])
rows = rows[np.argsort(rows[:, 0])]
b = (rows[:, 0] // 1800000).astype(np.int64)
bars = []
start = 0
for j in range(1, len(rows) + 1):
    if j == len(rows) or b[j] != b[start]:
        seg = rows[start:j]
        bars.append([int(b[start] * 1800000), float(seg[0, 1]), float(seg[:, 2].max()), float(seg[:, 3].min()), float(seg[-1, 4])])
        start = j
json.dump(bars, open(out, 'w'))
print(len(bars), 'bars', bars[0], bars[-1])
