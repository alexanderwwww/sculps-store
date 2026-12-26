# Grid for Alex's scale-in rule on the Nasdaq session system, on the real wallets. Selection on IS only.
import sys, os, json, itertools, multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from pyr13 import *
ROOMS = {2000: 40, 3500: 60, 5000: 100}
DATA = None
def cfgs():
    out = []
    for STEP, ADD, NADD, LR, MIND in itertools.product((0.25, 0.5, 0.75, 1.0), (1, 2, 3, 5), (1, 2, 3, 5, 10), (0.0, 0.25, 0.5, 1.0), (0.1, 0.25, 0.4)):
        out.append(dict(MODE='profit', STEP=STEP, ADD=ADD, NADD=NADD, LR=LR, MIND=MIND))
    for ADD, NADD, LR, MIND in itertools.product((1, 2, 3, 5), (1, 2, 3, 5, 10), (0.0, 0.25, 0.5, 1.0), (0.1, 0.25, 0.4)):
        out.append(dict(MODE='swing', ADD=ADD, NADD=NADD, LR=LR, MIND=MIND))
    return out
def run(c):
    global DATA
    if DATA is None: DATA = Data()
    res = {'cfg': c}
    for room, mq in ROOMS.items():
        st = stats(backtest(make_pyr(**c, MAXQ=mq), data=DATA, room=room, max_micro=mq))
        res[room] = st
    return res
if __name__ == '__main__':
    C = cfgs()
    with mp.Pool(4) as p: R = p.map(run, C, chunksize=4)
    json.dump(R, open(os.path.join(HERE, 'pyr_grid.json'), 'w'), default=str)
    print('runs', len(R))
