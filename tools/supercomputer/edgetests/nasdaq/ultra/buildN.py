# 1-min Dukascopy candles -> N-min bars [t_ms, o, h, l, c] (same method as ../build30.py)
import sys, glob, json, numpy as np
src, out, N = sys.argv[1], sys.argv[2], int(sys.argv[3])
rows = np.concatenate([a for a in (np.load(f) for f in sorted(glob.glob(src + '/*.npy'))) if len(a)])
rows = rows[np.argsort(rows[:, 0])]
ms = N * 60000
b = (rows[:, 0] // ms).astype(np.int64)
cut = np.flatnonzero(np.diff(b)) + 1
starts = np.r_[0, cut]; ends = np.r_[cut, len(rows)]
bars = [[int(b[s] * ms), float(rows[s, 1]), float(rows[s:e, 2].max()), float(rows[s:e, 3].min()), float(rows[e - 1, 4])] for s, e in zip(starts, ends)]
json.dump(bars, open(out, 'w'))
print(len(bars), 'bars', bars[0], bars[-1])
