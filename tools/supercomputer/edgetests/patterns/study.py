# Pattern lab event study (Alex 13 Dec 2026: learn every candle pattern, every timeframe, find 85-90% win setups).
# Signal at the CLOSE of bar i (only bars <= i), entry at the open of bar i+1, exits resolved on the 1-minute path:
# take profit TP x ATR14, stop SL x ATR14 (stop first when both inside the same minute), time exit after H bars.
# Net of costs (MNQ $1/side + 0.25 pt slippage/side; MGC $2.55/side + 0.1 pt/side). Periods: IS / OOS / EXT.
import sys, os, json, numpy as np, talib, multiprocessing as mp
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars
OUT = '/tmp/claude-0/s/243845055370/scratchpad/patterns/results'
PT = {'nq': 2.0, 'gold': 10.0}
COST_PTS = {'nq': (2 * 1.0) / 2.0 + 2 * 0.25, 'gold': (2 * 2.55) / 10.0 + 2 * 0.1}
TPS = [0.25, 0.5, 1.0, 1.5]; SLS = [0.5, 1.0, 2.0, 3.0]; HS = [4, 8, 16]
TFM = {'15m': 15, '30m': 30, '1h': 60, '2h': 120, '4h': 240, '8h': 480, '12h': 720, '1d': 1380}

def swings(h, l, L=2):
    n = len(h); sh = np.full(n, np.nan); sl = np.full(n, np.nan); lh = np.nan; ll = np.nan
    for i in range(n):
        j = i - L                                   # pivot at j confirmed at i
        if j - L >= 0:
            if h[j] == max(h[j - L:j + L + 1]): lh = h[j]
            if l[j] == min(l[j - L:j + L + 1]): ll = l[j]
        sh[i] = lh; sl[i] = ll
    return sh, sl

def custom(o, h, l, c, atr, ema):
    n = len(c); S = {}
    body = c - o
    for N in (3, 4):
        bull = np.zeros(n, np.int8)                # N red candles, bodies strictly shrinking -> expect bounce
        for i in range(N - 1, n):
            b = body[i - N + 1:i + 1]
            if (b < 0).all() and (np.diff(np.abs(b)) < 0).all(): bull[i] = 1
            elif (b > 0).all() and (np.diff(np.abs(b)) < 0).all(): bull[i] = -1
        S[f'SHRINK{N}'] = bull
    sh, sl = swings(h, l)
    sw = np.zeros(n, np.int8); bos = np.zeros(n, np.int8)
    for i in range(1, n):
        if not np.isnan(sl[i - 1]) and l[i] < sl[i - 1] and c[i] > sl[i - 1]: sw[i] = 1
        if not np.isnan(sh[i - 1]) and h[i] > sh[i - 1] and c[i] < sh[i - 1]: sw[i] = -1
        if not np.isnan(sh[i - 1]) and c[i] > sh[i - 1] and c[i - 1] <= sh[i - 1]: bos[i] = 1
        if not np.isnan(sl[i - 1]) and c[i] < sl[i - 1] and c[i - 1] >= sl[i - 1]: bos[i] = -1
    S['SWEEP'] = sw; S['BOS'] = bos
    # FVG first retest: first later bar (<= 20 bars) that trades into the gap and closes in the gap's direction
    fr = np.zeros(n, np.int8); combo = np.zeros(n, np.int8)
    for i in range(2, n):
        for d in (1, -1):
            if d == 1 and l[i] > h[i - 2]: top, bot = l[i], h[i - 2]
            elif d == -1 and h[i] < l[i - 2]: top, bot = l[i - 2], h[i]
            else: continue
            for k in range(i + 1, min(n, i + 21)):
                if d == 1 and c[k] < bot: break
                if d == -1 and c[k] > top: break
                if (d == 1 and l[k] <= top and c[k] > o[k]) or (d == -1 and h[k] >= bot and c[k] < o[k]):
                    fr[k] = d
                    lo = max(0, i - 10)
                    if (sw[lo:i + 1] == d).any() and (bos[lo:k + 1] == d).any() and (c[k] - ema[k]) * d > 0: combo[k] = d
                    break
    S['FVG_RETEST'] = fr; S['SWEEP_BOS_FVG'] = combo
    # double bottom / top: two confirmed swing lows within 0.25 ATR, then a close above the neckline (max high between)
    db = np.zeros(n, np.int8); L = 2; piv_l = []; piv_h = []
    for i in range(2 * L, n):
        j = i - L
        if l[j] == min(l[j - L:j + L + 1]): piv_l.append(j)
        if h[j] == max(h[j - L:j + L + 1]): piv_h.append(j)
        if len(piv_l) >= 2:
            a, b = piv_l[-2], piv_l[-1]
            if b - a >= 4 and abs(l[a] - l[b]) <= 0.25 * atr[i] and i - b <= 20:
                neck = h[a:b + 1].max()
                if c[i] > neck and c[i - 1] <= neck: db[i] = 1
        if len(piv_h) >= 2:
            a, b = piv_h[-2], piv_h[-1]
            if b - a >= 4 and abs(h[a] - h[b]) <= 0.25 * atr[i] and i - b <= 20:
                neck = l[a:b + 1].min()
                if c[i] < neck and c[i - 1] >= neck: db[i] = -1
    S['DOUBLE'] = db
    ib = np.zeros(n, np.int8)
    for i in range(2, n):
        if h[i - 1] <= h[i - 2] and l[i - 1] >= l[i - 2]:
            if c[i] > h[i - 2]: ib[i] = 1
            elif c[i] < l[i - 2]: ib[i] = -1
    S['INSIDE_BREAK'] = ib
    return S

def run(args):
    inst, tf = args
    B = bars.load(inst, tf); M = bars.load(inst, '1m')
    o, h, l, c = [x.astype(float) for x in (B.o, B.h, B.l, B.c)]
    atr = talib.ATR(h, l, c, 14); ema = talib.EMA(c, 20)
    sig = {}
    for name in talib.get_function_groups()['Pattern Recognition']:
        s = getattr(talib, name)(o, h, l, c); sig[name[3:]] = np.sign(s).astype(np.int8)
    sig.update(custom(o, h, l, c, atr, ema))
    sig['ALL'] = np.ones(len(c), np.int8)          # baseline: enter long on every bar (fade = short every bar)
    # filters
    trend = np.where((c > ema) & (ema > np.roll(ema, 5)), 1, np.where((c < ema) & (ema < np.roll(ema, 5)), -1, 0))
    htf = np.zeros(len(c), np.int8)
    if tf not in ('12h', '1d'):
        D = bars.load(inst, '1d'); j = bars.htf_index(B, D); de = talib.EMA(D.c.astype(float), 20)
        ok = j >= 0; jj = np.where(ok, j, 0)
        htf = np.where(ok & (D.c[jj] > de[jj]), 1, np.where(ok & (D.c[jj] < de[jj]), -1, 0)).astype(np.int8)
    rth = np.ones(len(c), bool)
    if TFM[tf] <= 120:
        mins = B.hour * 60 + B.minute + TFM[tf]                       # bar close time
        rth = (mins >= 600) & (mins <= 930)                             # signal closes 10:00-15:30 NY
    per = np.full(len(c), '', object)
    for p in ('IS', 'OOS', 'EXT'): per[B.period(p)] = p
    t1 = M.t; h1 = M.h.astype(float); l1 = M.l.astype(float); c1 = M.c.astype(float); o1 = M.o.astype(float)
    cost = COST_PTS[inst]; W = HS[-1] * TFM[tf]
    # outcome per bar (entry at next bar open) for long; short mirrors
    res = {}
    idxs = np.nonzero(np.any(np.array([v != 0 for v in sig.values()]), axis=0))[0]
    for i in idxs:
        if i + 1 >= len(c) or np.isnan(atr[i]) or per[i] == '': continue
        s = np.searchsorted(t1, B.t[i + 1]); e = min(len(t1), s + W)
        if s >= len(t1) or e - s < 2: continue
        x = o1[s]; fav = np.maximum.accumulate(h1[s:e] - x); adv = np.maximum.accumulate(x - l1[s:e])
        fs = np.maximum.accumulate(x - l1[s:e]); as_ = np.maximum.accumulate(h1[s:e] - x)
        out = {}
        for d, F, A in ((1, fav, adv), (-1, fs, as_)):
            r = []
            for H in HS:
                m = min(len(F), H * TFM[tf])
                ex = (c1[s + m - 1] - x) * d
                for tp in TPS:
                    it = np.searchsorted(F[:m], tp * atr[i])
                    for sl in SLS:
                        isl = np.searchsorted(A[:m], sl * atr[i])
                        if isl < m and isl <= it: g = -sl * atr[i]
                        elif it < m: g = tp * atr[i]
                        else: g = ex
                        r.append(g - cost)
            out[d] = np.array(r, np.float32)
        res[i] = out
    cells = []
    combos = [(H, tp, sl) for H in HS for tp in TPS for sl in SLS]
    for name, s in sig.items():
        for flt in ('none', 'trend', 'counter', 'htf', 'rth', 'rth_trend'):
            for mode in ('with', 'fade'):
                rows = {p: [] for p in ('IS', 'OOS', 'EXT')}
                for i in np.nonzero(s)[0]:
                    if i not in res: continue
                    d = int(s[i]) * (1 if mode == 'with' else -1)
                    if flt == 'trend' and trend[i] != d: continue
                    if flt == 'counter' and trend[i] != -d: continue
                    if flt == 'htf' and htf[i] != d: continue
                    if flt in ('rth', 'rth_trend') and not rth[i]: continue
                    if flt == 'rth_trend' and trend[i] != d: continue
                    rows[per[i]].append(res[i][d])
                if len(rows['IS']) < 30: continue
                st = {}
                for p, rr in rows.items():
                    if not rr: st[p] = None; continue
                    a = np.vstack(rr)
                    st[p] = dict(n=len(rr), win=((a > 0).mean(0) * 100).round(1).tolist(), exp=(a.mean(0) * PT[inst]).round(2).tolist())
                cells.append(dict(inst=inst, tf=tf, pat=name, filt=flt, mode=mode, stats=st))
    json.dump(dict(combos=combos, cells=cells), open(f'{OUT}/study_{inst}_{tf}.json', 'w'))
    return inst, tf, len(cells), len(res)

if __name__ == '__main__':
    jobs = [('nq', t) for t in ('15m', '30m', '1h', '2h', '4h', '8h', '12h', '1d')] + [('gold', t) for t in ('30m', '1h', '4h', '12h', '1d')]
    jobs = jobs[::-1]
    with mp.Pool(4) as p:
        for r in p.imap_unordered(run, jobs): print(r, flush=True)
