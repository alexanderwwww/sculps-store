# Candidate moments + past-only features + real-execution labels for the pump.fun ML study (25 Nov 2026).
# Input: a pickle of research/winners_load.py (stream.py format, read 25 Nov: ["T", t, mint, buy, sol, tok, px, mc_sol, user,
# creator, amm, prog, mayhem, slot]; cleaned there: trades > 100 SOL and bad PumpSwap decodes dropped).
#   python3 build.py REC.pkl SOL_USD OUT.npz [WINNERS.json]
# Candidates: every 5 s per coin, 10 min after the recording starts, last trade mc $8K-$3M, >= 3 trades and >= 0.5 SOL in 60 s.
# Labels (Alex's execution model): entry = first trade price >= 8 s after the moment; exit when TP/SL is touched (trades after
# the entry fill), filled at the first trade >= 8 s after the touch, or at the time limit, filled at the first trade >= 8 s
# after it. gross capped at +100% (bad prints, see winners-25nov.md); net = gross - 7%.
import sys, json, pickle, bisect
import numpy as np

T_, C_, B_, S_, K_, P_, M_, U_, A_ = range(9)
STEP, DELAY, COST, CAP = 5.0, 8.0, 0.07, 1.0
TPS = (0.10, 0.15, 0.20, 0.30)
SLS = (0.10, 0.20, 0.30, 0.40)
TLS = (30, 60, 120, 180)
SHAPES = [(tp, sl, tl) for tp in TPS for sl in SLS for tl in TLS]
WB = 60  # bins in 5 min

FEATS = ["ret15", "ret30", "ret60", "ret300", "dd_hi5", "up_lo5", "pos5", "s_since_hi5", "s_since_lo5",
         "c1", "c2", "c3", "c4", "r1", "r2", "r3", "r4", "green4",
         "buy10", "sell10", "buy30", "sell30", "buy60", "sell60", "buy300", "sell300",
         "nb10", "ns10", "nb30", "ns30", "nb60", "ns60", "nb300", "ns300",
         "bshare30", "bshare60", "bshare300", "ub60", "us60", "ub300", "us300", "top_buyer300", "new_w60",
         "age", "age_seen", "mc_usd", "log_mc", "amm", "accel", "accel2",
         "wb60", "wb300", "wsol300", "ws300", "max_buy60", "avg_buy60"]

def coin_rows(blk, born, G0, t_start, t_end, sol_usd, first_seen, winners):
    t = blk[:, T_]; b = blk[:, B_] == 1; sol = blk[:, S_]; px = blk[:, P_]; mc = blk[:, M_]; u = blk[:, U_].astype(np.int64)
    amm = blk[:, A_]; n = len(t)
    if n < 10: return None
    k0 = int(np.ceil((max(t[0], t_start) - G0) / STEP)); k1 = int(np.floor((min(t[-1], t_end) - G0) / STEP))
    if k1 <= k0: return None
    g = G0 + STEP * np.arange(k0, k1 + 1)
    i = np.searchsorted(t, g, side="right")  # trades at or before g
    ok = i > 0
    cb = np.concatenate([[0], np.cumsum(np.where(b, sol, 0))]); cs = np.concatenate([[0], np.cumsum(np.where(~b, sol, 0))])
    nb_ = np.concatenate([[0], np.cumsum(b)]); ns_ = np.concatenate([[0], np.cumsum(~b)])
    iw = np.array([u_ in winners for u_ in u.tolist()]) if winners else np.zeros(n, bool)
    cwb = np.concatenate([[0], np.cumsum(iw & b)]); cws = np.concatenate([[0], np.cumsum(iw & ~b)])
    cwsol = np.concatenate([[0], np.cumsum(np.where(iw & b, sol, 0))])
    def win(w):
        j = np.searchsorted(t, g - w, side="right"); return j
    j60 = win(60)
    v60 = (cb[i] - cb[j60]) + (cs[i] - cs[j60]); n60 = i - j60
    p0 = px[np.maximum(i - 1, 0)]; mcu = mc[np.maximum(i - 1, 0)] * sol_usd
    keep = ok & (n60 >= 3) & (v60 >= 0.5) & (mcu >= 8000) & (mcu <= 3e6)
    if not keep.any(): return None
    F = {}
    for w in (15, 30, 60, 300):
        j = win(w); pw = np.where(j > 0, px[np.maximum(j - 1, 0)], px[0]); F[f"ret{w}"] = p0 / pw - 1
    for w in (10, 30, 60, 300):
        j = win(w)
        F[f"buy{w}"] = cb[i] - cb[j]; F[f"sell{w}"] = cs[i] - cs[j]; F[f"nb{w}"] = nb_[i] - nb_[j]; F[f"ns{w}"] = ns_[i] - ns_[j]
        if w >= 30: F[f"bshare{w}"] = F[f"buy{w}"] / np.maximum(F[f"buy{w}"] + F[f"sell{w}"], 1e-9)
    j300 = win(300); j30 = win(30)
    F["wb60"] = cwb[i] - cwb[j60]; F["wb300"] = cwb[i] - cwb[j300]; F["ws300"] = cws[i] - cws[j300]; F["wsol300"] = cwsol[i] - cwsol[j300]
    F["accel"] = (i - j30) / np.maximum((i - j300) / 10.0, 0.1)
    F["accel2"] = (i - j30) / np.maximum((j30 - j60), 0.5)
    F["age"] = g - born if np.isfinite(born) else np.full(len(g), np.nan)
    F["age_seen"] = g - t[0]; F["mc_usd"] = mcu; F["log_mc"] = np.log10(np.maximum(mcu, 1)); F["amm"] = amm[np.maximum(i - 1, 0)]
    # 5 s bins: close (ffill), max, min over the bin
    kb = np.ceil((t - G0) / STEP).astype(np.int64)  # trade belongs to the candidate at bin kb and later
    nbins = k1 - k0 + 1
    BH = np.full(nbins + WB, -np.inf); BL = np.full(nbins + WB, np.inf)
    rel = kb - k0 + WB  # offset so the 5 min before k0 fit
    m = (rel >= 0) & (rel < nbins + WB)
    np.maximum.at(BH, rel[m], px[m]); np.minimum.at(BL, rel[m], px[m])
    # earlier trades (before the window start) land below 0: ignore, the window is 5 min
    from numpy.lib.stride_tricks import sliding_window_view as swv
    H = swv(BH[1:], WB)[:nbins]; L = swv(BL[1:], WB)[:nbins]   # row r = bins r+1 .. r+WB = candidate r's last 60 bins
    hi = H.max(1); lo = L.min(1)
    hi = np.where(np.isfinite(hi), hi, p0); lo = np.where(np.isfinite(lo), lo, p0)
    F["dd_hi5"] = p0 / hi - 1; F["up_lo5"] = p0 / lo - 1; F["pos5"] = np.where(hi > lo, (p0 - lo) / np.maximum(hi - lo, 1e-30), 0.5)
    F["s_since_hi5"] = STEP * np.argmax(H[:, ::-1] == hi[:, None], 1).astype(float)
    F["s_since_lo5"] = STEP * np.argmax(L[:, ::-1] == lo[:, None], 1).astype(float)
    # 15 s candles: close at g - 15k
    cl = [p0]
    for k in range(1, 5):
        j = win(15 * k); cl.append(np.where(j > 0, px[np.maximum(j - 1, 0)], px[0]))
    green = 0
    for k in range(1, 5):
        F[f"c{k}"] = cl[k - 1] / cl[k] - 1; green = green + (F[f"c{k}"] > 0)
        hk = np.max(H[:, WB - 3 * k:WB - 3 * (k - 1)], 1); lk = np.min(L[:, WB - 3 * k:WB - 3 * (k - 1)], 1)
        F[f"r{k}"] = np.where(np.isfinite(hk) & np.isfinite(lk), hk / np.where(np.isfinite(lk), lk, 1) - 1, 0.0)
    F["green4"] = green.astype(float)
    idx = np.flatnonzero(keep)
    # per-candidate loops: unique wallets, biggest buyer, new wallets, biggest buy
    ub60 = np.zeros(len(idx)); us60 = np.zeros(len(idx)); ub300 = np.zeros(len(idx)); us300 = np.zeros(len(idx))
    top = np.zeros(len(idx)); neww = np.zeros(len(idx)); mx = np.zeros(len(idx)); avg = np.zeros(len(idx))
    for q, r in enumerate(idx):
        a5, a1, z = j300[r], j60[r], i[r]
        uu = u[a5:z]; bb = b[a5:z]; ss = sol[a5:z]
        ub300[q] = len(np.unique(uu[bb])); us300[q] = len(np.unique(uu[~bb]))
        if bb.any():
            ws, inv = np.unique(uu[bb], return_inverse=True); tot = np.bincount(inv, ss[bb]); top[q] = tot.max() / max(tot.sum(), 1e-9)
        o = a1 - a5; u1 = uu[o:]; b1 = bb[o:]; s1 = ss[o:]
        ub = np.unique(u1[b1]); ub60[q] = len(ub); us60[q] = len(np.unique(u1[~b1]))
        if len(ub): neww[q] = np.mean([g[r] - first_seen[x] < 300 for x in ub.tolist()])
        if b1.any(): mx[q] = s1[b1].max(); avg[q] = s1[b1].mean()
    X = np.column_stack([F[f][idx] if f in F else np.zeros(len(idx)) for f in FEATS]).astype(np.float32)
    X[:, FEATS.index("ub60")] = ub60; X[:, FEATS.index("us60")] = us60; X[:, FEATS.index("ub300")] = ub300; X[:, FEATS.index("us300")] = us300
    X[:, FEATS.index("top_buyer300")] = top; X[:, FEATS.index("new_w60")] = neww; X[:, FEATS.index("max_buy60")] = mx; X[:, FEATS.index("avg_buy60")] = avg
    # labels
    tl_list = list(t); Y = np.full((len(idx), len(SHAPES)), np.nan, np.float32); EX = np.full((len(idx), len(SHAPES)), np.nan, np.float32)
    tmax = max(TLS)
    for q, r in enumerate(idx):
        e = bisect.bisect_left(tl_list, g[r] + DELAY)
        if e >= n: continue
        pe, te = px[e], t[e]
        if te > g[r] + 60: continue  # no trade within a minute: the coin is not tradeable at that moment
        zf = bisect.bisect_right(tl_list, te + tmax)
        fp = px[e + 1:zf]; ft = t[e + 1:zf]
        tp_t = {}; sl_t = {}
        for tp in TPS:
            h = np.flatnonzero(fp >= pe * (1 + tp)); tp_t[tp] = ft[h[0]] if len(h) else np.inf
        for sl in SLS:
            h = np.flatnonzero(fp <= pe * (1 - sl)); sl_t[sl] = ft[h[0]] if len(h) else np.inf
        for s_, (tp, sl, tl) in enumerate(SHAPES):
            x = min(tp_t[tp], sl_t[sl])
            ex = x if x <= te + tl else te + tl
            f_ = bisect.bisect_left(tl_list, ex + DELAY)
            if f_ >= n:
                if ex + DELAY + 30 < t_end: f_ = n - 1  # coin went quiet before the recording ended: last price stands
                else: continue                          # recording ended: unknown
            gr = min(px[f_] / pe - 1, CAP)
            Y[q, s_] = gr - COST; EX[q, s_] = t[f_] - te
    return X, Y, EX, g[idx]

def main():
    src, sol_usd, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    d = pickle.load(open(src, "rb")); A = d["T"]
    winners = set()
    if len(sys.argv) > 4:
        W = json.load(open(sys.argv[4])); uidx = {w: k for k, w in enumerate(d["users"])}
        winners = {uidx[w] for w in W if w in uidx}
    print("winners present", len(winners), file=sys.stderr)
    t0, t1 = A[0, T_], A[-1, T_]; G0 = np.floor(t0)
    first_seen = {}
    for uu, tt in zip(A[:, U_].astype(np.int64).tolist(), A[:, T_].tolist()):
        if uu not in first_seen: first_seen[uu] = tt
    order = np.argsort(A[:, C_], kind="stable"); A2 = A[order]; cuts = np.flatnonzero(np.diff(A2[:, C_])) + 1
    Xs, Ys, Es, Gs, Cs = [], [], [], [], []
    for blk in np.split(A2, cuts):
        c = int(blk[0, C_])
        r = coin_rows(blk, d["born"][c], G0, t0 + 600, t1, sol_usd, first_seen, winners)
        if r is None: continue
        X, Y, E, g = r; Xs.append(X); Ys.append(Y); Es.append(E); Gs.append(g); Cs.append(np.full(len(g), c))
    X = np.concatenate(Xs); Y = np.concatenate(Ys); E = np.concatenate(Es); G = np.concatenate(Gs); C = np.concatenate(Cs)
    np.savez_compressed(out, X=X, Y=Y, E=E, G=G, C=C, mints=np.array([d["mints"][c] for c in np.unique(C)]), cids=np.unique(C),
                        feats=np.array(FEATS), shapes=np.array(SHAPES), t0=t0, t1=t1)
    ok = ~np.isnan(Y).all(1)
    print(f"{src}: candidates {len(G):,} (labelled {ok.sum():,}), coins {len(np.unique(C)):,}", file=sys.stderr)

if __name__ == "__main__":
    main()
