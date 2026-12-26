# Lucid account simulator for a PORTFOLIO of streams with sizing policies. EOD model (17:00 NY mark incl. open trades),
# soft DLL (flat for the rest of the day, account kept), Alex rule 42 (NQ day -$2,000 -> NQ flat for the day),
# optional rule 41 (gold day -$500 -> gold flat, gold max 15 micro). Sizes fixed at entry from the PREVIOUS EOD state (no lookahead).
import sys, numpy as np
sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/k1000/pf')
from eng import G, S, SPEC, DAYS, ND
ACC = {
 'A_eval50':   dict(start=50000,  mll=2000, lock=50100,  dll=1200, dyn=None,  mx=40,  target=3000, cons=0.4),
 'B_direct50': dict(start=50000,  mll=2000, lock=50100,  dll=1200, dyn=52100, mx=40,  target=None, cons=None),
 'C_direct150':dict(start=150000, mll=5000, lock=150100, dll=3000, dyn=155100,mx=100, target=None, cons=None),
 'D_eval150':  dict(start=150000, mll=4500, lock=150100, dll=3000, dyn=None,  mx=100, target=9000, cons=0.4),
 'D_eval150_noDLL': dict(start=150000, mll=4500, lock=150100, dll=None, dyn=None, mx=100, target=9000, cons=0.4),
}
W = {'tune':('2026-01-01','2026-06-11'),'test':('2026-06-12','2026-12-11'),'full2026':('2026-01-01','2026-12-11'),'y2025':('2025-01-01','2025-12-31')}
WD = np.array([np.datetime64(d,'D').astype('datetime64[D]').item().weekday() for d in DAYS])

def prep(streams):
    """per stream: trades with day of entry; virtual closed-trade results for equity filters."""
    P = []
    for st in streams:
        tr = st['tr']; inst = st['inst']; pv = SPEC[inst]['pv']; cost = SPEC[inst]['cost']
        res = ((tr[:,4]-tr[:,3])*tr[:,2] - cost)*pv if len(tr) else np.zeros(0)
        P.append(dict(inst=inst, tr=tr, res=res, d0=(tr[:,0]//S).astype(int), dx=(tr[:,1]//S).astype(int), pnl=st['pnl'], name=st['name']))
    return P

def val(inst, g, x, d, gx, px, s0, s1):
    """1-contract value (incl. cost) on minutes s0..s1-1 (global)."""
    A = G[inst]; pv = SPEC[inst]['pv']; cost = SPEC[inst]['cost']
    gg = np.arange(s0, s1)
    v = np.where(gg < g, 0.0, np.where(gg < gx, (A['c'][s0:s1]-x)*d*pv - cost*pv, (px-x)*d*pv - cost*pv))
    adv_px = np.where(d > 0, A['l'][s0:s1], A['h'][s0:s1])
    a = np.where(gg < g, 0.0, np.where(gg < gx, (adv_px-x)*d*pv - cost*pv, (px-x)*d*pv - cost*pv))
    return v, a

def sim(P, w, acc, win, rule41=False, rule42=True, pol=None, ret_days=False):
    """w: base micros per stream. pol: dict(kind='fixed'|'cushion'|'cfirst', R=risk $ per 1x, f0, fmax,
       ecN=consecutive-loss filter, ecL=trailing-days filter, dow=list of allowed weekday sets per stream, brake=(dd, mult))."""
    pol = pol or {}; A_ = ACC[acc]; a, b = W[win]
    days = np.nonzero((DAYS >= a) & (DAYS <= b))[0]
    start = A_['start']; mx = A_['mx']
    def fresh(): return dict(bal=start, peak=start, floor=start-A_['mll'], dll=A_['dll'], dynon=False, nd=0, best=0, prof=0, passed=None, maxday=0)
    st = fresh(); total = 0.0; burns = []; dips = 0; passes = []; daily = []; worst = 0; ntr = 0; wins = 0
    open_ = []   # dicts: k, g0, gx, d, x, px, n
    ks = range(len(P))
    for di in days:
        s0 = di*S; s1 = s0 + S
        # --- size factor from previous EOD
        cush = st['bal'] - st['floor']
        kind = pol.get('kind', 'fixed')
        if kind == 'fixed': f = pol.get('f', 1.0)
        elif kind == 'cushion': f = min(pol.get('fmax', 99), max(pol.get('fmin', 0), cush / pol['R']))
        elif kind == 'cfirst':
            locked = st['floor'] >= A_['lock'] - 1e-6
            f = pol['f0'] if not locked else min(pol.get('fmax', 99), max(pol['f0'], cush / pol['R']))
        if 'brake' in pol and st['peak'] - st['bal'] > pol['brake'][0]: f *= pol['brake'][1]
        # --- new trades today
        new = []
        for k in ks:
            p = P[k]; idx = np.nonzero(p['d0'] == di)[0]
            if not len(idx) or w[k] <= 0: continue
            if 'dow' in pol and WD[di] not in pol['dow'][k]: continue
            if 'allow' in pol and not pol['allow'][di, k]: continue
            if pol.get('ecN'):   # stream off after N consecutive losers (virtual results closed before today)
                done = p['res'][p['dx'] < di]
                if len(done) >= pol['ecN'] and (done[-pol['ecN']:] < 0).all(): continue
            if pol.get('ecL'):
                lo = max(0, di - pol['ecL'])
                if p['pnl'][lo:di].sum() < pol.get('ecMin', 0): continue
            for i in idx:
                g0, gx, d, x, px = p['tr'][i]
                n = int(round(w[k]*f))
                if p['inst'] == 'gold' and rule41: n = min(n, 15)
                if n <= 0: continue
                new.append(dict(k=k, inst=p['inst'], g0=int(g0), gx=int(gx), d=d, x=x, px=px, n=n, kill=None))
        new.sort(key=lambda t: t['g0'])
        for t in new:
            used = sum(o['n'] for o in open_ if o['gx'] > t['g0'] and o['kill'] is None and o['g0'] <= t['g0'])
            t['n'] = min(t['n'], mx - used)
            if t['n'] > 0: open_.append(t)
        act = [o for o in open_ if o['g0'] < s1 and o['kill'] is None and o['gx'] >= s0]
        # base values
        def curves(act):
            tot = np.zeros(S); nq = np.zeros(S); gd = np.zeros(S); adv = np.zeros(S)
            for o in act:
                v, av = val(o['inst'], o['g0'], o['x'], o['d'], o['gx'] if o['kill'] is None else min(o['gx'], o['kill']),
                            o['px'] if o['kill'] is None else o['kpx'], s0, s1)
                base = 0.0
                if o['g0'] < s0:
                    vb, _ = val(o['inst'], o['g0'], o['x'], o['d'], o['gx'], o['px'], s0-1, s0); base = vb[0]
                c = (v - base)*o['n']; tot += c; adv += (av - base)*o['n']
                if o['inst'] == 'nq': nq += c
                else: gd += c
            return tot, nq, gd, adv
        dayact = act
        for it in range(4):
            tot, nq, gd, adv = curves(dayact)
            ev = []
            if rule42:
                h = np.nonzero(nq <= -2000)[0]
                if len(h): ev.append((h[0], 'nq'))
            if rule41:
                h = np.nonzero(gd <= -500)[0]
                if len(h): ev.append((h[0], 'gold'))
            if st['dll']:
                h = np.nonzero(tot <= -st['dll'])[0]
                if len(h): ev.append((h[0], 'all'))
            ev = [e for e in ev if not any(o.get('kslot') == e[0] for o in dayact)]
            if not ev: break
            s, what = min(ev)
            g = s0 + s
            changed = False
            for o in dayact:
                if o['kill'] is not None: continue
                if what != 'all' and o['inst'] != what: continue
                if o['g0'] > g:      # not entered yet -> cancelled
                    o['kill'] = o['g0']; o['kpx'] = o['x']; o['n_cancel'] = True; changed = True; continue
                if o['gx'] <= g: continue
                o['kill'] = g; o['kpx'] = G[o['inst']]['c'][g]; o['kslot'] = s; changed = True
            # cancelled trades contribute 0: zero their size
            for o in dayact:
                if o.get('n_cancel'): o['n'] = 0
            if not changed: break
        eodp = tot[-1]
        # intraday dip below floor (flag)
        if (st['bal'] + adv.min()) <= st['floor']: dips += 1
        bal = st['bal'] + eodp; total += eodp; daily.append(eodp); worst = min(worst, eodp)
        # closed trades stats
        for o in dayact:
            ex = o['gx'] if o['kill'] is None else o['kill']
            if s0 <= ex < s1 and o['n'] > 0:
                ntr += 1
                pv = SPEC[o['inst']]['pv']; cst = SPEC[o['inst']]['cost']
                r = ((o['px'] if o['kill'] is None else o['kpx']) - o['x'])*o['d'] - cst
                wins += r > 0
        open_ = [o for o in open_ if (o['gx'] if o['kill'] is None else o['kill']) >= s1 and o['n'] > 0]
        st['nd'] += 1
        if bal <= st['floor']:
            burns.append(str(DAYS[di])); st = fresh(); open_ = []; continue
        st['bal'] = bal; st['prof'] = bal - start
        st['maxday'] = max(st['maxday'], eodp)
        if A_['target'] and st['passed'] is None and st['prof'] >= A_['target'] and st['maxday'] <= A_['cons']*st['prof']:
            st['passed'] = st['nd']; passes.append(st['nd'])
        if bal > st['peak']: st['peak'] = bal
        st['floor'] = max(st['floor'], min(st['peak'] - A_['mll'], A_['lock']))
        if A_['dyn'] and st['peak'] > A_['dyn']: st['dynon'] = True
        if st['dynon']: st['dll'] = max(st['dll'], 0.6*(st['peak'] - start))
    nd = len(days)
    out = dict(per_day=total/nd, total=total, burns=len(burns), burn_days=burns, dips=dips, passes=passes, worst=worst, ntr=ntr,
               win=100*wins/max(ntr,1), days=nd, end_cushion=st['bal']-st['floor'])
    if ret_days: out['daily'] = daily
    return out
