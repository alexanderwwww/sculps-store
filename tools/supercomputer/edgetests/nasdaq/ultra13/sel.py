# Pre-registered pick (IS only): among configs with both IS halves positive, run the full x0.8/x1.2 + neighbour check;
# keep those with EVERY perturbation positive on IS; rank by the MEDIAN IS profit of base + perturbations (centre of the plateau).
import sys, json, statistics; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from grid import *
from pert import perturb
import rob
from multiprocessing import Pool
_D = None
def ev(B):
    global _D
    if _D is None: _D = Data()
    def isp(P):
        s = stats(backtest(make(**P), data=_D, room=NOLIM), SUB_IS); return s
    b = isp(B); vals = [b[IS]['profit']]; mins = []
    for tag, Q in perturb(B):
        s = isp(Q); vals.append(s[IS]['profit']); mins.append((s[IS]['profit'], tag))
    return B, b, statistics.median(vals), min(mins) if mins else None, len(mins)
if __name__ == '__main__':
    R = json.load(open('g2.json')) + json.load(open('g3.json'))
    for P, s in R:
        if 'WSKIP' in P: P['WSKIP'] = tuple(P['WSKIP'])
    cands = []
    for FLAT in (True, False):
        sub = [(P, s) for P, s in R if P.get('FLAT') == FLAT and 'err' not in s and score(s)[1] > 0 and score(s)[2] > 0]
        sub.sort(key=lambda x: -score(x[1])[0])
        seen = set(); n = 0
        for P, s in sub:
            Q = dict(P)
            if Q.get('TF') == 30: Q['BRK'] = 'c30'
            k = rob.key(Q)
            if k in seen: continue
            seen.add(k); cands.append(Q); n += 1
            if n >= 80: break
    with Pool(4) as pool: res = pool.map(ev, cands, chunksize=2)
    json.dump([[B, b, med, mn, nn] for B, b, med, mn, nn in res], open('sel.json', 'w'), default=str)
    for FLAT in (True, False):
        ok = [r for r in res if r[0]['FLAT'] == FLAT and r[3] is not None and r[3][0] > 0]
        ok.sort(key=lambda r: -r[2])
        print(f'\n=== FLAT={FLAT}: {len(ok)} of {sum(1 for r in res if r[0]["FLAT"] == FLAT)} pass every perturbation')
        for B, b, med, mn, nn in ok[:15]:
            print(f"med {med:>9.0f} min {mn[0]:>8} ({mn[1]}) | IS {b[IS]['profit']:>8} {b['Aug-Dec 2025']['profit']:>7} {b['6 months before']['profit']:>7} tr{b[IS]['trades']} w{b[IS]['win%']} wd{b[IS]['worst_day']} | " +
                  ' '.join(f'{k}={v}' for k, v in B.items() if k not in ('FLAT',)))
