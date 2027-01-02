# Robustness for a 2-setup pullback (IS only): every numeric parameter of each setup x0.8 / x1.2, shared params too,
# entry window shifts, entry one bar later, earlier flat.
import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw_rob import variants, run, maxdd, ISP
def sets_variants(base):
    V = variants(base)          # shared numeric params (N, F1, SLF, TPF ... apply to setup 1 and to setup 2 when it does not override)
    S = list(base['SETS'])
    for si, ov in enumerate(S):
        for k, v0 in ov.items():
            if isinstance(v0, str) or k == 'TF': continue
            for f in (0.8, 1.2):
                nv = max(1, round(v0 * f)) if k == 'N' else round(v0 * f, 4)
                S2 = [dict(o) for o in S]; S2[si][k] = nv
                V.append((f'set{si+1} {k} x{f} ({nv})', {**base, 'SETS': tuple(S2)}))
    return V
if __name__ == '__main__':
    for base in json.loads(sys.argv[1]):
        base = {k: (tuple(v) if isinstance(v, list) and k != 'SETS' else v) for k, v in base.items()}
        base['SETS'] = tuple(base['SETS'])
        print('BASE', base); bad = 0; tot = 0
        for name, p in sets_variants(base):
            r, s = run(p)
            I = s['IS (tune here) Jul25-Jun26']; A = s['Aug-Dec 2025']; B = s['6 months before']
            a, b = ISP['IS (tune here) Jul25-Jun26']
            ok = I['profit'] > 0; bad += not ok; tot += 1
            print(f"  {name:24} IS ${I['profit']:+7,} ${I['per_week']:+4}/wk {I['trades']:3}tr win {I['win%']:3}% dd ${maxdd(r, a, b):6,.0f} wday ${I['worst_day']:+6,} | A ${A['profit']:+6,} B ${B['profit']:+6,} {'OK' if ok else 'NEGATIVE'}")
        print(f'  variants negative on IS: {bad} of {tot}')
