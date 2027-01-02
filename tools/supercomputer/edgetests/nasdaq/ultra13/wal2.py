# Wallet sizing for the two pre-registered picks, tuned on IS only; robustness = RISK, MIN1, BUF x0.8 / x1.2 stay positive with 0 burns.
import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from grid import *
from multiprocessing import Pool
BF = dict(SIG='choch', TF=60, L=3, BRK='c30', FILT='h20', FN=24, H=1, SL=None, SLA=0.5, PF=0.5, PFL=0.1, TRAIL=60, FLAT=True)
BN = dict(SIG='agree', L4=3, L1=1, L30=3, FILT='h20', H=1, SL='orig', SLA=0.6, PF=0.5, PFL=0.1, TRAIL=60, WSKIP=(2,), FLAT=False)
ROOMS = [('BF', BF, 2000, 40), ('BF', BF, 3500, 60), ('BF', BF, 5000, 100), ('BN', BN, 6000, 240)]
_D = None
def _w(job):
    global _D
    if _D is None: _D = Data()
    name, P, room, mq = job
    s = stats(backtest(make(**P), data=_D, room=room, max_micro=mq), SUB_IS)
    return job, {k: {kk: v[kk] for kk in ('profit', 'per_week', 'trades', 'win%', 'worst_day', 'burns', 'max_micro')} for k, v in s.items()}
RISKS = (0.08, 0.1, 0.12, 0.15, 0.2, 0.25, 0.3, 0.36, 0.4, 0.48, 0.5, 0.6, 0.72)
M1S = (None, 0.4, 0.5, 0.6, 0.8, 0.96, 1.0)
if __name__ == '__main__':
    jobs = []
    for name, B, room, mq in ROOMS:
        for RISK in RISKS:
            for MIN1 in M1S:
                for BUF in (120.0, 150.0, 180.0):
                    P = dict(B); P.update(RISK=RISK, MIN1=MIN1, BUF=BUF, MAXQ=mq); jobs.append((name, P, room, mq))
    with Pool(4) as pool: res = pool.map(_w, jobs, chunksize=8)
    look = {}
    for (name, P, room, mq), s in res: look[(name, room, P['RISK'], P['MIN1'], P['BUF'])] = s
    def ok(s): return s[IS]['burns'] == 0 and s[IS]['profit'] > 0
    def nb(v, arr):
        out = []
        for f in (0.8, 1.2):
            t = v * f; c = min(arr, key=lambda a: abs(a - t)); out.append(c)
        return out
    for name, B, room, mq in ROOMS:
        rows = []
        for RISK in RISKS:
            for MIN1 in M1S:
                s = look[(name, room, RISK, MIN1, 150.0)]
                if not ok(s): continue
                neigh = [look[(name, room, r, MIN1, 150.0)] for r in nb(RISK, RISKS)]
                if MIN1 is not None: neigh += [look[(name, room, RISK, m, 150.0)] for m in nb(MIN1, [x for x in M1S if x is not None])]
                neigh += [look[(name, room, RISK, MIN1, b)] for b in (120.0, 180.0)]
                if all(ok(x) for x in neigh):
                    rows.append((s[IS]['profit'], RISK, MIN1, s, min(x[IS]['profit'] for x in neigh)))
        rows.sort(key=lambda r: -r[0])
        print(f"\n== {name} room ${room} max {mq}: robust zero-burn settings {len(rows)}")
        for pr, RISK, MIN1, s, mn in rows[:8]:
            a = s[IS]
            print(f"   RISK {RISK:<5} MIN1 {str(MIN1):5} IS ${a['profit']:>7} ${a['per_week']:>5}/wk tr{a['trades']:4} w{a['win%']:3} wd{a['worst_day']:>6} max{a['max_micro']:3} burns {a['burns']} | halves {s['Aug-Dec 2025']['profit']:>6} {s['6 months before']['profit']:>6} | worst neighbour {mn}")
