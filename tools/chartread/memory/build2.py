"""chartread memory v2: the raw candles themselves, so a match can be re-ranked exactly and drawn on top of Alex's selection.
  python3 -I build2.py RAWDIR OUTDIR [target_candles]
v1 kept 25 coarse shape features per window (PCA, int8); its "matches" did not look like his chart. v2 keeps the real OHLC of
contiguous blocks from every series, and the engine slides his exact N-bar selection over every position (z-normalised close
path + high/low envelope, PAA prefilter, exact rerank, correlation >= 0.9).
Layout of mem.bin (n candles, all blocks back to back, little-endian):
  t  uint32[n]  bar open time, seconds
  c  float32[n] ln(close)
  o  int16[n]   (ln(open)  - ln(close)) * 1e4
  h  int16[n]   (ln(high)  - ln(close)) * 1e4
  l  int16[n]   (ln(low)   - ln(close)) * 1e4
mem.json: v=2, n, series [{name, src, id, tf, label}], blocks [[series, start, length], ...]."""
import glob, json, os, sys, time
import numpy as np
RAW, OUT = sys.argv[1], sys.argv[2]; TARGET = int(sys.argv[3]) if len(sys.argv) > 3 else 1_300_000
B = 2000           # candles per block; a window (selection + 50 bars after it) never crosses a block edge
os.makedirs(OUT, exist_ok=True)

def spec(name):
    src, rest = name.split("_", 1); ident, tf = rest.rsplit("_", 1)
    if src == "yahoo": ident = "^" + ident if ident in ("GSPC", "NDX") else (ident[:-1] + "=F" if ident.endswith("F") and len(ident) <= 3 else ident)
    if src == "hl": ident = ident.replace("-", ":")
    nice = {"GC=F": "Gold", "NQ=F": "Nasdaq", "ES=F": "S&P 500", "YM=F": "Dow", "CL=F": "Oil", "SI=F": "Silver", "^GSPC": "S&P 500 index",
            "^NDX": "Nasdaq 100 index", "xyz:XYZ100": "XYZ100", "xyz:GOLD": "Gold (HL)"}
    return dict(name=name, src=src, id=ident, tf=tf, label=nice.get(ident, ident.replace("USDT", "")))

series = sorted(glob.glob(os.path.join(RAW, "*.npz")))
data = []
for p in series:
    z = np.load(p); t = z["t"]; a = z["ohlcv"][:, :4].astype(np.float64)
    good = (a > 0).all(1) & np.isfinite(a).all(1)
    t, a = t[good], a[good]
    if len(t) < 400: continue
    data.append((os.path.basename(p)[:-4], t, a))
lens = np.array([len(d[1]) for d in data])
# every series keeps up to Q candles; Q is the cap that makes the total hit the target (small series stay whole)
lo, hi = 400, int(lens.max())
while lo < hi:
    q = (lo + hi + 1) // 2
    if np.minimum(lens, q).sum() <= TARGET: lo = q
    else: hi = q - 1
Q = lo
print(f"{len(data)} series, {lens.sum():,} candles available, cap {Q:,} per series", flush=True)
T, C, O, H, L, blocks, names = [], [], [], [], [], [], []
n = 0
for si, (name, t, a) in enumerate(data):
    names.append(name); N = len(t)
    if N <= Q: picks = [(0, N)]
    else:   # blocks spread evenly over the whole history, the newest block always in
        k = max(1, Q // B); starts = np.linspace(0, N - B, k).round().astype(int)
        picks = [(int(s), B) for s in starts]
    for s, ln in picks:
        o, h, l, c = (a[s:s + ln, j] for j in range(4))
        lc = np.log(c)
        T.append((t[s:s + ln] // 1000).astype(np.uint32)); C.append(lc.astype(np.float32))
        for arr, x in ((O, o), (H, np.maximum(h, np.maximum(o, c))), (L, np.minimum(l, np.minimum(o, c)))):
            arr.append(np.clip(np.rint((np.log(x) - lc) * 1e4), -32767, 32767).astype(np.int16))
        blocks.append([si, n, ln]); n += ln
T, C, O, H, L = (np.concatenate(x) for x in (T, C, O, H, L))
with open(os.path.join(OUT, "mem.bin"), "wb") as f:
    for x in (T, C, O, H, L): f.write(x.tobytes())
meta = dict(v=2, n=int(n), blocks=blocks, series=[spec(x) for x in names], scale=1e4, blockLen=B,
            layout="t uint32[n] s | c float32[n] ln close | o,h,l int16[n] (ln x - ln close)*1e4",
            built=time.strftime("%Y-%m-%d", time.gmtime()))
json.dump(meta, open(os.path.join(OUT, "mem.json"), "w"))
print(f"wrote {n:,} candles in {len(blocks)} blocks, mem.bin {os.path.getsize(os.path.join(OUT, 'mem.bin')) / 1e6:.1f} MB", flush=True)
