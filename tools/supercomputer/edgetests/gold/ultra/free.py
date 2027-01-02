# free family: multi-day breakout trend following on micro gold (MGC), with a wallet-aware risk engine. Alex, 12 Dec 2026.
# Every decision uses bars <= i (the signal bar's own close included) and daily ranges/closes of days that are already closed.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
from collections import deque

DEFAULTS = dict(
    NB=384,        # breakout lookback in 30-min bars (46 bars = 1 trading day)
    ATRD=10,       # DA = mean daily range of the last ATRD closed days
    SL=0.3,        # initial stop, x DA
    TR=0.3,        # trailing stop, x DA behind the best 30-min close since entry
    TACT=0.0,      # trailing starts once the best close is +TACT x DA
    TP=0.0,        # take profit, x DA (0 = none)
    BE=0.0,        # once the best close is +BE x DA, the stop goes to entry + BEOFF x DA (0 = off)
    BEOFF=0.05,
    MAXD=0,        # time exit after MAXD trading days (0 = none)
    EMA=0,         # trend filter: only trade the side of the slope of the EMA of daily closes over EMA days (0 = off)
    ERN=0,         # trend-strength filter: efficiency ratio of the last ERN daily closes (net move / sum of daily moves) ...
    ERT=0.3,       # ... must be >= ERT for a new entry (0 = off)
    HS=0, HE=24,   # new entries only when the signal bar's NY hour h satisfies HS <= h < HE
    RISK=0.3,      # share of (room - BUF) lost if the initial stop is hit
    BUF=150.0,     # $ always kept between any stop and the wallet floor
    KEEP=0.0,      # $ of room a position of 2+ micros may never use (protects the wallet from freezing after a give-back)
    LOWR=1.0,      # a 1-micro trade may risk at most LOWR x (room - BUF)
    ROOMCAP=2000.0,# sizing never uses more room than this (intraday room can exceed $2,000 after a winning day; 0 = no cap)
    MAXM=40,
    SHRINK=1,      # room too small for 1 micro at the normal stop: trade 1 micro with the stop pulled in to fit (if >= SMIN pts)
    SMIN=6.0,
    ADD=0,         # pyramid: at most ADD adds per trade
    ADDST=0.5,     # add when the close is +ADDST x DA beyond the last fill and is a fresh breakout
    ARISK=0.6,     # after an add the whole position may lose at most ARISK x (room - BUF) at the current stop
    DGAP=25.0,     # pts of overnight gap a held position must survive (checked at 16:00 NY)
    WGAP=120.0,    # pts of weekend gap (checked Friday 16:00 NY)
    COOL=0,        # bars to wait after an exit before a new entry
)

def make(**kw):
    P = dict(DEFAULTS); P.update(kw)
    NB = max(2, int(round(P['NB']))); ATRD = max(2, int(round(P['ATRD']))); EMAN = int(round(P['EMA']))
    MAXD = int(round(P['MAXD'])); ADD = int(round(P['ADD'])); COOL = int(round(P['COOL'])); MAXM = int(P['MAXM'])
    def factory(D):
        n = D.n; H, L, C = D.h, D.l, D.c
        nd = len(D.days)
        # daily range average and daily-close EMA known at bar i (closed days only)
        rng = [D.dH[k] - D.dL[k] for k in range(nd)]
        pre = [0.0]
        for r in rng: pre.append(pre[-1] + r)
        ema = [0.0] * nd; slope = [0] * nd   # slope[k]: sign of the EMA change on the close of day k
        if EMAN > 0:
            a = 2.0 / (EMAN + 1); e = D.dC[0]
            for k in range(nd):
                ne = e + a * (D.dC[k] - e); slope[k] = 1 if ne > e else (-1 if ne < e else 0); e = ne; ema[k] = e
        ERNN = int(round(P['ERN'])); er = [0.0] * nd
        if ERNN > 0:
            for k in range(nd):
                if k >= ERNN:
                    net = abs(D.dC[k] - D.dC[k - ERNN]); tot = sum(abs(D.dC[j] - D.dC[j - 1]) for j in range(k - ERNN + 1, k + 1))
                    er[k] = net / tot if tot > 0 else 0.0
        DA = [0.0] * n; TS = [0] * n; ER = [1.0] * n
        for i in range(n):
            k = D.dayidx[i]; kk = k + 1 if D.day_last[k] == i else k     # number of closed days at bar i
            lo = max(0, kk - ATRD)
            DA[i] = (pre[kk] - pre[lo]) / (kk - lo) if kk > lo else rng[0]
            TS[i] = slope[kk - 1] if (EMAN > 0 and kk >= 1) else 0
            if ERNN > 0: ER[i] = er[kk - 1] if kk >= 1 else 0.0
        # prior-NB-bar high / low (bars i-NB .. i-1)
        HH = [None] * n; LL = [None] * n; dq = deque(); dl = deque()
        for i in range(n):
            if i >= NB: HH[i] = H[dq[0]]; LL[i] = L[dl[0]]
            while dq and H[dq[-1]] <= H[i]: dq.pop()
            dq.append(i)
            while dq[0] <= i - NB: dq.popleft()
            while dl and L[dl[-1]] >= L[i]: dl.pop()
            dl.append(i)
            while dl[0] <= i - NB: dl.popleft()
        BUF = P['BUF']
        class S:
            def __init__(self):
                self.best = None; self.stop = None; self.entry_px = None; self.lastfill = None
                self.adds = 0; self.entry_day = None; self.last_exit = -10**9; self.prevpos = 0; self.unit = None
            def _out(self, i):
                self.prevpos = 0; self.last_exit = i
                return {'target': 0}
            def on_bar(self, i, ctx):
                c = C[i]; da = DA[i]
                if self.prevpos != 0 and ctx.pos == 0: self.last_exit = i     # stopped / taken by the harness
                self.prevpos = ctx.pos
                sig = 0
                if HH[i] is not None:
                    if c > HH[i]: sig = 1
                    elif c < LL[i]: sig = -1
                if ctx.pos == 0:
                    if sig == 0 or i - self.last_exit < COOL: return None
                    if EMAN > 0 and TS[i] != sig: return None
                    if ERNN > 0 and ER[i] < P['ERT']: return None
                    h = D.hr[i]
                    if not (P['HS'] <= h < P['HE']): return None
                    if D.wd[i] == 4 and h >= 12: return None          # no new trade into the weekend
                    if D.hr[i] == 16: return None                       # no entry into the 17:00 mark / overnight gap
                    rs = (min(ctx.room, P['ROOMCAP']) if P['ROOMCAP'] > 0 else ctx.room)
                    cap = rs - BUF
                    if cap <= 0: return None
                    dist = P['SL'] * da
                    per = dist * PT + 2 * SIDE_COST
                    sz = int((max(0.0, rs - max(BUF, P['KEEP'])) * P['RISK']) // per)
                    if sz < 1:
                        if cap * P['LOWR'] > per: sz = 1
                        elif P['SHRINK']:
                            d2 = (cap * P['LOWR'] * 0.9 - 2 * SIDE_COST) / PT
                            if d2 < P['SMIN']: return None
                            dist = d2; sz = 1
                        else: return None
                    sz = min(MAXM, sz)
                    self.best = c; self.entry_px = c; self.lastfill = c; self.adds = 0; self.unit = da
                    self.entry_day = D.dayidx[i]
                    self.stop = c - sig * dist
                    od = {'target': sig * sz, 'stop': self.stop}
                    if P['TP'] > 0: od['take'] = c + sig * P['TP'] * da
                    self.prevpos = sig * sz
                    return od
                s = 1 if ctx.pos > 0 else -1; q = abs(ctx.pos); u = self.unit or da
                if self.stop is None: self.stop = ctx.stop if ctx.stop is not None else c - s * P['SL'] * u
                if self.best is None: self.best = c
                if self.entry_px is None: self.entry_px = ctx.avg
                self.best = max(self.best, c) if s > 0 else min(self.best, c)
                if MAXD and D.dayidx[i] - self.entry_day >= MAXD and D.hr[i] == 16 and D.mn[i] == 0:
                    return self._out(i)
                run = (self.best - self.entry_px) * s
                if P['BE'] > 0 and run >= P['BE'] * u:
                    ns = self.entry_px + s * P['BEOFF'] * u
                    self.stop = max(self.stop, ns) if s > 0 else min(self.stop, ns)
                if run >= P['TACT'] * u:
                    ns = self.best - s * P['TR'] * u
                    self.stop = max(self.stop, ns) if s > 0 else min(self.stop, ns)
                tgt = ctx.pos
                if ADD and self.adds < ADD and sig == s and (c - self.lastfill) * s >= P['ADDST'] * u and not (D.wd[i] == 4 and D.hr[i] >= 12) and D.hr[i] != 16:
                    dist = abs(c - self.stop)
                    capa = ((min(ctx.room, P['ROOMCAP']) if P['ROOMCAP'] > 0 else ctx.room) - max(BUF, P['KEEP'])) * P['ARISK']
                    if dist > 0 and capa > 0:
                        newq = min(MAXM, int(capa // (dist * PT + 2 * SIDE_COST)))
                        if newq > q:
                            tgt = s * newq; self.adds += 1; self.lastfill = c
                qq = abs(tgt)
                # wallet stop: never beyond the price where equity = floor + BUF; a 2+ micro position also keeps KEEP of room
                if qq >= 2 and ctx.room - max(BUF, P['KEEP']) <= 0:
                    tgt = s; qq = 1
                allowed = ctx.room - BUF
                if qq >= 2: allowed = ctx.room - max(BUF, P['KEEP'])
                elif P['KEEP'] > 0: allowed = max(ctx.room - P['KEEP'], P['LOWR'] * (ctx.room - BUF))
                if allowed > 0:
                    lim = c - s * allowed / (qq * PT)
                    self.stop = max(self.stop, lim) if s > 0 else min(self.stop, lim)
                else:
                    return self._out(i)
                # gap cover at 16:00 NY (decided now, filled 16:30): survive DGAP (WGAP on Friday) against
                if D.hr[i] == 16 and D.mn[i] == 0:
                    g = P['WGAP'] if D.wd[i] == 4 else P['DGAP']
                    if g > 0:
                        fit = int(max(0.0, min(ctx.room, 2000.0) - BUF) // (g * PT))
                        if fit < qq:
                            if fit == 0: return self._out(i)
                            tgt = s * fit
                if (s > 0 and c <= self.stop) or (s < 0 and c >= self.stop):
                    return self._out(i)
                self.prevpos = tgt
                if tgt != ctx.pos or self.stop != ctx.stop:
                    od = {'stop': self.stop}
                    if tgt != ctx.pos: od['target'] = tgt
                    return od
                return None
        return S()
    return factory

# chosen 13 Dec 2026 (see fr_search_log.txt). Tuned on IS only; ERT/ADDST/ARISK/SMIN are inert here (ERN=0, ADD=0, SHRINK=0).
BEST = dict(DEFAULTS)
BEST.update({"NB": 1380, "ATRD": 10, "SL": 0.25, "TR": 0.5, "TACT": 1.0, "TP": 1.5, "BE": 0.2, "BEOFF": 0.05, "MAXD": 1,
             "EMA": 10, "ERN": 0, "ERT": 0.4, "HS": 0, "HE": 24, "RISK": 0.4, "BUF": 200, "KEEP": 400, "LOWR": 0.5,
             "ROOMCAP": 0, "MAXM": 40, "SHRINK": 0, "SMIN": 5, "ADD": 0, "ADDST": 1.0, "ARISK": 0.7, "DGAP": 25.0,
             "WGAP": 120.0, "COOL": 4})

if __name__ == '__main__':
    show(backtest(make(**BEST), model='A', flat_weekend=False), 'free BEST, model A, weekend held')
    show(backtest(make(**BEST), model='A', flat_weekend=True), 'free BEST, model A, flat every Friday close')
    print('look-ahead check:', lookahead_check(make(**BEST)))
