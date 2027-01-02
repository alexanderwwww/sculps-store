"""Larry Williams Smash Day patterns (naked-close reversal + hidden smash), MNQ + MGC, faithful rules, zero tuned parameters.
Signal on daily bar D (18:00-17:00 NY session):
  naked buy : C < prior L      naked sell : C > prior H
  hidden buy: C > prior C and close in bottom 25% of range   hidden sell: C < prior C and close in top 25%
Entry: session D+1 only, buy stop 1 tick above D high (sell stop 1 tick below D low); fill at max(level, bar open).
Stop: 1 tick beyond D's other extreme. Both a buy and a sell setup on the same day -> skipped.
faithful : exit at the first session OPEN (18:00 bar) where open is beyond entry in profit (bailout), else the stop. Multi-day.
lucid    : same, but flat at 16:45 NY (Lucid auto-flat), so the bailout open is never reached; exit = stop or 16:45.
Accounts: Lucid 50K Direct, 50K eval, 150K Direct, DLL/floor enforced minute by minute on closed+open P&L.
Sizing: risk budget / (stop distance*pt + cost), min 1 micro, capped at account max (and 15 for gold rule41)."""
import sys, json, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars
INST = {'nq': dict(pt=2.0, cost=1.5, tick=0.25), 'gold': dict(pt=10.0, cost=0.71, tick=0.1)}
WIN = {'test': ('2026-06-12', '2026-12-11'), 'y2026': ('2026-01-01', '2026-12-11'), 'y2025': ('2025-01-01', '2025-12-31'), 'all': ('2020-01-01', '2026-12-31')}
ACCTS = {'lucid50_direct': dict(start=50000, dd=2000, lock=50100, dll=1200, dll_peak=(52100, .6), maxm=40, risk=600),
         'lucid50_eval': dict(start=50000, dd=2000, lock=50100, dll=1200, target=3000, consist=.4, maxm=40, risk=600),
         'lucid150_direct': dict(start=150000, dd=5000, lock=150100, dll=3000, maxm=100, risk=1500)}
CUT = 16*60 + 45

def prep(inst):
    m = bars.load(inst, '1m'); d = bars.load(inst, '1d'); tk = INST[inst]['tick']
    dates = m.ny_date; cuts = np.where(np.diff(dates.astype('int64')) != 0)[0] + 1
    segs = np.split(np.arange(len(m)), cuts)
    S = [dict(date=str(dates[s[0]]), seg=s) for s in segs]
    dd = {str(x): k for k, x in enumerate(d.ny_date)}
    kinds = {}
    for k in range(1, len(S)):
        # previous daily bar = the most recent complete daily bar before this session
        j = dd.get(S[k-1]['date'])
        if j is None or j < 1: continue
        H, L, C, pH, pL, pC = d.h[j], d.l[j], d.c[j], d.h[j-1], d.l[j-1], d.c[j-1]
        rg = H - L
        if rg <= 0: continue
        buy = sell = None
        if C < pL: buy = 'naked'
        elif C > pC and (C - L) <= 0.25*rg: buy = 'hidden'
        if C > pH: sell = 'naked'
        elif C < pC and (H - C) <= 0.25*rg: sell = 'hidden'
        if buy and sell: continue
        if buy: kinds[k] = dict(side=1, lvl=H + tk, stop=L - tk, kind=buy)
        if sell: kinds[k] = dict(side=-1, lvl=L - tk, stop=H + tk, kind=sell)
    mins = (m.hour.astype(int)*60 + m.minute.astype(int))
    return m, S, kinds, mins

def sim(inst, m, S, sig, mins, variant, lo, hi, acct=None, mode='firm', kinds=('naked', 'hidden')):
    c = INST[inst]; pt, cost = c['pt'], c['cost']
    A = ACCTS[acct] if acct else None
    g41 = inst == 'gold' and mode == 'rule41'
    O, Hh, Ll, Cc = m.o, m.h, m.l, m.c
    def fresh():
        if not A: return dict(bal=0., floor=-1e18, peak=0., days=[])
        return dict(bal=float(A['start']), floor=float(A['start']-A['dd']), peak=float(A['start']), days=[])
    st = fresh(); pos = None; burns = passes = 0; dayp = []; trades = []; sizes = []; kindres = {}
    for k, d in enumerate(S):
        if not (lo <= d['date'] <= hi): continue
        seg = d['seg']
        # start-of-day marked equity
        unreal0 = 0.
        if pos: unreal0 = pos['s']*(O[seg[0]] if False else pos['mark'] - pos['e'])*pt*pos['N']
        E0 = st['bal'] + unreal0
        if A:
            dll = A['dll']
            if A.get('dll_peak') and st['peak'] > A['dll_peak'][0]: dll = max(dll, A['dll_peak'][1]*(st['peak']-A['start']))
            if inst == 'nq': dll = min(dll, 2000.)        # rule 42
            if g41: dll = min(dll, 500.)                  # rule 41
            room = max(0., min(dll, E0 - st['floor']))
        else:
            room = 1e18
        done = room <= 0
        pend = sig.get(k) if (sig.get(k) and sig[k]['kind'] in kinds) else None
        burned = False
        def close(px, why):
            nonlocal pos
            pnl = pos['s']*(px - pos['e'])*pt*pos['N'] - cost*pt*pos['N']
            st['bal'] += pnl; trades.append(pnl); kindres.setdefault(pos['kind'], []).append(pnl/pos['N']); pos = None
        for q, i in enumerate(seg):
            mi = mins[i]
            if pos:
                s = pos['s']
                if q == 0 and variant == 'faithful' and s*(O[i] - pos['e']) > 0:
                    close(O[i], 'bailout')
                elif variant == 'lucid' and mi >= CUT and mi < 18*60:
                    close(O[i], 'cut')
                else:
                    if (s == 1 and O[i] <= pos['stop']) or (s == -1 and O[i] >= pos['stop']): close(O[i], 'stop')
                    else:
                        thr = pos['e'] + s*(E0 - st['bal'] + cost*pt*pos['N'] - room)/(pt*pos['N']) if A else None
                        if A and ((s == 1 and O[i] <= thr) or (s == -1 and O[i] >= thr)):
                            close(O[i], 'dll'); done = True
                        else:
                            w = Ll[i] if s == 1 else Hh[i]
                            lv = []
                            if (s == 1 and w <= pos['stop']) or (s == -1 and w >= pos['stop']): lv.append((pos['stop'], 'stop'))
                            if A and ((s == 1 and w <= thr) or (s == -1 and w >= thr)): lv.append((thr, 'dll'))
                            if lv:
                                px, why = (max(lv) if s == 1 else min(lv))
                                close(px, why)
                                if why == 'dll': done = True
                if pos is None and A and st['bal'] <= st['floor'] + 1: burned = True; break
            if pos is None and pend and not done and (variant == 'faithful' or not (CUT <= mi < 18*60)):
                s = pend['side']; lvl = pend['lvl']
                if (s == 1 and Hh[i] >= lvl) or (s == -1 and Ll[i] <= lvl):
                    e = max(lvl, O[i]) if s == 1 else min(lvl, O[i])
                    dist = abs(e - pend['stop'])*pt + cost*pt
                    if A:
                        maxm = 15 if g41 else A['maxm']; risk = 400. if g41 else A['risk']
                        N = int(max(1, min(maxm, risk // dist)))
                    else: N = 1
                    pos = dict(s=s, e=e, stop=pend['stop'], N=N, kind=pend['kind'], mark=e); sizes.append(N); pend = None
                    # entry bar: conservative, stop or DLL touched later in this same minute -> hit
                    w = Ll[i] if s == 1 else Hh[i]
                    if (s == 1 and w <= pos['stop']) or (s == -1 and w >= pos['stop']): close(pos['stop'], 'stop')
                    elif A:
                        thr = pos['e'] + s*(E0 - st['bal'] + cost*pt*N - room)/(pt*N)
                        if (s == 1 and w <= thr) or (s == -1 and w >= thr): close(thr, 'dll'); done = True
                    if pos is None and A and st['bal'] <= st['floor'] + 1: burned = True; break
            if pos: pos['mark'] = Cc[i]
        if pos and not burned and variant == 'lucid': close(Cc[seg[-1]], 'session_end')   # data ends before 16:45 (NQ CFD 16:14) or early close
        if pos is None and A and not burned and st['bal'] <= st['floor'] + 1: burned = True
        if burned:
            dayp.append(st['bal'] - E0); burns += 1; st = fresh(); pos = None; continue
        eq = st['bal'] + (pos['s']*(pos['mark'] - pos['e'])*pt*pos['N'] if pos else 0.)
        dp = eq - E0; dayp.append(dp); st['days'].append(dp)
        if A:
            if eq <= st['floor'] + 1: burns += 1; st = fresh(); pos = None; continue
            st['peak'] = max(st['peak'], eq)
            if st['floor'] < A['lock']: st['floor'] = min(max(st['floor'], st['peak'] - A['dd']), A['lock'])
            if A.get('target') and pos is None:
                pr = st['bal'] - A['start']
                if pr >= A['target'] and max(st['days']) <= A['consist']*pr: passes += 1; st = fresh()
    dp = np.array(dayp) if dayp else np.zeros(1); t = np.array(trades)
    return dict(days=len(dayp), trades=len(t), per_day=round(float(dp.mean()), 1), total=round(float(dp.sum())),
                win=round(float((t > 0).mean()*100), 1) if len(t) else 0., worst=round(float(dp.min())), best=round(float(dp.max())),
                burns=burns, passes=(passes if A and A.get('target') else None), med_size=int(np.median(sizes)) if sizes else 0,
                kinds={k: dict(n=len(v), net=round(float(np.sum(v))), win=round(float((np.array(v) > 0).mean()*100), 1)) for k, v in kindres.items()})

def main():
    out = {}; lines = []
    for inst in ('nq', 'gold'):
        m, S, sig, mins = prep(inst)
        for var in ('faithful', 'lucid'):
            pm = {w: sim(inst, m, S, sig, mins, var, *r) for w, r in WIN.items()}
            out[f'{inst}|{var}|per_micro'] = pm
            lines.append(f'== {inst} {var} per-micro ' + ' | '.join(f'{w}: n {v["trades"]} net {v["total"]} win {v["win"]} {v["kinds"]}' for w, v in pm.items()))
            for mode in (['rule42'] if inst == 'nq' else ['rule41', 'firm']):
                for acct in ACCTS:
                    key = f'{inst}|{var}|{mode}|{acct}'
                    out[key] = {w: sim(inst, m, S, sig, mins, var, *WIN[w], acct=acct, mode=mode) for w in ('test', 'y2026', 'y2025')}
                    t, y, z = out[key]['test'], out[key]['y2026'], out[key]['y2025']
                    lines.append(f'{key:40s} TEST {t["per_day"]:7.1f}/d tr {t["trades"]:3d} win {t["win"]:5.1f} burns {t["burns"]} worst {t["worst"]} | 2026 {y["per_day"]:7.1f}/d tr {y["trades"]} win {y["win"]} burns {y["burns"]} worst {y["worst"]} pass {y["passes"]} size~{y["med_size"]} | 2025 {z["per_day"]:7.1f}/d burns {z["burns"]} pass {z["passes"]}')
            print('\n'.join(lines[-7:]), flush=True)
    json.dump(out, open('/tmp/claude-0/s/243845055370/scratchpad/og/smash/results.json', 'w'), indent=1)
    open('/tmp/claude-0/s/243845055370/scratchpad/og/smash/summary.txt', 'w').write('\n'.join(lines) + '\n')
main()
