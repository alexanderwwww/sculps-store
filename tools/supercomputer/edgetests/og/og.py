"""OG veteran rules (Williams / Crabel / Fisher) on NQ and gold, 1m managed, costs in, Lucid account sims."""
import sys, json, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars

INST = {'nq': dict(pt=2.0, cost=1.5, open=(9,30), exit=(15,59)),
        'gold': dict(pt=10.0, cost=0.71, open=(8,20), exit=(13,29))}

def days_for(inst):
    b = bars.load(inst, '1m'); cfg = INST[inst]
    mins = b.hour.astype(int)*60 + b.minute
    o0 = cfg['open'][0]*60+cfg['open'][1]; e0 = cfg['exit'][0]*60+cfg['exit'][1]
    rth = (mins >= o0) & (mins <= e0) & (b.hour >= 6)   # avoid evening bars (hour 18-23 > o0)
    rth &= b.hour < 17
    idx = np.where(rth)[0]
    D = []
    dates = b.ny_date[idx]
    cuts = np.where(np.diff(dates.astype('int64')) != 0)[0] + 1
    for seg in np.split(idx, cuts):
        if len(seg) < 200 if inst=='nq' else len(seg) < 150: continue
        m = mins[seg]
        if m[0] > o0 + 2: continue
        D.append(dict(date=str(b.ny_date[seg[0]]), wd=int(b.weekday[seg[0]]), o=b.o[seg], h=b.h[seg], l=b.l[seg], c=b.c[seg], m=m))
    for d in D:
        d['O'] = d['o'][0]; d['H'] = d['h'].max(); d['L'] = d['l'].min(); d['C'] = d['c'][-1]
    return D

def stop_entry(d, lo_i, hi_i, long_lvl, short_lvl):
    """first 1m bar in [lo_i,hi_i) touching a level -> (i, side, fill)."""
    o, h, l = d['o'], d['h'], d['l']
    for i in range(lo_i, min(hi_i, len(o))):
        up = long_lvl is not None and h[i] >= long_lvl
        dn = short_lvl is not None and l[i] <= short_lvl
        if up and dn:
            if abs(long_lvl - o[i]) <= abs(o[i] - short_lvl): dn = False
            else: up = False
        if up: return i, 1, max(long_lvl, o[i])
        if dn: return i, -1, min(short_lvl, o[i])
    return None

# ---------------- strategies: each returns per-day signal dict or None (causal) -------------
def s_lw_volbo(D, k, p):
    pr = D[k-1]; rng = pr['H'] - pr['L']; d = D[k]
    lv, sv = d['O'] + p*rng, d['O'] - p*rng
    e = stop_entry(d, 0, len(d['o']), lv, sv)
    if not e: return None
    i, s, f = e
    return dict(i=i, side=s, px=f, stop=(sv if s == 1 else lv))

def s_oops(D, k, p=None):
    pr = D[k-1]; d = D[k]
    if d['O'] < pr['L']: lv, sv = pr['L'], None
    elif d['O'] > pr['H']: lv, sv = None, pr['H']
    else: return None
    e = stop_entry(d, 0, len(d['o']), lv, sv)
    if not e: return None
    i, s, f = e
    stop = d['l'][:i+1].min() if s == 1 else d['h'][:i+1].max()   # extreme of the day so far
    return dict(i=i, side=s, px=f, stop=stop)

def stretch(D, k, n=10):
    return np.mean([min(D[j]['H']-D[j]['O'], D[j]['O']-D[j]['L']) for j in range(k-n, k)])

def nr(D, k, n):   # day k-1 is narrowest of last n
    r = [D[j]['H']-D[j]['L'] for j in range(k-n, k)]
    return r[-1] < min(r[:-1])

def s_crabel(D, k, p):
    filt, early = p
    if k < 12: return None
    if filt == 'nr4' and not nr(D, k, 4): return None
    if filt == 'nr7' and not nr(D, k, 7): return None
    if filt == 'id_nr4' and not (nr(D, k, 4) and D[k-1]['H'] <= D[k-2]['H'] and D[k-1]['L'] >= D[k-2]['L']): return None
    st = stretch(D, k); d = D[k]
    lv, sv = d['O'] + st, d['O'] - st
    e = stop_entry(d, 0, early if early else len(d['o']), lv, sv)
    if not e: return None
    i, s, f = e
    return dict(i=i, side=s, px=f, stop=(sv if s == 1 else lv))

def s_acd(D, k, p):
    afrac, orlen, pivf = p
    if k < 11: return None
    d = D[k]; adr = np.mean([D[j]['H']-D[j]['L'] for j in range(k-10, k)])
    A = afrac*adr
    orh, orl = d['h'][:orlen].max(), d['l'][:orlen].min()
    up, dn = orh + A, orl - A
    pr = D[k-1]; P = (pr['H']+pr['L']+pr['C'])/3; M = (pr['H']+pr['L'])/2; dif = abs(P-M)
    ptop, pbot = P+dif, P-dif
    hold = orlen//2; c = d['c']; run_u = run_d = 0
    for i in range(orlen, len(c)-1):
        run_u = run_u+1 if c[i] > up else 0
        run_d = run_d+1 if c[i] < dn else 0
        if run_u >= hold:
            if pivf and d['O'] < pbot: return None   # opened below pivot range: no A-up longs
            return dict(i=i+1, side=1, px=d['o'][i+1], stop=orl)
        if run_d >= hold:
            if pivf and d['O'] > ptop: return None
            return dict(i=i+1, side=-1, px=d['o'][i+1], stop=orh)
    return None

STRATS = {
  'lw_volbo': (s_lw_volbo, [0.25, 0.4, 0.5, 0.6, 0.8, 1.0]),
  'lw_oops': (s_oops, [None]),
  'crabel_orb': (s_crabel, [('all', 0), ('nr4', 0), ('nr7', 0), ('id_nr4', 0), ('all', 60), ('nr4', 60)]),
  'fisher_acd': (s_acd, [(a, orl, pv) for a in (0.05, 0.1, 0.15) for orl in (15, 30) for pv in (0, 1)]),
}

# ---------------- per-micro path for a signal (used for tuning and sim) ----------------
def run_trade(d, sig, N, cfg, day_room):
    """manage minute by minute; exit at stop, at day loss room, or at session end. returns $ net."""
    s, px, stop = sig['side'], sig['px'], sig['stop']
    o, h, l, c = d['o'], d['h'], d['l'], d['c']
    pt = cfg['pt']*N; cost = cfg['cost']*cfg['pt']*N
    # level where open loss + cost hits the day room
    room_px = px - s*(day_room - cost)/pt if day_room is not None else None
    for i in range(sig['i'], len(o)):
        if i > sig['i']:
            if s == 1 and o[i] <= stop: return (o[i]-px)*pt - cost, i
            if s == -1 and o[i] >= stop: return (px-o[i])*pt - cost, i
        worst = l[i] if s == 1 else h[i]
        hit_stop = (worst <= stop) if s == 1 else (worst >= stop)
        hit_room = room_px is not None and ((worst <= room_px) if s == 1 else (worst >= room_px))
        if hit_stop or hit_room:
            lvl = stop if not hit_room else (max(stop, room_px) if s == 1 else min(stop, room_px))
            if hit_stop and hit_room: lvl = max(stop, room_px) if s == 1 else min(stop, room_px)
            return s*(lvl-px)*pt - cost, i
    return s*(c[-1]-px)*pt - cost, len(o)-1

def signals(D, name, p):
    f = STRATS[name][0]
    return {k: f(D, k, p) for k in range(12, len(D))}

def per_micro(D, sigs, cfg, lo, hi):
    tot = []; 
    for k, sg in sigs.items():
        if sg and lo <= D[k]['date'] <= hi and sg['side'] * (sg['px']-sg['stop']) > 0:
            tot.append(run_trade(D[k], sg, 1, cfg, None)[0])
    tot = np.array(tot) if tot else np.zeros(1)
    return dict(n=len(tot), net=round(float(tot.sum())), avg=round(float(tot.mean()), 1), win=round(float((tot > 0).mean()*100), 1))

# ---------------- account simulation ----------------
ACCTS = {
 'lucid50_direct': dict(start=50000, dd=2000, lock=50100, dll=1200, dll_peak=(52100, 0.6), maxm=40, risk=400),
 'lucid50_eval':   dict(start=50000, dd=2000, lock=50100, dll=1200, target=3000, consist=0.4, maxm=40, risk=400),
 'lucid150_direct':dict(start=150000, dd=5000, lock=150100, dll=3000, maxm=100, risk=1000),
}

def sim(D, sigs, cfg, inst, acct, lo, hi, mode):
    A = ACCTS[acct]; bal = peak = A['start']; floor = A['start'] - A['dd']
    burns = passes = 0; days = []; dayp = []
    for k in range(12, len(D)):
        d = D[k]
        if not (lo <= d['date'] <= hi): continue
        dll = A['dll']
        if A.get('dll_peak') and peak > A['dll_peak'][0]: dll = max(dll, A['dll_peak'][1]*(peak-A['start']))
        if inst == 'nq': dll = min(dll, 2000)                          # Alex rule 42
        if inst == 'gold' and mode == 'rule41': dll = min(dll, 500)    # Alex rule 41
        room = min(dll, bal - floor)                                   # never cross the floor
        pnl = 0.0; sg = sigs.get(k)
        if sg and sg['side']*(sg['px']-sg['stop']) > 0:
            dist = abs(sg['px']-sg['stop']) + cfg['cost']
            maxm = A['maxm'] if not (inst == 'gold' and mode == 'rule41') else 15
            risk = min(A['risk'], 400 if (inst == 'gold' and mode == 'rule41') else A['risk'])
            N = int(min(maxm, risk // (dist*cfg['pt'])))
            if N >= 1:
                pnl, _ = run_trade(d, sg, N, cfg, room)
                days.append(pnl)
        dayp.append(pnl)
        bal += pnl
        if bal <= floor + 1e-6:
            burns += 1; bal = peak = A['start']; floor = A['start']-A['dd']; acc_days = []; continue
        peak = max(peak, bal); floor = min(max(floor, peak - A['dd']), A['lock']) if floor < A['lock'] else floor
        if A.get('target'):
            prof = bal - A['start']
            if prof >= A['target']:
                # consistency: best day of this attempt <= 40% of profit
                att = dayp[-(len(dayp)-getattr(sim, '_mark', 0)):] if False else None
            # track attempt days separately
    return dayp, days, burns

def sim_full(D, sigs, cfg, inst, acct, lo, hi, mode):
    A = ACCTS[acct]
    def fresh(): return dict(bal=A['start'], peak=A['start'], floor=A['start']-A['dd'], days=[])
    st = fresh(); burns = passes = 0; dayp = []; traded = []
    for k in range(12, len(D)):
        d = D[k]
        if not (lo <= d['date'] <= hi): continue
        dll = A['dll']
        if A.get('dll_peak') and st['peak'] > A['dll_peak'][0]: dll = max(dll, A['dll_peak'][1]*(st['peak']-A['start']))
        if inst == 'nq': dll = min(dll, 2000)
        if inst == 'gold' and mode == 'rule41': dll = min(dll, 500)
        room = max(0.0, min(dll, st['bal'] - st['floor']))
        pnl = 0.0; sg = sigs.get(k)
        if sg and sg['side']*(sg['px']-sg['stop']) > 0 and room > 0:
            dist = abs(sg['px']-sg['stop']) + cfg['cost']
            g41 = inst == 'gold' and mode == 'rule41'
            maxm = 15 if g41 else A['maxm']; risk = min(A['risk'], 400) if g41 else A['risk']
            N = int(min(maxm, risk // (dist*cfg['pt'])))
            if FIXED: N = min(maxm, FIXED[(inst, acct)])
            if N >= 1:
                pnl, _ = run_trade(d, sg, N, cfg, room); traded.append(pnl)
        dayp.append(pnl); st['days'].append(pnl); st['bal'] += pnl
        if st['bal'] <= st['floor'] + 1.0:
            burns += 1; st = fresh(); continue
        st['peak'] = max(st['peak'], st['bal'])
        if st['floor'] < A['lock']: st['floor'] = min(max(st['floor'], st['peak']-A['dd']), A['lock'])
        if A.get('target'):
            prof = st['bal'] - A['start']
            if prof >= A['target'] and max(st['days']) <= A['consist']*prof:
                passes += 1; st = fresh()
    dp = np.array(dayp) if dayp else np.zeros(1); tr = np.array(traded) if traded else np.zeros(1)
    return dict(days=len(dayp), traded=len(traded), per_day=round(float(dp.mean())), total=round(float(dp.sum())),
                win_pct=round(float((tr > 0).mean()*100), 1), worst_day=round(float(dp.min())), best_day=round(float(dp.max())),
                days_1000=int((dp >= 1000).sum()), burns=burns, **({'passes': passes} if A.get('target') else {}))

FIXED = None
TUNE = ('2026-01-01', '2026-06-11'); TEST = ('2026-06-12', '2026-12-11'); Y26 = ('2026-01-01', '2026-12-11'); Y25 = ('2025-01-01', '2025-12-31')

def main():
    out = {}
    for inst in ('nq', 'gold'):
        D = days_for(inst); cfg = INST[inst]
        print(inst, len(D), D[0]['date'], D[-1]['date'], flush=True)
        for name, (f, grid) in STRATS.items():
            tune = []
            cache = {}
            for p in grid:
                sg = signals(D, name, p); cache[str(p)] = sg
                tune.append((per_micro(D, sg, cfg, *TUNE)['net'], p, per_micro(D, sg, cfg, *TUNE)))
            tune.sort(key=lambda x: -x[0]); best = tune[0][1]; sg = cache[str(best)]
            res = dict(tune=[(str(p), m) for _, p, m in tune], chosen=str(best),
                       per_micro={w: per_micro(D, sg, cfg, *r) for w, r in (('test', TEST), ('y2026', Y26), ('y2025', Y25), ('all', ('2020-01-01', '2026-12-31')))})
            modes = ['firm'] if inst == 'nq' else ['rule41', 'firm']
            global FIXED
            for sizing, fx in (('risk', None), ('fixed', {('nq','lucid50_direct'):10,('nq','lucid50_eval'):10,('nq','lucid150_direct'):30,('gold','lucid50_direct'):5,('gold','lucid50_eval'):5,('gold','lucid150_direct'):15})):
                FIXED = fx
                for mode in modes:
                    for acct in ACCTS:
                        for w, r in (('test', TEST), ('y2026', Y26), ('y2025', Y25)):
                            res[f'{acct}|{mode}|{sizing}|{w}'] = sim_full(D, sg, cfg, inst, acct, *r, mode)
            out[f'{inst}:{name}'] = res
            print(inst, name, 'chosen', best, res['per_micro'], flush=True)
    json.dump(out, open('/tmp/claude-0/s/243845055370/scratchpad/og/backtest/results.json', 'w'), indent=1)

if __name__ == '__main__':
    main()
