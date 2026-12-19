"""Larry Williams 'Oops!' faithful backtest, MNQ + MGC, two versions:
  rth    : RTH open beyond prior RTH extreme -> stop entry back at that extreme, stop = day's extreme to entry, flat at RTH close.
  sunday : his current advice. Sunday 18:00 NY open beyond Friday's full-session extreme -> stop entry at that extreme,
           entry allowed only in the Sunday-night session (18:00 Sun .. RTH open Mon), stop = extreme since 18:00, flat at Monday RTH close.
No parameters. 1m managed, costs in, Lucid account sims, Alex rules 41/42."""
import sys, json, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars
INST = {'nq': dict(pt=2.0, cost=1.5, open=570, close=959), 'gold': dict(pt=10.0, cost=0.71, open=500, close=809)}
TEST=('2026-06-12','2026-12-11'); Y26=('2026-01-01','2026-12-11'); Y25=('2025-01-01','2025-12-31'); ALL=('2020-01-01','2026-12-31')

def build(inst):
    b = bars.load(inst, '1m'); c = INST[inst]
    mins = b.hour.astype(int)*60 + b.minute.astype(int)
    dates = b.ny_date; cuts = np.where(np.diff(dates.astype('int64')) != 0)[0] + 1
    sess = []
    for seg in np.split(np.arange(len(b)), cuts):
        m = mins[seg]; day = m < 17*60          # same-calendar-day part (00:00-17:00); evening part is hour>=18
        rth = seg[day & (m >= c['open']) & (m <= c['close'])]
        if len(rth) < (200 if inst == 'nq' else 150) or mins[rth[0]] > c['open'] + 2: rth = None
        sess.append(dict(date=str(dates[seg[0]]), seg=seg, rth=rth, sun=bool(b.cal_weekday[seg[0]] == 6)))
    return b, mins, sess

def entry_scan(b, idx, lv, sv):
    o, h, l = b.o, b.h, b.l
    for j, i in enumerate(idx):
        up = lv is not None and h[i] >= lv; dn = sv is not None and l[i] <= sv
        if up: return j, 1, max(lv, o[i])
        if dn: return j, -1, min(sv, o[i])
    return None

def signals(inst):
    b, mins, S = build(inst); sig = {}
    for k in range(1, len(S)):
        d, p = S[k], S[k-1]
        # RTH version: prior RTH session must be the previous trading day with RTH
        if d['rth'] is not None and p['rth'] is not None:
            r, pr = d['rth'], p['rth']; PH, PL = b.h[pr].max(), b.l[pr].min(); O = b.o[r[0]]
            lv, sv = (PL, None) if O < PL else ((None, PH) if O > PH else (None, None))
            if lv is not None or sv is not None:
                e = entry_scan(b, r, lv, sv)
                if e:
                    j, s, px = e
                    sig.setdefault('rth', {})[k] = dict(path=r, j=j, side=s, px=px, gap=(O-PL if s == 1 else O-PH))
        # Sunday version: day k opens Sunday 18:00, prior = Friday's full session (S[k-1] must be a Friday)
        if d['sun'] and d['rth'] is not None:
            seg = d['seg']; fri = p['seg']
            if b.weekday[fri[0]] != 4: continue
            FH, FL = b.h[fri].max(), b.l[fri].min(); O = b.o[seg[0]]
            lv, sv = (FL, None) if O < FL else ((None, FH) if O > FH else (None, None))
            if lv is None and sv is None: continue
            m = mins[seg]; win = seg[(m >= 18*60) | (m < INST[inst]['open'])]
            e = entry_scan(b, win, lv, sv)
            if not e: continue
            j, s, px = e
            path = seg[seg <= d['rth'][-1]]                     # through Monday RTH close
            sig.setdefault('sunday', {})[k] = dict(path=path, j=j, side=s, px=px, gap=(O-FL if s == 1 else O-FH))
    return b, S, sig

def init_stop(b, sg):
    p, j, s = sg['path'], sg['j'], sg['side']
    before = p[:j]; i = p[j]
    ext = (b.l[before].min() if len(before) else np.inf) if s == 1 else (b.h[before].max() if len(before) else -np.inf)
    # entry bar: OHLC path heuristic -- if open is nearer the low, assume o->l->h (low before the entry)
    o, h, l = b.o[i], b.h[i], b.l[i]
    ext = min(ext, o) if s == 1 else max(ext, o)   # entry-bar open traded before the entry
    if s == 1:
        if (o - l) <= (h - o): ext = min(ext, l)
    else:
        if (h - o) <= (o - l): ext = max(ext, h)
    return ext

def run(b, sg, N, cfg, room):
    p, j, s, px = sg['path'], sg['j'], sg['side'], sg['px']; stop = sg['stop']
    pt = cfg['pt']*N; cost = cfg['cost']*cfg['pt']*N
    rp = px - s*(room - cost)/pt if room is not None else None
    for q in range(j, len(p)):
        i = p[q]
        if q > j:
            if (s == 1 and b.o[i] <= stop) or (s == -1 and b.o[i] >= stop): return s*(b.o[i]-px)*pt - cost
            if rp is not None and ((s == 1 and b.o[i] <= rp) or (s == -1 and b.o[i] >= rp)): return s*(b.o[i]-px)*pt - cost
        w = b.l[i] if s == 1 else b.h[i]
        lvls = []
        if q > j or not sg['entry_bar_safe']:
            if (s == 1 and w <= stop) or (s == -1 and w >= stop): lvls.append(stop)
        if rp is not None and ((s == 1 and w <= rp) or (s == -1 and w >= rp)): lvls.append(rp)
        if lvls:
            lv = max(lvls) if s == 1 else min(lvls)
            return s*(lv-px)*pt - cost
    return s*(b.c[p[-1]]-px)*pt - cost

ACCTS = {'lucid50_direct': dict(start=50000, dd=2000, lock=50100, dll=1200, dll_peak=(52100, .6), maxm=40, risk=400),
         'lucid50_eval': dict(start=50000, dd=2000, lock=50100, dll=1200, target=3000, consist=.4, maxm=40, risk=400),
         'lucid150_direct': dict(start=150000, dd=5000, lock=150100, dll=3000, maxm=100, risk=1000)}

def sim(b, S, sigs, cfg, inst, acct, lo, hi, mode, fixed=None):
    A = ACCTS[acct]; g41 = inst == 'gold' and mode == 'rule41'
    fresh = lambda: dict(bal=A['start'], peak=A['start'], floor=A['start']-A['dd'], days=[])
    st = fresh(); burns = passes = 0; dayp = []; tr = []; sizes = []
    for k, d in enumerate(S):
        if d['rth'] is None or not (lo <= d['date'] <= hi): continue
        dll = A['dll']
        if A.get('dll_peak') and st['peak'] > A['dll_peak'][0]: dll = max(dll, A['dll_peak'][1]*(st['peak']-A['start']))
        if inst == 'nq': dll = min(dll, 2000)
        if g41: dll = min(dll, 500)
        room = max(0., min(dll, st['bal']-st['floor'])); pnl = 0.; sg = sigs.get(k)
        if sg and room > 0:
            dist = abs(sg['px']-sg['stop']) + cfg['cost']
            maxm = 15 if g41 else A['maxm']; risk = min(A['risk'], 400) if g41 else A['risk']
            N = fixed if fixed else int(min(maxm, risk // (dist*cfg['pt'])))
            N = min(N, maxm)
            if N >= 1:
                pnl = run(b, sg, N, cfg, room); tr.append(pnl); sizes.append(N)
        dayp.append(pnl); st['days'].append(pnl); st['bal'] += pnl
        if st['bal'] <= st['floor'] + 1.: burns += 1; st = fresh(); continue
        st['peak'] = max(st['peak'], st['bal'])
        if st['floor'] < A['lock']: st['floor'] = min(max(st['floor'], st['peak']-A['dd']), A['lock'])
        if A.get('target'):
            pr = st['bal']-A['start']
            if pr >= A['target'] and max(st['days']) <= A['consist']*pr: passes += 1; st = fresh()
    dp = np.array(dayp) if dayp else np.zeros(1); t = np.array(tr) if tr else np.zeros(1)
    return dict(days=len(dayp), trades=len(tr), per_day=round(float(dp.mean()), 1), total=round(float(dp.sum())),
                win=round(float((t > 0).mean()*100), 1) if tr else 0., worst=round(float(dp.min())), best=round(float(dp.max())),
                burns=burns, passes=passes if A.get('target') else None, med_size=int(np.median(sizes)) if sizes else 0)

def per_micro(b, S, sigs, cfg, lo, hi):
    r = [run(b, sg, 1, cfg, None) for k, sg in sigs.items() if lo <= S[k]['date'] <= hi]
    r = np.array(r) if r else np.zeros(0)
    return dict(n=len(r), net=round(float(r.sum())), win=round(float((r > 0).mean()*100), 1) if len(r) else 0., avg=round(float(r.mean()), 1) if len(r) else 0.)

def main():
    out = {}; lines = []
    for inst in ('nq', 'gold'):
        cfg = INST[inst]; b, S, SIG = signals(inst)
        for ver in ('rth', 'sunday'):
            sigs = SIG.get(ver, {})
            for sg in sigs.values():
                sg['entry_bar_safe'] = True
                sg['stop'] = init_stop(b, sg)
                # entry-bar safe iff stop strictly beyond entry-bar extreme or heuristic says extreme came first
                i = sg['path'][sg['j']]
                sg['entry_bar_safe'] = not ((sg['side'] == 1 and b.l[i] < sg['stop']) or (sg['side'] == -1 and b.h[i] > sg['stop']))
            pm = {w: per_micro(b, S, sigs, cfg, *r) for w, r in (('test', TEST), ('y2026', Y26), ('y2025', Y25), ('all', ALL))}
            lines.append(f'== {inst} {ver} per-micro {pm}')
            modes = ['firm'] if inst == 'nq' else ['rule41', 'firm']
            for mode in modes:
                for acct in ACCTS:
                    fx = {'nq': {'lucid50_direct': 10, 'lucid50_eval': 10, 'lucid150_direct': 30},
                          'gold': {'lucid50_direct': 5, 'lucid50_eval': 5, 'lucid150_direct': 15}}[inst][acct]
                    for sizing, f in (('risk', None), ('fixed', fx)):
                        key = f'{inst}|{ver}|{mode}|{acct}|{sizing}'
                        out[key] = {w: sim(b, S, sigs, cfg, inst, acct, *r, mode, f) for w, r in (('test', TEST), ('y2026', Y26), ('y2025', Y25))}
                        t, y, z = out[key]['test'], out[key]['y2026'], out[key]['y2025']
                        lines.append(f'{key:45s} TEST {t["per_day"]:7.1f}/d tr {t["trades"]:3d} win {t["win"]:5.1f} burns {t["burns"]} | 2026 {y["per_day"]:7.1f}/d tr {y["trades"]} win {y["win"]} burns {y["burns"]} worst {y["worst"]} pass {y["passes"]} size~{y["med_size"]} | 2025 {z["per_day"]:7.1f}/d burns {z["burns"]}')
            out[f'{inst}|{ver}|per_micro'] = pm
    json.dump(out, open('/tmp/claude-0/s/243845055370/scratchpad/og/oops/results.json', 'w'), indent=1)
    open('/tmp/claude-0/s/243845055370/scratchpad/og/oops/summary.txt', 'w').write('\n'.join(lines)+'\n'); print('\n'.join(lines))
main()
