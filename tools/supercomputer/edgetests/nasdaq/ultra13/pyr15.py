# Alex 13 Dec 2026: "enter 3 micro for sure, and then you can add ... 12" -> start 3 MNQ, add up to 12 more on validation (max 15).
import sys, os, json, itertools, multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from pyr13 import *
ROOMS = {'nolimit': 1e12, '2000': 2000, '3500': 3500, '5000': 5000, '6000': 6000}
DATA = None
def cfgs():
    out = [dict(BASE='fixed3'), dict(BASE='fixed15')]
    splits = ((12, 1), (6, 2), (4, 3), (3, 4), (2, 6))
    for (ADD, NADD), STEP, LR, MIND in itertools.product(splits, (0.25, 0.5, 0.75, 1.0), (0.0, 0.25, 0.5, 1.0, 9.0), (0.1, 0.25)):
        out.append(dict(MODE='profit', STEP=STEP, ADD=ADD, NADD=NADD, LR=LR, MIND=MIND))
    for (ADD, NADD), LR, MIND in itertools.product(splits, (0.0, 0.25, 0.5, 1.0, 9.0), (0.1, 0.25)):
        out.append(dict(MODE='swing', ADD=ADD, NADD=NADD, LR=LR, MIND=MIND))
    return out
def run(c):
    global DATA
    if DATA is None: DATA = Data()
    res = {'cfg': c}
    for k, room in ROOMS.items():
        if c.get('BASE') == 'fixed3': f = make(**BEST, SIZE=3)
        elif c.get('BASE') == 'fixed15': f = make(**BEST, SIZE=15)
        else: f = make_pyr(**c, MAXQ=15, BASEQ=3)
        res[k] = stats(backtest(f, data=DATA, room=room, max_micro=15))
    return res
if __name__ == '__main__':
    C = cfgs()
    with mp.Pool(4) as p: R = p.map(run, C, chunksize=4)
    json.dump(R, open(os.path.join(HERE, 'pyr15.json'), 'w'), default=str)
    print('runs', len(R))
    D = Data(); print('lookahead', lookahead_check(make_pyr(MODE='profit', STEP=0.5, ADD=12, NADD=1, LR=9.0, MIND=0.1, MAXQ=15, BASEQ=3), room=1e12))
