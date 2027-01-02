# Human-trader hypotheses, 25 Nov 2026 (Alex: "make assumptions, think like a human"). Stage 1: load every recording into one
# table, add the per-trade state a human reads off the tape (holders, first-time buyers, wallet experience, dev history, snipers,
# big sells, narratives), take a checkpoint every 5 s per active coin, and compute the outcome of a grid of exits with the real
# execution (fill at the first trade >= 8 s after the signal, exit fill >= 8 s after the trigger, gain capped +100%).
# Line format: stream.py pack()/unpack() (read 25 Nov): ["T", t, mint, buy, sol, tok, px, mc_sol, user, creator, amm, prog,
# mayhem, slot]; ["C", t, mint, sym, name, creator, slot]; "H"/"G"/"S"/"M"/"P" are not trades. A growing gzip ends with an EOF error.
#   python3 hyp25_build.py OUT.pkl
import gzip, json, pickle, re, sys, time, os
from collections import defaultdict
import numpy as np, pandas as pd
from numba import njit

REC = "/home/user/degen-rec"
SCR = os.environ.get("HYP_SCR", "/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad")
SOURCES = [  # (path, day): tune on day 24, test on day 25
    (f"{REC}/rec1.jsonl.gz", 24), (f"{REC}/rec2-outside.jsonl.gz", 24),
    (f"{SCR}/tf.jsonl", 25), (f"{REC}/rec-1125-0838.jsonl.gz", 25), (f"{REC}/tourney2-feed.jsonl", 25)]
LAUNCH_MC = 28.0
TP = np.array([0.10, 0.15, 0.20, 0.30, 0.50, 1.00]); SL = np.array([0.10, 0.20, 0.30, 0.95]); TM = np.array([60., 180., 600., 1800.])
DELAY = 8.0

def lines(p):
    op = gzip.open if p.endswith(".gz") else open
    with op(p, "rt") as f:
        while True:
            try: l = f.readline()
            except (EOFError, OSError): return
            if not l: return
            if l.startswith('["H"'): continue
            try: yield json.loads(l)
            except ValueError: continue

def load():
    mints, users = {}, {}; rows = []; creates = {}; seen = set(); src_span = []
    for si, (p, day) in enumerate(SOURCES):
        if not os.path.exists(p): print("missing", p); continue
        n0 = len(rows); dup = 0
        for a in lines(p):
            k = a[0]
            if k == "T":
                if not a[6] or a[6] <= 0 or a[4] > 100: continue
                if a[10] == 1 and a[5] > 0 and abs(a[4] / a[5] / a[6] - 1) > 0.5: continue
                key = (round(a[1], 2), a[2], a[8], a[3], round(a[4], 6))
                if key in seen: dup += 1; continue  # the same trade in two recordings (tourney2 vs rec-1125)
                seen.add(key)
                ci = mints.setdefault(a[2], len(mints)); ui = users.setdefault(a[8], len(users)); cr = users.setdefault(a[9], len(users))
                rows.append((a[1], ci, a[3], a[4], a[5], a[6], a[7], ui, a[10], a[12], day, si, cr))
            elif k == "C":
                ci = mints.setdefault(a[2], len(mints)); cr = users.setdefault(a[5], len(users))
                if ci not in creates: creates[ci] = (a[1], a[3] or "", a[4] or "", cr, day)
        T = [r[0] for r in rows[n0:]]
        print(f"{os.path.basename(p)}: {len(rows) - n0} trades, {dup} duplicates, {time.strftime('%H:%M', time.gmtime(min(T) + 7200)) if T else '-'}-"
              f"{time.strftime('%H:%M', time.gmtime(max(T) + 7200)) if T else '-'} Athens", flush=True)
        if T: src_span.append((si, day, min(T), max(T)))
    seen = None
    df = pd.DataFrame(rows, columns=["t", "c", "b", "sol", "tok", "px", "mc", "u", "amm", "may", "day", "src", "cr"]); rows = None
    df = df.sort_values("t", kind="stable").reset_index(drop=True)
    return df, mints, users, creates, src_span

STOP = set("the and for coin token sol pump inu meme official new with from this that you are not but its his her our".split())
def words(sym, name):
    w = set(x for x in re.split(r"[^a-z0-9]+", (sym + " " + name).lower()) if len(x) >= 3 and x not in STOP and not x.isdigit())
    return w

@njit(cache=True)
def outcomes(t, px, mc, cs, ce, cp_i, cp_t, dsend, TP, SL, TM, delay):
    """For each checkpoint: entry index (first trade >= t+delay within 60 s), then gross gain for every (tp, sl, tm) and for
    the 'mc 10x launch' exit (tp replaced by mc >= 280 SOL). NaN when no fill or the horizon passes the recording's end."""
    n = len(cp_i); G = np.full((n, len(TP) + 1, len(SL), len(TM)), np.nan); E = np.full(n, -1)
    for k in range(n):
        i = cp_i[k]; e = ce[k]; ts = cp_t[k] + delay
        j = i
        while j < e and t[j] < ts: j += 1
        if j >= e or t[j] > ts + 60: continue
        E[k] = j; te = t[j]; pe = px[j]
        # first hit times
        ttp = np.full(len(TP) + 1, np.inf); tsl = np.full(len(SL), np.inf)
        m = j + 1; tmax = te + TM[-1]
        while m < e and t[m] <= tmax:
            r = px[m] / pe - 1
            for a in range(len(TP)):
                if ttp[a] == np.inf and r >= TP[a]: ttp[a] = t[m]
            if ttp[len(TP)] == np.inf and mc[m] >= 280.0: ttp[len(TP)] = t[m]
            for b in range(len(SL)):
                if tsl[b] == np.inf and r <= -SL[b]: tsl[b] = t[m]
            m += 1
        for a in range(len(TP) + 1):
            for b in range(len(SL)):
                for c in range(len(TM)):
                    trig = min(ttp[a], tsl[b], te + TM[c])
                    if trig + delay > dsend[k]: continue  # horizon past the end of the recording: dropped by horizon, not outcome
                    q = j
                    lo, hi = j, e
                    while lo < hi:
                        mid = (lo + hi) // 2
                        if t[mid] < trig + delay: lo = mid + 1
                        else: hi = mid
                    px_x = px[lo] if lo < e else px[e - 1]
                    g = px_x / pe - 1
                    if g > 1.0: g = 1.0
                    G[k, a, b, c] = g
    return G, E

def build(out):
    t0 = time.time()
    df, mints, users, creates, span = load(); print("loaded", len(df), "trades in", round(time.time() - t0), "s", flush=True)
    N = len(df); c = df.c.values; u = df.u.values; b = df.b.values == 1; sol = df.sol.values; tok = df.tok.values; t = df.t.values
    # ---- per (coin, user): first buy, balance, holders
    g = df.groupby(["c", "u"], sort=False)
    df["nb_cu"] = g["b"].cumsum()  # buys by this wallet on this coin so far (incl. this one)
    fb = b & (df.nb_cu.values == 1)
    sg = np.where(b, tok, -tok); df["sg"] = sg
    bal = g["sg"].cumsum().values; prev = bal - sg
    eps = 1.0  # tokens
    dh = (bal > eps).astype(np.int8) - (prev > eps).astype(np.int8)
    df["dh"] = dh; df["holders"] = df.groupby("c")["dh"].cumsum().values
    # ---- wallet experience: distinct coins bought before this trade, first time seen
    df["fb"] = fb.astype(np.int8)
    df["u_ncoins"] = df.groupby("u")["fb"].cumsum().values - df.fb.values
    df["u_first"] = df.groupby("u")["t"].transform("min").values
    # ---- snipers: the first 10 distinct buyers of a coin; their remaining share of what they bought
    rank = np.full(N, 10**6); fbi = np.flatnonzero(fb)
    rk = df.iloc[fbi].groupby("c").cumcount().values; rank[fbi] = rk
    df["rank_tmp"] = rank; snip_rank = df.groupby(["c", "u"], sort=False)["rank_tmp"].transform("min").values
    is_sn = snip_rank < 10
    df["sn_sg"] = np.where(is_sn, sg, 0.0); df["sn_buy"] = np.where(is_sn & b, tok, 0.0)
    df["sn_bal"] = df.groupby("c")["sn_sg"].cumsum().values; df["sn_bought"] = df.groupby("c")["sn_buy"].cumsum().values
    # ---- dev
    df["dev_sell"] = ((u == df.cr.values) & ~b).astype(np.int8); df["dev_sold"] = df.groupby("c")["dev_sell"].cummax().values
    df.drop(columns=["nb_cu", "sg", "dh", "rank_tmp", "sn_sg", "sn_buy", "dev_sell"], inplace=True)
    print("per-trade state", round(time.time() - t0), "s", flush=True)
    # ---- global market flow per second (all coins in the recording, mayhem excluded)
    sec0 = int(t.min()); sec = (t - sec0).astype(np.int64); L = sec.max() + 2
    nm = df.may.values == 0
    gb = np.bincount(sec[nm & b], weights=sol[nm & b], minlength=L); gs = np.bincount(sec[nm & ~b], weights=sol[nm & ~b], minlength=L)
    cgb, cgs = np.concatenate([[0], np.cumsum(gb)]), np.concatenate([[0], np.cumsum(gs)])
    # ---- coins: born, creator, words
    C = len(mints); born = np.full(C, np.nan); crt = np.full(C, -1); wds = [set() for _ in range(C)]; cday = np.zeros(C, np.int8)
    for ci, (tb, sym, name, cr, day) in creates.items(): born[ci] = tb; crt[ci] = cr; wds[ci] = words(sym, name); cday[ci] = day
    # dev history: earlier creates by the same creator (any recording before this birth), and the best run those coins had
    by_cr = defaultdict(list)
    for ci in np.argsort(np.nan_to_num(born, nan=np.inf)):
        if np.isfinite(born[ci]) and crt[ci] >= 0: by_cr[crt[ci]].append(ci)
    # narratives: word -> sorted create times
    wt = defaultdict(list)
    for ci in np.argsort(np.nan_to_num(born, nan=np.inf)):
        if np.isfinite(born[ci]):
            for w in wds[ci]: wt[w].append((born[ci], ci))
    wtt = {w: np.array([x[0] for x in L]) for w, L in wt.items()}
    print("coins", C, "creates", len(creates), round(time.time() - t0), "s", flush=True)
    # ---- coin-sorted arrays
    order = np.lexsort((t, c)); D = df.iloc[order].reset_index(drop=True); df = None
    ct = D.t.values; cc = D.c.values; cb = D.b.values == 1; csol = D.sol.values; cpx = D.px.values; cmc = D.mc.values; cu = D.u.values
    starts = np.flatnonzero(np.r_[True, np.diff(cc) != 0]); ends = np.r_[starts[1:], len(D)]
    src_end = {si: e for si, _, _, e in span}; src_start = {si: s for si, _, s, _ in span}
    # coin max mc over time (for dev history): per coin cummax
    cummc = np.maximum.accumulate(cmc)  # wrong across coins; fixed per segment below
    for s, e in zip(starts, ends): cummc[s:e] = np.maximum.accumulate(cmc[s:e])
    seg = {int(cc[s]): (s, e) for s, e in zip(starts, ends)}
    def coin_best_before(ci, T):
        if ci not in seg: return 0.0
        s, e = seg[ci]; k = np.searchsorted(ct[s:e], T, side="left")
        return float(cummc[s + k - 1]) if k > 0 else 0.0
    Dfb, Duf, Dsrc, Dday, Dhold, Damm, Dmay, Dsnb, Dsnl, Ddev, Dnc = (D[k].values for k in ('fb','u_first','src','day','holders','amm','may','sn_bought','sn_bal','dev_sold','u_ncoins'))
    cps = []
    for s, e in zip(starts, ends):
        ci = int(cc[s]); tt = ct[s:e]
        if e - s < 20: continue
        # running ATH and deepest drawdown since that ATH (before each trade)
        p = cpx[s:e]; n = e - s
        last = -1e9; idx = []
        for k in range(n):
            if tt[k] - last >= 5.0: idx.append(k); last = tt[k]
        idx = np.array(idx)
        ath = np.maximum.accumulate(p)
        # new-ATH events and the drawdown between consecutive ATHs
        is_ath = np.r_[True, p[1:] > ath[:-1]]
        ath_pos = np.flatnonzero(is_ath)
        # min price since the last ATH, before each trade
        seg_id = np.cumsum(is_ath) - 1
        minsince = pd.Series(p).groupby(seg_id).cummin().values
        prior_dd = np.zeros(n)  # for an ATH trade: deepest dd between the previous ATH and this one
        for q in range(1, len(ath_pos)):
            a0, a1 = ath_pos[q - 1], ath_pos[q]
            prior_dd[a1] = minsince[a1 - 1] / ath[a1 - 1] - 1
        last_ath_t = tt[ath_pos][np.searchsorted(ath_pos, np.arange(n), side="right") - 1]
        cdd = np.zeros(n); k_ = np.maximum.accumulate(np.where(is_ath, np.arange(n), 0))
        # biggest pre-ATH dump in the coin's life so far, and whether price made a new high after a >=50% dump
        big_dump_then_ath = np.zeros(n, bool); seen_dump = 0.0
        best_reclaim_dd = np.zeros(n)
        run_dd = 0.0
        for k in range(n):
            if is_ath[k] and k > 0: run_dd = min(run_dd, prior_dd[k])
            best_reclaim_dd[k] = run_dd  # deepest dump that was later fully reclaimed by a new ATH (<= 0)
        bs = np.cumsum(np.where(cb[s:e], csol[s:e], 0.0)); ss = np.cumsum(np.where(~cb[s:e], csol[s:e], 0.0))
        nbuy = np.cumsum(cb[s:e]); nsell = np.cumsum(~cb[s:e])
        sm = np.cumsum(np.where(cb[s:e] & (csol[s:e] < 0.3), 1, 0))
        fbc = np.cumsum(Dfb[s:e]); fresh = (tt - Duf[s:e] < 600) & (tt - src_start.get(int(Dsrc[s]), 0) > 1800)
        exp_ = Dnc[s:e] >= 10
        fr_c = np.cumsum(cb[s:e] & fresh); ex_c = np.cumsum(cb[s:e] & exp_)
        big = (~cb[s:e]) & (csol[s:e] >= np.maximum(1.0, 0.02 * cmc[s:e]))
        bigpos = np.flatnonzero(big)
        hold = Dhold[s:e]
        def W(arr, k, w):  # sum over (t_k - w, t_k], inclusive of k
            j = np.searchsorted(tt, tt[k] - w, side="right")
            return arr[k] - (arr[j - 1] if j > 0 else 0)
        born_c = born[ci]; sday = int(Dday[s]); src = int(Dsrc[s]); dend = src_end.get(src, tt[-1])
        # dev history (once per coin)
        dev_n = 0; dev_best = 0.0
        if np.isfinite(born_c) and crt[ci] >= 0:
            L_ = by_cr[crt[ci]]
            prev_c = [x for x in L_ if born[x] < born_c - 1]
            dev_n = len(prev_c); dev_best = max([coin_best_before(x, born_c) for x in prev_c] or [0.0])
        for k in idx:
            T = tt[k]
            if k < 5 or cmc[s + k] < 30: continue
            j60 = np.searchsorted(tt, T - 60, side="right"); j120 = np.searchsorted(tt, T - 120, side="right"); j300 = np.searchsorted(tt, T - 300, side="right")
            b60, s60 = W(bs, k, 60), W(ss, k, 60)
            if b60 + s60 < 0.5: continue
            b300, s300 = W(bs, k, 300), W(ss, k, 300)
            bpre, spre = W(bs, k, 120) - b60, W(ss, k, 120) - s60
            nb60, ns60 = W(nbuy, k, 60), W(nsell, k, 60); nspre = W(nsell, k, 120) - ns60; nbpre = W(nbuy, k, 120) - nb60
            ub = cu[s + j60:s + k + 1][cb[s + j60:s + k + 1]]; ub60 = len(np.unique(ub))
            w5 = p[j300:k + 1]; hi5 = w5.max(); lo5 = w5.min(); ihi = j300 + int(np.argmax(w5))
            buys60 = csol[s + j60:s + k + 1][cb[s + j60:s + k + 1]]
            # last big sell
            q = np.searchsorted(bigpos, k, side="right") - 1
            if q >= 0:
                kb = bigpos[q]; tbs = T - tt[kb]; bsz = csol[s + kb]; pre_px = p[kb - 1] if kb > 0 else p[kb]
                after_b = bs[k] - bs[kb]; after_s = ss[k] - ss[kb]; rec_px = p[k] / pre_px - 1
            else: tbs, bsz, after_b, after_s, rec_px = 1e9, 0.0, 0.0, 0.0, 0.0
            # holders now vs 60 / 180 s ago
            h_now = hold[k]; h60 = hold[j60 - 1] if j60 > 0 else 0; h180 = hold[np.searchsorted(tt, T - 180, side="right") - 1] if np.searchsorted(tt, T - 180, side="right") > 0 else 0
            # narratives
            nar_before = 0; nar_after = 0
            if np.isfinite(born_c):
                for w in wds[ci]:
                    arr = wtt[w]
                    nb_ = np.searchsorted(arr, born_c - 1e-6) - np.searchsorted(arr, born_c - 3600)
                    na_ = np.searchsorted(arr, T, side="right") - np.searchsorted(arr, born_c + 1e-6, side="right")
                    na_ = min(na_, np.searchsorted(arr, T, side="right") - np.searchsorted(arr, T - 1800))
                    nar_before = max(nar_before, nb_); nar_after = max(nar_after, na_)
            gsec = int(T) - sec0
            g600b = cgb[gsec + 1] - cgb[max(gsec - 599, 0)]; g600s = cgs[gsec + 1] - cgs[max(gsec - 599, 0)]
            g3600b = cgb[gsec + 1] - cgb[max(gsec - 3599, 0)]; g3600s = cgs[gsec + 1] - cgs[max(gsec - 3599, 0)]
            snb = Dsnb[s + k]
            cps.append((s + k, e, dend, ci, sday, src, T, cmc[s + k], int(Damm[s + k]), int(Dmay[s + k]),
                        (T - born_c) if np.isfinite(born_c) else np.nan, T - tt[0],
                        p[k] / hi5 - 1, p[k] / lo5 - 1, T - tt[ihi], p[k] / p[j60 - 1] - 1 if j60 > 0 else p[k] / p[0] - 1,
                        b60, s60, b300, s300, bpre, spre, nb60, ns60, nbpre, nspre, ub60,
                        W(fbc, k, 60), W(sm, k, 60), W(fr_c, k, 60), W(ex_c, k, 60),
                        float(np.median(buys60)) if len(buys60) else 0.0, float(buys60.max()) if len(buys60) else 0.0,
                        h_now, h60, h180, Dsnl[s + k] / snb if snb > 0 else np.nan, int(Ddev[s + k]),
                        dev_n, dev_best, nar_before, nar_after,
                        prior_dd[k] if is_ath[k] else 0.0, T - last_ath_t[k], p[k] / ath[k] - 1, best_reclaim_dd[k],
                        tbs, bsz, after_b, after_s, rec_px,
                        g600b, g600s, g3600b, g3600s, (T + 7200) % 86400 / 3600))
    cols = ["i", "e", "dend", "c", "day", "src", "t", "mc", "amm", "may", "age", "age_seen", "dd5", "up5", "s_hi5", "ret60",
            "b60", "s60", "b300", "s300", "bpre", "spre", "nb60", "ns60", "nbpre", "nspre", "ub60",
            "fb60", "small60", "fresh60", "exp60", "medbuy60", "maxbuy60", "h_now", "h60", "h180", "sn_left", "dev_sold",
            "dev_n", "dev_best", "nar_before", "nar_after", "ath_prior_dd", "s_since_ath", "dd_ath", "reclaimed_dd",
            "t_bigsell", "bigsell", "after_b", "after_s", "rec_px", "g600b", "g600s", "g3600b", "g3600s", "hour"]
    X = pd.DataFrame(cps, columns=cols); cps = None
    print("checkpoints", len(X), round(time.time() - t0), "s", flush=True)
    G, E = outcomes(ct, cpx, cmc, starts, X.e.values.astype(np.int64), X.i.values.astype(np.int64), X.t.values, X.dend.values, TP, SL, TM, DELAY)
    X["entry_i"] = E
    print("outcomes", round(time.time() - t0), "s", flush=True)
    pickle.dump({"X": X, "G": G.astype(np.float32), "TP": TP, "SL": SL, "TM": TM, "span": span, "mint": [m for m, _ in sorted(mints.items(), key=lambda x: x[1])]}, open(out, "wb"), protocol=4)

if __name__ == "__main__":
    build(sys.argv[1])
