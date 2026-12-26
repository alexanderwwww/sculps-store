# Trade engine on the minute grid. All prices per 1 contract (1 micro). Entry at the OPEN of minute g0 (after the signal bar closed).
import sys, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/pf'); sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import grid, bars
S = 1380
SPEC = {'nq': dict(pv=2.0, cost=1.5), 'gold': dict(pv=10.0, cost=0.71)}
G = {}
for inst in ('nq', 'gold'):
    g = grid.build(inst)
    G[inst] = dict(o=g['o'].ravel(), h=g['h'].ravel(), l=g['l'].ravel(), c=g['c'].ravel(), days=g['days'])
DAYS = G['nq']['days']; ND = len(DAYS)
assert (G['gold']['days'] == DAYS).all()
DAYIDX = {d: i for i, d in enumerate(DAYS)}

def bar_g(B):
    """global minute index of each bar's CLOSE (= the minute the next order fills)."""
    d = np.array([DAYIDX.get(str(x), -1) for x in B.ny_date])
    tfm = bars.TF_MIN[B.tf]
    st = ((B.hour.astype(int)*60 + B.minute.astype(int)) - 18*60) % 1440
    end = np.minimum(st + B.n.astype(int), S) if B.tf != '1d' else np.full(len(st), S)
    g = d*S + end
    g[d < 0] = -1
    return g

def walk(inst, d, g0, SL=None, TP=None, TR=None, TRA=None, gend=None):
    """returns (gx, exit_price). d=+1/-1. gend = forced exit at OPEN of minute gend."""
    A = G[inst]; N = len(A['c'])
    gend = min(gend if gend is not None else N-1, N-1)
    x = A['o'][g0]
    if gend <= g0: return g0, x
    if d > 0: h = A['h'][g0:gend]; l = A['l'][g0:gend]; o = A['o'][g0:gend]
    else: h = -A['l'][g0:gend]; l = -A['h'][g0:gend]; o = -A['o'][g0:gend]; x = -x
    lev = np.full(len(h), -np.inf)
    if SL: lev[:] = x - SL
    if TR:
        best = np.maximum.accumulate(h); bp = np.concatenate(([x], best[:-1]))
        act = TRA if TRA is not None else TR
        tl = np.where(bp - x >= act, bp - TR, -np.inf); lev = np.maximum(lev, tl)
    hs = np.nonzero(l <= lev)[0]
    i_s = hs[0] if len(hs) else 10**12
    i_t = 10**12
    if TP:
        ht = np.nonzero(h >= x + TP)[0]
        if len(ht): i_t = ht[0]
    if i_s == 10**12 and i_t == 10**12:
        px = A['o'][gend]; return gend, px
    if i_s <= i_t:
        px = min(lev[i_s], o[i_s]); gx = g0 + i_s
    else:
        px = max(x + TP, o[i_t]); gx = g0 + i_t
    return gx, (px if d > 0 else -px)

def run_sig(inst, sg, sd, SL=None, TP=None, TR=None, TRA=None, hold=None, flat=None, flip=True, one_per_day=False, name=''):
    """sg: signal minute (fill at its open), sd: direction (0 = none). hold: max minutes; flat: slot (e.g. 1370) forced exit same day.
    Sequential: if flat -> enter on any nonzero signal; if in a trade and an opposite signal comes before exit -> flip."""
    order = np.argsort(sg, kind='stable'); sg = np.asarray(sg)[order]; sd = np.asarray(sd)[order]
    m = (sd != 0) & (sg >= 0) & (sg < len(G[inst]['c']) - 1); sg = sg[m]; sd = sd[m]
    if np.ndim(SL): SL = np.asarray(SL)[order][m]
    if np.ndim(TP): TP = np.asarray(TP)[order][m]
    trades = []; i = 0; n = len(sg); used_days = set()
    while i < n:
        g0, d = int(sg[i]), int(sd[i])
        if one_per_day and g0 // S in used_days: i += 1; continue
        ge = len(G[inst]['c']) - 1
        if hold: ge = min(ge, g0 + hold)
        if flat is not None:
            fl = (g0 // S)*S + flat
            if g0 >= fl: i += 1; continue
            ge = min(ge, fl)
        # next opposite signal
        j = i + 1
        if flip:
            opp = np.nonzero(sd[i+1:] == -d)[0]
            if len(opp) and sg[i+1+opp[0]] < ge: ge = int(sg[i+1+opp[0]])
        sl_ = SL[i] if np.ndim(SL) else SL; tp_ = TP[i] if np.ndim(TP) else TP
        gx, px = walk(inst, d, g0, sl_, tp_, TR, TRA, ge)
        trades.append((g0, gx, d, G[inst]['o'][g0], px))
        used_days.add(g0 // S)
        # next signal strictly after exit (flip signal at gx is allowed: sg >= gx)
        k = np.searchsorted(sg, gx, side='left')
        i = max(k, i + 1)
    return dict(inst=inst, name=name, tr=np.array(trades, dtype=float).reshape(-1, 5))

def daily_pnl(st):
    """per-day closed+MTM P&L of 1 contract (EOD marked at slot end), array len ND, plus worst intraday."""
    inst = st['inst']; A = G[inst]; pv = SPEC[inst]['pv']; cost = SPEC[inst]['cost']
    eq = np.zeros(ND*S + 1)   # cumulative equity change at each minute end -> use increments
    inc = np.zeros(ND*S + 1)
    for g0, gx, d, x, px in st['tr']:
        g0 = int(g0); gx = int(gx)
        v = (A['c'][g0:gx] - x)*d*pv
        v = np.concatenate(([-cost*pv], v - cost*pv, [(px - x)*d*pv - cost*pv]))   # value after minute g0-1 (cost), during, at exit
        dv = np.diff(v)
        inc[g0] += v[0]; inc[g0:gx+1] += dv
    cum = np.cumsum(inc[:ND*S]).reshape(ND, S)
    eod = cum[:, -1]; pnl = np.diff(np.concatenate(([0], eod)))
    return pnl
