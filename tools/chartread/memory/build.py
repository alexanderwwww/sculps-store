"""Builds the pattern memory from the raw candles fetched by fetch.py.
  python3 -I build.py RAWDIR OUTDIR [target_windows]
Writes OUTDIR/mem.bin (int8 shape vectors + int8 outcomes), OUTDIR/mem.json (scaling, PCA, holdout report),
OUTDIR/parity.json (raw candles + expected features, for the JS parity test).
The feature code here is mirrored line for line in ext/engine/ta.js `shapeVector`; test/parity.test.mjs proves they agree."""
import glob, json, os, sys, time
import numpy as np
RAW, OUT = sys.argv[1], sys.argv[2]; TARGET = int(sys.argv[3]) if len(sys.argv) > 3 else 1_020_000
os.makedirs(OUT, exist_ok=True)
LAGS = [1, 2, 3, 5, 8, 13, 21, 34]; H = (1, 2, 3, 5, 8, 10, 13, 20); I10 = H.index(10); WARM = 220; DIMS = 16; K = 500

def ema(x, n):
    out = np.full(len(x), np.nan); 
    if len(x) < n: return out
    a = 2 / (n + 1); out[n - 1] = x[:n].mean()
    for i in range(n, len(x)): out[i] = out[i - 1] + a * (x[i] - out[i - 1])
    return out

def ema_from(x, n, start):  # EMA of x whose first valid value is at index start
    out = np.full(len(x), np.nan)
    if len(x) < start + n: return out
    a = 2 / (n + 1); out[start + n - 1] = x[start:start + n].mean()
    for i in range(start + n, len(x)): out[i] = out[i - 1] + a * (x[i] - out[i - 1])
    return out

def atr(h, l, c, n=14):
    tr = np.empty(len(c)); tr[0] = h[0] - l[0]
    tr[1:] = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    out = np.full(len(c), np.nan); out[n - 1] = tr[:n].mean()
    for i in range(n, len(c)): out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out

def rsi(c, n=14):
    d = np.diff(c); g = np.maximum(d, 0); lo = np.maximum(-d, 0)
    out = np.full(len(c), np.nan); ag = g[:n].mean(); al = lo[:n].mean()
    out[n] = 100 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, len(c)):
        ag = (ag * (n - 1) + g[i - 1]) / n; al = (al * (n - 1) + lo[i - 1]) / n
        out[i] = 100 if al == 0 else 100 - 100 / (1 + ag / al)
    return out

def macd_hist(c):
    m = ema(c, 12) - ema(c, 26); s = ema_from(m, 9, 25); return m - s

def features(o, h, l, c, v):
    """All shape vectors of one series. Row i describes the window ending at bar i (NaN where not computable)."""
    n = len(c); A = atr(h, l, c); e20, e50, e200 = ema(c, 20), ema(c, 50), ema(c, 200); R = rsi(c); M = macd_hist(c)
    F = np.full((n, 25), np.nan)
    for j, k in enumerate(LAGS): F[k:, j] = (c[k:] - c[:-k]) / A[k:]
    lo50 = np.lib.stride_tricks.sliding_window_view(l, 50).min(1); hi50 = np.lib.stride_tricks.sliding_window_view(h, 50).max(1)
    rng = hi50 - lo50; F[49:, 8] = np.where(rng > 0, (c[49:] - lo50) / np.where(rng > 0, rng, 1), 0.5)
    F[:, 9] = (c - e20) / A; F[:, 10] = (c - e50) / A; F[:, 11] = (c - e200) / A
    F[5:, 12] = (e20[5:] - e20[:-5]) / A[5:]
    F[:, 13] = (R - 50) / 50; F[:, 14] = M / A
    x = np.log1p(np.maximum(v, 0)); w = np.lib.stride_tricks.sliding_window_view(x, 20)[:-1]  # 20 bars before i
    mu, sd = w.mean(1), w.std(1); z = np.where(sd > 1e-9, (x[20:] - mu) / np.where(sd > 1e-9, sd, 1), 0)
    F[20:, 15] = np.clip(z, -4, 4)
    for j in range(3):
        oo, hh, ll, cc = (np.roll(a, j) for a in (o, h, l, c))
        F[:, 16 + 3 * j] = (cc - oo) / A; F[:, 17 + 3 * j] = (hh - np.maximum(oo, cc)) / A; F[:, 18 + 3 * j] = (np.minimum(oo, cc) - ll) / A
    F[:WARM] = np.nan; F[~(A > 0)] = np.nan
    return np.clip(F, -6, 6), A

def outcomes(h, l, c, A):
    n = len(c); Y = np.full((n, len(H) + 1), np.nan)
    for j, k in enumerate(H): Y[:n - k, j] = (c[k:] - c[:-k]) / A[:n - k]
    hit = np.zeros(n)
    for i in range(n - 20):
        up, dn = c[i] + A[i], c[i] - A[i]
        for t in range(i + 1, i + 21):
            u, d = h[t] >= up, l[t] <= dn
            if u or d: hit[i] = 0 if (u and d) else (1 if u else -1); break
    Y[:, -1] = hit; Y[n - 20:] = np.nan
    return Y

t0 = time.time(); X, Y, T, S = [], [], [], []
series = sorted(glob.glob(os.path.join(RAW, "*.npz"))); names = []
for si, p in enumerate(series):
    z = np.load(p); t = z["t"]; o, h, l, c, v = (z["ohlcv"][:, i].astype(np.float64) for i in range(5))
    if len(c) < WARM + 60: continue
    F, A = features(o, h, l, c, v); Yo = outcomes(h, l, c, A)
    ok = ~np.isnan(F).any(1) & ~np.isnan(Yo).any(1)
    idx = np.nonzero(ok)[0]
    X.append(F[idx].astype(np.float32)); Y.append(Yo[idx].astype(np.float32))
    T.append(np.stack([t[idx], t[np.minimum(idx + 20, len(t) - 1)]], 1)); S.append(np.full(len(idx), len(names), np.int16)); names.append(os.path.basename(p)[:-4])
X = np.concatenate(X); Y = np.concatenate(Y); T = np.concatenate(T); S = np.concatenate(S)
print(f"candidates {len(X):,} from {len(names)} series in {time.time()-t0:.0f}s", flush=True)
rs = np.random.default_rng(7)
if len(X) > TARGET:  # keep every window of small series, thin the big ones evenly
    counts = np.bincount(S); small = counts[S] < 20000
    need = TARGET - small.sum(); big = np.nonzero(~small)[0]
    keep = np.concatenate([np.nonzero(small)[0], np.sort(rs.choice(big, need, replace=False))])
    keep.sort(); X, Y, T, S = X[keep], Y[keep], T[keep], S[keep]
N = len(X); print(f"windows {N:,}", flush=True)

def fit(Xtr):
    mu = Xtr.mean(0); sd = Xtr.std(0) + 1e-6; Z = (Xtr - mu) / sd
    cov = np.cov(Z[rs.choice(len(Z), min(len(Z), 300000), replace=False)].T)
    w, V = np.linalg.eigh(cov); V = V[:, ::-1][:, :DIMS]; P = Z @ V
    q = 4 * P[:, 0].std() / 127
    return dict(mu=mu, sd=sd, V=V, q=q, var=float(w[::-1][:DIMS].sum() / w.sum()))

def project(m, Xs): return np.clip(np.rint(((Xs - m["mu"]) / m["sd"]) @ m["V"] / m["q"]), -127, 127).astype(np.int8)

def knn(Q, B, k):
    Bf = B.astype(np.float32); b2 = (Bf ** 2).sum(1); out = np.empty((len(Q), k), np.int64)
    for s in range(0, len(Q), 64):
        q = Q[s:s + 64].astype(np.float32); d = b2[None, :] - 2 * q @ Bf.T
        out[s:s + 64] = np.argpartition(d, k, axis=1)[:, :k]
    return out

# ---- honest test: the most recent 20% of time is never seen by the memory it is scored against
cut = np.quantile(T[:, 0], 0.8)
tr = T[:, 1] < cut; te = T[:, 0] >= cut          # purge: a train window's outcome must end before the cut
m = fit(X[tr]); Btr = project(m, X[tr]); Ytr = Y[tr]
tei = np.nonzero(te)[0]; qi = rs.choice(tei, min(20000, len(tei)), replace=False)
Q = project(m, X[qi]); Yq = Y[qi]
t1 = time.time(); nb = knn(Q, Btr, K); print(f"holdout kNN {len(Q)} queries in {time.time()-t1:.0f}s", flush=True)
p_up = (Ytr[nb, I10] > 0).sum(1) / np.maximum((Ytr[nb, I10] != 0).sum(1), 1); p_hit = (Ytr[nb, -1] > 0).sum(1) / np.maximum((Ytr[nb, -1] != 0).sum(1), 1)
act = Yq[:, I10]; nz = act != 0
acc = float(((p_up > 0.5) == (act > 0))[nz].mean()); base_up = float((act[nz] > 0).mean())
conf = nz & ((p_up >= 0.6) | (p_up <= 0.4))
acc_conf = float(((p_up > 0.5) == (act > 0))[conf].mean()) if conf.any() else None
hz = Yq[:, -1] != 0; acc_hit = float(((p_hit > 0.5) == (Yq[:, -1] > 0))[hz].mean()); base_hit = float((Yq[hz, -1] > 0).mean())
mean_fwd = Ytr[nb, I10].mean(1); corr = float(np.corrcoef(mean_fwd, act)[0, 1])
# what the up-calls and down-calls actually returned (ATR units, 10 bars)
ret_up = float(act[p_up > 0.5].mean()); ret_dn = float(act[p_up <= 0.5].mean())
cls = np.array(["crypto" if n.startswith(("binance", "hl_BTC", "hl_ETH", "hl_SOL", "hl_HYPE")) else "futures/stocks" for n in names])[S[qi]]
by = {k: float(((p_up > 0.5) == (act > 0))[nz & (cls == k)].mean()) for k in set(cls)}
edge = acc - max(0.5, base_up, 1 - base_up)
report = dict(windows=int(N), series=len(names), train=int(tr.sum()), holdout=int(te.sum()), scored=int(len(Q)), k=K,
              cut_utc=time.strftime("%Y-%m-%d", time.gmtime(cut / 1000)), acc_up10=acc, always_up=base_up, coin=0.5,
              acc_confident=acc_conf, confident_share=float(conf[nz].mean()), acc_hit_atr=acc_hit, base_hit_atr=base_hit,
              corr_mean_fwd=corr, ret_up_calls_atr=ret_up, ret_down_calls_atr=ret_dn, by_class=by, edge_pts=edge * 100,
              verdict="weak" if edge < 0.01 else ("some" if edge < 0.03 else "useful"), pca_var=m["var"])
print(json.dumps(report, indent=1), flush=True)

# ---- ship: refit on everything, the extension gets every window
m = fit(X); B = project(m, X)
Yq8 = np.clip(np.rint(Y[:, :len(H)] * 10), -127, 127).astype(np.int8); hit8 = Y[:, -1].astype(np.int8)
# where each window came from, so the panel can draw the real matched chart: series id + end-bar time (seconds)
ser8 = S.astype(np.uint8); tend = (T[:, 0] // 1000).astype(np.uint32)
assert len(names) < 256
with open(os.path.join(OUT, "mem.bin"), "wb") as f:
    f.write(B.tobytes()); f.write(Yq8.T.copy().tobytes()); f.write(hit8.tobytes()); f.write(ser8.tobytes())
    pad = (-f.tell()) % 4; f.write(b"\0" * pad); off_t = f.tell(); f.write(tend.tobytes())
# typical distance between two random windows: the yardstick for "% match"
ra, rb = rs.integers(0, N, 20000), rs.integers(0, N, 20000)
dref = float(np.median(((B[ra].astype(np.int32) - B[rb].astype(np.int32)) ** 2).sum(1)))
def spec(name):
    src, rest = name.split("_", 1); ident, tf = rest.rsplit("_", 1)
    if src == "yahoo": ident = "^" + ident if ident in ("GSPC", "NDX") else (ident[:-1] + "=F" if ident.endswith("F") and len(ident) <= 3 else ident)
    if src == "hl": ident = ident.replace("-", ":")
    nice = {"GC=F": "Gold", "NQ=F": "Nasdaq", "ES=F": "S&P 500", "YM=F": "Dow", "CL=F": "Oil", "SI=F": "Silver", "^GSPC": "S&P 500 index", "^NDX": "Nasdaq 100 index", "xyz:XYZ100": "XYZ100", "xyz:GOLD": "Gold (HL)"}
    label = nice.get(ident, ident.replace("USDT", ""))
    return dict(name=name, src=src, id=ident, tf={"1d": "1d", "1h": "1h", "4h": "4h", "15m": "15m"}.get(tf, tf), label=label)
os.makedirs(os.path.join(OUT, "hist"), exist_ok=True)
for name in names:   # non-Binance history is served from the chartread worker (Yahoo intraday cannot be re-fetched later)
    if name.startswith("binance"): continue
    z = np.load(os.path.join(RAW, name + ".npz"))
    rec = np.zeros(len(z["t"]), dtype=[("t", "<u4"), ("o", "<f4"), ("h", "<f4"), ("l", "<f4"), ("c", "<f4")])
    rec["t"] = z["t"] // 1000; rec["o"], rec["h"], rec["l"], rec["c"] = (z["ohlcv"][:, i] for i in range(4))
    rec.tofile(os.path.join(OUT, "hist", name + ".bin"))
meta = dict(v=1, n=int(N), dims=DIMS, k=K, lags=LAGS, warm=WARM, mu=m["mu"].round(6).tolist(), sd=m["sd"].round(6).tolist(),
            V=m["V"].round(6).tolist(), q=m["q"], fwdScale=0.1, horizons=list(H), dref=dref, offT=off_t, series=[spec(x) for x in names],
            layout="X int8 n*dims | fwd int8 len(horizons)*n, horizon-major, 0.1 ATR | hit int8 n | series uint8 n | pad to 4 | end time uint32 n (s)",
            sources=sorted(set(n.split("_")[0] for n in names)), seriesNames=names, holdout=report,
            built=time.strftime("%Y-%m-%d", time.gmtime()))
json.dump(meta, open(os.path.join(OUT, "mem.json"), "w"))
# parity sample: the JS shape vector must reproduce these rows
z = np.load(series[0]); o, h, l, c, v = (z["ohlcv"][-400:, i].astype(np.float64) for i in range(5))
F, A = features(o, h, l, c, v)
json.dump(dict(ohlcv=np.stack([o, h, l, c, v], 1).tolist(), rows={str(i): F[i].tolist() for i in (250, 320, 399)},
               proj={str(i): project(m, F[i:i + 1])[0].tolist() for i in (250, 320, 399)}), open(os.path.join(OUT, "parity.json"), "w"))
print(f"wrote mem.bin {os.path.getsize(os.path.join(OUT,'mem.bin'))/1e6:.1f} MB in {time.time()-t0:.0f}s", flush=True)
