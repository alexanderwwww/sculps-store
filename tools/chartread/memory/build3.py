"""chartread memory v3 = the v2 memory (raw candles of 150 series, unchanged) + the deep history of Alex's own markets, whole.
  python3 -I build3.py V2DIR DEEPDIR OUTDIR
V2DIR: the v2 mem.bin/mem.json (ext/memory of shell build 2). DEEPDIR: fetch_deep.py output.
Added, every candle (no sampling), one block per series:
  Nasdaq 100: Dukascopy USATECHIDXUSD 1h/4h (since 2012) and 5m/15m (recent days), NQ=F 1h ratio-stitched at its
              quarterly rolls (stitch below), Kraken Futures PF_US100USD and Hyperliquid xyz:XYZ100 5m-4h.
  Gold:       Dukascopy XAUUSD the same, GC=F 1h, Kraken Futures PF_XAUUSD and Hyperliquid xyz:GOLD 5m-4h.
MNQ=F and MGC=F are left out: they are NQ=F and GC=F again (the same market twice is one moment, not two).
Format: as build2.py (v=3 only marks that the deep series are in)."""
import json, os, sys, time, datetime as dt
import numpy as np
V2, DEEP, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True)
meta = json.load(open(os.path.join(V2, "mem.json"))); n0 = meta["n"]
raw = open(os.path.join(V2, "mem.bin"), "rb").read()
T = np.frombuffer(raw, np.uint32, n0, 0); C = np.frombuffer(raw, np.float32, n0, 4 * n0)
O = np.frombuffer(raw, np.int16, n0, 8 * n0); H = np.frombuffer(raw, np.int16, n0, 10 * n0); L = np.frombuffer(raw, np.int16, n0, 12 * n0)
Ts, Cs, Os, Hs, Ls = [T], [C], [O], [H], [L]

def load(name):
    p = os.path.join(DEEP, name + ".npz")
    if not os.path.exists(p): return None
    z = np.load(p); return z["t"].astype(np.int64), z["ohlcv"].astype(np.float64)

def stitch_nq(fut, cash):
    """NQ=F 1h jumps at every quarterly roll (the next contract is a quarter of carry dearer). The cash index (Dukascopy, the same
    UTC hours) has no roll, so the futures/cash basis steps exactly there. Older bars are scaled by each step (ratio back-adjust)."""
    (tf, af), (tc, ac) = fut, cash
    ci = dict(zip(tc.tolist(), ac[:, 3].tolist()))
    day = tf // 86_400_000; med = {}
    for t, c, d in zip(tf.tolist(), af[:, 3].tolist(), day.tolist()):
        x = ci.get(t)
        if x: med.setdefault(d, []).append(c / x)
    ds = sorted(med); m = {d: float(np.median(med[d])) for d in ds}
    adj = np.ones(len(tf)); rolls = []
    for a, b in zip(ds, ds[1:]):
        D = dt.datetime.fromtimestamp(b * 86400, dt.timezone.utc).date(); step = m[b] / m[a]
        if D.month in (3, 6, 9, 12) and 5 <= D.day <= 22 and abs(step - 1) > 0.003:
            adj[day < b] *= step; rolls.append((D.isoformat(), round((step - 1) * 100, 3)))
    a2 = af.copy(); a2[:, :4] *= adj[:, None]
    print("NQ=F rolls found against the cash index:", rolls, flush=True)
    return tf, a2

NICE = {"NAS100": "Nasdaq 100", "XAUUSD": "Gold", "NQF": "Nasdaq", "NQFstitched": "Nasdaq (stitched)", "GCF": "Gold", "PF_US100USD": "XYZ100 (Kraken)",
        "PF_XAUUSD": "Gold (Kraken)", "xyz-XYZ100": "XYZ100", "xyz-GOLD": "Gold (HL)"}
want = []
for tf in ("5m", "15m", "1h", "4h"):
    want += [f"duka_NAS100_{tf}", f"duka_XAUUSD_{tf}", f"kraken_PF_US100USD_{tf}", f"kraken_PF_XAUUSD_{tf}", f"hl_xyz-XYZ100_{tf}", f"hl_xyz-GOLD_{tf}"]
want += ["yahoo_GCF_1h"]   # Yahoo's 5m/15m are the same 60 days Dukascopy and Kraken already hold
# Cloudflare serves a static file up to 25 MiB: mem.bin (14 bytes a candle) stays under 1,850,000 candles. Past the budget, the
# 5m Dukascopy series give up their OLDEST candles first (the 1h/4h depth and every venue feed stay whole).
CAP = 1_850_000
series = list(meta["series"]); blocks = list(meta["blocks"]); n = n0; added = []
fut, cash = load("yahoo_NQF_1h"), load("duka_NAS100_1h")
extra = {"yahoo_NQFstitched_1h": stitch_nq(fut, cash)} if fut and cash else {}
for name in want + list(extra):
    d = extra.get(name) or load(name)
    if d is None: print("missing", name, flush=True); continue
    src = name.split("_", 1)[0]
    t, a = d; good = (a[:, :4] > 0).all(1) & np.isfinite(a[:, :4]).all(1)
    if src in ("kraken", "hl"): good &= ~((a[:, 1] == a[:, 2]) & (a[:, 4] == 0))   # closed hours: flat zero-volume candles
    t, a = t[good], a[good]
    if len(t) < 400: continue
    if name.startswith("duka_") and name.endswith("_5m"):
        rest_need = sum(len(load(x)[0]) for x in want if x != name and not (x.startswith("duka_") and x.endswith("_5m")) and load(x) is not None) + sum(len(v[0]) for v in extra.values())
        room = (CAP - n0 - rest_need) // 2
        if len(t) > room: print(f"trim {name}: newest {room:,} of {len(t):,}", flush=True); t, a = t[-room:], a[-room:]
    src, rest = name.split("_", 1); ident, tf = rest.rsplit("_", 1)
    o, h, l, c = a[:, 0], a[:, 1], a[:, 2], a[:, 3]; lc = np.log(c)
    Ts.append((t // 1000).astype(np.uint32)); Cs.append(lc.astype(np.float32))
    for arr, x in ((Os, o), (Hs, np.maximum(h, np.maximum(o, c))), (Ls, np.minimum(l, np.minimum(o, c)))):
        arr.append(np.clip(np.rint((np.log(x) - lc) * 1e4), -32767, 32767).astype(np.int16))
    series.append(dict(name=name, src=src, id=ident.replace("-", ":") if src == "hl" else ident, tf=tf, label=NICE.get(ident, ident), deep=True))
    blocks.append([len(series) - 1, n, len(t)]); n += len(t); added.append((name, len(t)))
with open(os.path.join(OUT, "mem.bin"), "wb") as f:
    for parts in (Ts, Cs, Os, Hs, Ls): f.write(np.concatenate(parts).tobytes())
meta.update(v=3, n=int(n), series=series, blocks=blocks, built=time.strftime("%Y-%m-%d", time.gmtime()), deep=added)
json.dump(meta, open(os.path.join(OUT, "mem.json"), "w"))
print(f"v3: {n0:,} v2 candles + {n - n0:,} deep candles of Nasdaq 100 and gold in {len(added)} series = {n:,}, "
      f"mem.bin {os.path.getsize(os.path.join(OUT, 'mem.bin')) / 1e6:.1f} MB", flush=True)
for a in added: print("  ", *a)
