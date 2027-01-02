# Robustness on IS only: numeric params x0.8 / x1.2, entry-time shifts, entry delayed one bar, earlier flat.
import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw import *
D = Data()
NUM = ('N', 'F1', 'F2', 'SLF', 'TPF', 'SLMAX', 'TN', 'ADDSTEP', 'LOCK', 'BE', 'SLA', 'TPA', 'RMIN', 'P', 'ADDF')
def variants(base):
    V = [('base', dict(base))]
    for k in NUM:
        v0 = base.get(k)
        if v0 is None or isinstance(v0, (str, bool)) or v0 == 0: continue
        if k == 'F2' and base.get('TRIG') == 'reject': continue
        for f in (0.8, 1.2):
            nv = max(1, round(v0 * f)) if k in ('N', 'TN', 'P') else round(v0 * f, 4)
            if nv == v0: nv = v0 + (1 if f > 1 else -1) if k in ('N', 'TN', 'P') else nv
            V.append((f'{k} x{f} ({nv})', {**base, k: nv}))
    W = base.get('WIN')
    if W:
        for d in (-0.5, 0.5): V.append((f'WIN start {d:+}h', {**base, 'WIN': (W[0] + d, W[1])}))
        for d in (-1.0, -0.5): V.append((f'WIN end {d:+}h', {**base, 'WIN': (W[0], W[1] + d)}))
    if base.get('SYS') == 'morn':
        h, m = base['ENT']
        for d in (-30, 30):
            t = h * 60 + m + d; V.append((f'ENT {d:+}m', {**base, 'ENT': (t // 60, t % 60)}))
    if base.get('FLAT'):
        for xt in ((15, 0), (14, 30)): V.append((f'flat at {xt[0]}:{xt[1]+30:02d}' if xt[1] == 0 else f'flat at {xt[0]+1}:00', {**base, 'XT': xt}))
    V.append(('entry +30m', {**base, 'DELAY': 1}))
    return V
def run(p, room=1e12, maxq=40, fw=False):
    pp = {k: (tuple(v) if isinstance(v, list) else v) for k, v in p.items()}
    r = backtest(make(**pp), data=D, room=room, max_micro=maxq, flat_weekend=fw)
    return r, stats(r, ISP)
if __name__ == '__main__':
    for base in json.loads(sys.argv[1]):
        base = {k: (tuple(v) if isinstance(v, list) else v) for k, v in base.items()}
        print('BASE', base); bad = 0; tot = 0
        for name, p in variants(base):
            r, s = run(p)
            I = s['IS (tune here) Jul25-Jun26']; A = s['Aug-Dec 2025']; B = s['6 months before']
            a, b = ISP['IS (tune here) Jul25-Jun26']
            ok = I['profit'] > 0; bad += not ok; tot += 1
            print(f"  {name:22} IS ${I['profit']:+7,} ${I['per_week']:+4}/wk {I['trades']:3}tr win {I['win%']:3}% dd ${maxdd(r, a, b):6,.0f} wday ${I['worst_day']:+6,} | A ${A['profit']:+6,} B ${B['profit']:+6,} {'OK' if ok else 'NEGATIVE'}")
        print(f'  variants negative on IS: {bad} of {tot}')
