# Adaptive re-ranking + equity-curve gating (round 1, NASDAQ swing).
# Every Sunday 18:00 NY: rank each candidate signal by its own unit P&L over the last L finished weeks (1 micro, same exec
# rules, only past days), trade the best one (or only signals whose own trailing P&L is > 0) for the coming week.
# Selection of L / exec set / sizing on TUNE only, then frozen on TEST, full 2026, 2025.
import sys, json, itertools, time, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/r1_nqswing'); sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import eng, sig, grid1
from multiprocessing import Pool
OUT = '/tmp/claude-0/s/243845055370/scratchpad/k1000/r1_nqswing/'
eng.WIN['all'] = ('2024-07-01', '2026-12-11')
EXEC = [(('fix', 100), (300, 300), 5, 1), (('fix', 40), (100, 100), 1, 1), (('fix', 60), (0, 0), 5, 1),
        (('fix', 60), (300, 300), 1, 1), (('fix', 150), (200, 200), 2, 1), (('fix', 40), (300, 300), 5, 1)]
X = eng.data('nq')

def daily_unit(st, pu, sl, E):
    P = dict(QFIX=1, TRA=E[1][0], TR=E[1][1], HD=E[2], FLAT=1, REENT=E[3])
    a, b = eng.WIN['all']; m = (X['date'] >= np.datetime64(a)) & (X['date'] <= np.datetime64(b)); ix = np.nonzero(m)[0]; s0, s1 = ix[0], ix[-1] + 1
    A = eng.ACCT['BIG']; stw = st[s0:s1].copy(); stw[0] = 0
    r = eng.run(X['o'][s0:s1], X['h'][s0:s1], X['l'][s0:s1], X['c'][s0:s1], X['sm'][s0:s1], X['dayid'][s0:s1], stw, pu[s0:s1].copy(), sl[s0:s1],
                2.0, 1.5, A['start'], A['room'], A['lock'], A['dll0'], A['sw'], A['tgt'], A['cons'], float(A['maxq']), 1e9,
                1.0, 0.5, 1.0, float(E[1][0]), float(E[1][1]), int(E[2]), 0.0, 0, 1.0, 0.0, 1, 0, int(E[3]))
    days = np.unique(X['dayid'][s0:s1]); return days, r[0][days - X['dayid'][s0]]

def weeks_of(dayids):
    d = (np.datetime64('2020-01-01') + dayids.astype('timedelta64[D]'))
    return ((d - np.datetime64('2019-12-30')).astype(np.int64) // 7)  # Monday-based

G2 = {}
def build():
    grid1.init()
    names = [k for k in grid1.G if isinstance(k, str)]
    for E in EXEC:
        U = []
        for n in names:
            days, dp = daily_unit(*grid1.G[n], grid1.G[E[0]], E); U.append(dp)
        U = np.array(U); wk = weeks_of(days); uw = np.unique(wk)
        W = np.array([[U[i][wk == w].sum() for w in uw] for i in range(len(names))])  # signal x week
        G2[E] = (names, uw, W)

def combined(E, L, mode, k=1):
    """mode 'top': each week the best trailing-L signal (if its trailing sum > 0). Returns st, pu on the 1m grid."""
    names, uw, W = G2[E]
    mw = weeks_of(X['dayid']); widx = np.searchsorted(uw, mw); widx = np.clip(widx, 0, len(uw) - 1)
    choice = np.full(len(uw), -1)
    for j in range(len(uw)):
        if j < L: continue
        tr = W[:, j - L:j].sum(1)
        if mode == 'top':
            b = int(np.argmax(tr)); choice[j] = b if tr[b] > 0 else -1
    st = np.zeros(len(X['t']), np.int64); pu = np.zeros(len(X['t']), np.int64)
    for j in range(len(uw)):
        if choice[j] < 0: continue
        m = widx == j; s_, p_ = grid1.G[names[choice[j]]]; st[m] = s_[m]; pu[m] = p_[m]
    return st, pu, choice

def gated(E, n, L):
    names, uw, W = G2[E]; i = names.index(n)
    mw = weeks_of(X['dayid']); widx = np.clip(np.searchsorted(uw, mw), 0, len(uw) - 1)
    on = np.array([j >= L and W[i, j - L:j].sum() > 0 for j in range(len(uw))])
    s_, p_ = grid1.G[n]; g = on[widx]
    return np.where(g, s_, 0), np.where(g, p_, 0)

CAND = {}
SIZ50 = [('fix', q) for q in (3, 5, 8, 10, 15, 20, 30, 40)] + [('risk', r) for r in (0.25, 0.5, 1.0, 1.5)]
SIZ150 = [('fix', q) for q in (10, 20, 30, 40, 60, 100)] + [('risk', r) for r in (0.25, 0.5, 1.0, 1.5)]
PYR = [(0, 0, 0, 0), (150, 2, 1.0, 150), (100, 3, 0.5, 50)]
ACC = ['A_eval50', 'B_direct50', 'C_direct150', 'D_eval150', 'D_eval150_noDLL']

def job(a):
    ck, acc, siz, pyr, w = a
    st, pu, E = CAND[ck]
    P = dict(TRA=E[1][0], TR=E[1][1], HD=E[2], FLAT=1, REENT=E[3], QMIN=1, ADD=pyr[0], NADD=pyr[1], ADDM=pyr[2], ADDSTOP=pyr[3])
    if siz[0] == 'fix': P['QFIX'] = siz[1]
    else: P['RISK'] = siz[1]
    r = eng.evaluate('nq', st, grid1.G[E[0]], P, acc, w, pul=pu)
    return (ck, acc, siz, pyr, w, {k: (float(v) if not isinstance(v, list) else [int(x) for x in v]) for k, v in r.items()})

if __name__ == '__main__':
    t0 = time.time(); build(); print('built', time.time() - t0, flush=True)
    for E in EXEC:
        for L in (2, 4, 8, 13, 26):
            st, pu, ch = combined(E, L, 'top'); CAND[('top', E, L)] = (st, pu, E)
    # gated single signals: the 8 best stage-1 signals for each exec set
    S1 = json.load(open(OUT + 'stage1.json'))
    for E in EXEC:
        cand = [r['sig'] for r in S1 if (tuple(r['stop']), tuple(r['trail']), r['hd'], r['re']) == E][:6]
        for n in cand:
            for L in (4, 8, 13):
                st, pu = gated(E, n, L); CAND[('gate', E, L, n)] = (st, pu, E)
    print('candidates', len(CAND), flush=True)
    # unit screen on TUNE at 10 micro BIG
    jobs = [(ck, 'BIG', ('fix', 10), (0, 0, 0, 0), w) for ck in CAND for w in ('tune', 'test', 'y2025')]
    with Pool(4) as p: scr = p.map(job, jobs, chunksize=20)
    S = {}
    for ck, acc, siz, pyr, w, r in scr: S.setdefault(ck, {})[w] = r
    rows = sorted(S.items(), key=lambda x: -x[1]['tune']['per_day'])
    print('--- unit screen (10 micro, no account): top 20 by TUNE')
    for ck, v in rows[:20]:
        print(f"{str(ck)[:90]:90} TUNE {v['tune']['per_day']:+5.0f} dd {v['tune']['maxdd']:6.0f} | TEST {v['test']['per_day']:+5.0f} dd {v['test']['maxdd']:6.0f} | 2025 {v['y2025']['per_day']:+5.0f}")
    top = [ck for ck, v in rows[:40]]
    jobs = [(ck, acc, siz, pyr, w) for ck in top for acc in ACC for siz in (SIZ150 if '150' in acc else SIZ50) for pyr in PYR for w in ('tune', 'test')]
    print('account jobs', len(jobs), flush=True)
    with Pool(4) as p: out = p.map(job, jobs, chunksize=20)
    R = {}
    for ck, acc, siz, pyr, w, r in out: R.setdefault((ck, acc, siz, pyr), {})[w] = r
    res = []
    for acc in ACC:
        print('=====', acc)
        L_ = [(k, v) for k, v in R.items() if k[1] == acc]
        for maxb in (0, 1, 2):
            c = [(k, v) for k, v in L_ if v['tune']['burns'] <= maxb and ('eval' not in acc or v['tune']['passes'] >= 1)]
            if not c: print(f'  tune burns<={maxb}: none'); continue
            k, v = max(c, key=lambda x: x[1]['tune']['per_day'])
            print(f"  tune b<={maxb}: {str(k[0])[:80]} {k[2]} {k[3]} | TUNE {v['tune']['per_day']:+.0f}/d b{v['tune']['burns']:.0f} p{v['tune']['passes']:.0f} | TEST {v['test']['per_day']:+.0f}/d b{v['test']['burns']:.0f} p{v['test']['passes']:.0f} wd {v['test']['worst_day']:+.0f}")
            res.append(dict(acc=acc, maxb=maxb, cand=str(k[0]), siz=k[2], pyr=k[3], tune=v['tune'], test=v['test']))
        c = [(k, v) for k, v in L_ if v['test']['burns'] == 0]
        if c:
            k, v = max(c, key=lambda x: x[1]['test']['per_day'])
            print(f"  [hindsight test-picked] {str(k[0])[:80]} {k[2]} {k[3]} TEST {v['test']['per_day']:+.0f}/d | TUNE {v['tune']['per_day']:+.0f} b{v['tune']['burns']:.0f}")
    json.dump(dict(screen=[(str(k), v) for k, v in rows], picks=res), open(OUT + 'adaptive.json', 'w'))
    print('total', time.time() - t0)
