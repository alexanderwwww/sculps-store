# Wallet layer on IS only: risk-sized from ctx.room with a hard stop cap SLA x ADR. Burns counted by the harness (model A).
import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from grid import *
from multiprocessing import Pool
PICKS = {
 'FL1': dict(SIG='choch', TF=30, L=4, BRK='c30', FILT='h20', FN=24, H=1, SL=None, PF=0.5, PFL=0.1, TRAIL=60, FLAT=True),
 'FL2': dict(SIG='choch', TF=60, L=3, BRK='c30', FILT='h20', FN=24, H=1, SL=None, PF=0.5, PFL=0.1, TRAIL=60, FLAT=True),
 'ON1': dict(SIG='choch', TF=30, L=2, BRK='c30', FILT='none', H=1, SL='orig', SLA=0.6, FLAT=False),
 'ON2': dict(SIG='agree', L4=3, L1=1, L30=3, FILT='h20', H=1, SL='orig', PF=0.5, PFL=0.1, TRAIL=60, WSKIP=(2,), FLAT=False),
}
ROOMS = {True: [(2000, 40), (3500, 60), (5000, 100)], False: [(6000, 240)]}
_D = None
def _w(job):
    global _D
    if _D is None: _D = Data()
    name, P, room, mq = job
    r = backtest(make(**P), data=_D, room=room, max_micro=mq)
    s = stats(r, SUB_IS)
    return name, P, room, {k: {kk: v[kk] for kk in ('profit', 'per_week', 'trades', 'win%', 'worst_day', 'burns', 'max_micro')} for k, v in s.items()}
if __name__ == '__main__':
    jobs = []
    for name, B in PICKS.items():
        for room, mq in ROOMS[B['FLAT']]:
            for SLA in (0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0):
                for RISK in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6):
                    for MIN1 in (None, 0.5, 0.8, 1.0):
                        P = dict(B); P.update(SLA=SLA, RISK=RISK, MIN1=MIN1, MAXQ=mq, BUF=150.0)
                        jobs.append((name, P, room, mq))
    with Pool(4) as pool: res = pool.map(_w, jobs, chunksize=4)
    json.dump([[a, b, c, d] for a, b, c, d in res], open('wal.json', 'w'), default=str)
    for name in PICKS:
        for room, mq in ROOMS[PICKS[name]['FLAT']]:
            rows = [(P, s) for n, P, rm, s in res if n == name and rm == room]
            print(f'\n== {name} room ${room} max {mq}: zero-burn IS configs {sum(1 for P, s in rows if s[IS]["burns"] == 0)}/{len(rows)}')
            rows.sort(key=lambda x: -x[1][IS]['profit'])
            for P, s in rows[:12]:
                a = s[IS]
                print(f"   SLA {P['SLA']:<4} RISK {P['RISK']:<5} M1 {str(P['MIN1']):4} IS {a['profit']:>8} ${a['per_week']:>5}/wk tr{a['trades']:4} w{a['win%']:3} wd{a['worst_day']:>6} burns {a['burns']} max{a['max_micro']} | halves {s['Aug-Dec 2025']['profit']:>7} {s['6 months before']['profit']:>7} b{s['Aug-Dec 2025']['burns']}/{s['6 months before']['burns']}")
            z = [(P, s) for P, s in rows if s[IS]['burns'] == 0]
            print('   best zero-burn:')
            for P, s in z[:6]:
                a = s[IS]
                print(f"   SLA {P['SLA']:<4} RISK {P['RISK']:<5} M1 {str(P['MIN1']):4} IS {a['profit']:>8} ${a['per_week']:>5}/wk tr{a['trades']:4} w{a['win%']:3} wd{a['worst_day']:>6} max{a['max_micro']} | halves {s['Aug-Dec 2025']['profit']:>7} {s['6 months before']['profit']:>7}")
