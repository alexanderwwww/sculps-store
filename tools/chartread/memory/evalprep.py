"""Turns the raw candles of the evaluated markets into flat float64 files for test/evaluate.mjs (t, o, h, l, c, v per row).
  python3 -I evalprep.py RAWDIR OUTDIR"""
import glob, os, sys
import numpy as np
RAW, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
WANT = ("binance_BTCUSDT_", "binance_ETHUSDT_", "binance_SOLUSDT_", "yahoo_GCF_", "yahoo_NQF_", "yahoo_AAPL_", "yahoo_NVDA_", "yahoo_TSLA_",
        "hl_xyz-GOLD_", "hl_xyz-XYZ100_")
for p in sorted(glob.glob(os.path.join(RAW, "*.npz"))):
    name = os.path.basename(p)[:-4]
    if not name.startswith(WANT): continue
    z = np.load(p); a = np.column_stack([z["t"].astype(np.float64), z["ohlcv"].astype(np.float64)])
    a = a[(a[:, 1:5] > 0).all(1)]
    a.tofile(os.path.join(OUT, name + ".f64")); print(name, len(a))
