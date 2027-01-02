# Focused IS-only grid around ORB15 + ADR stop + mom5; R metrics plus the $2,000 wallet at RISK 0.25 / 0.3.
import sys, json, itertools, multiprocessing as mp
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from rgrid import rstats
from nyo import *
ISP = {k: PERIODS[k] for k in ('IS (tune here) Jul25-Jun26',)}
DATA = None
def one(p):
    global DATA
    if DATA is None: DATA = Data()
    out = {'p': p, 's': rstats(p, DATA)}
    for rk in (0.25, 0.3):
        r = backtest(make(**p, RISK=rk, MAXQ=40), data=DATA, room=2000.0, max_micro=40)
        out[f'w{rk}'] = stats(r, ISP)['IS (tune here) Jul25-Jun26']
    return out
if __name__ == '__main__':
    G = [dict(SETUP='orb', ORM=a, SLA=b, TGT=c, TF=d, TF2=e, ORMAX=f, FIRST=False, WEND='13:00')
         for a, b, c, d, e, f in itertools.product([15, 30], [0.2, 0.25, 0.3], [1.5, 2.0, 2.5, 3.0, None],
            ['mom5', 'mom5+sma20', 'mom5+sma50', 'mom5+mom20', 'mom4+mom6'], ['none', 'gap', 'on'], [None, 0.2, 0.3])]
    with mp.Pool(4) as pool: res = pool.map(one, G, chunksize=8)
    json.dump(res, open('/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/g4.json', 'w')); print(len(res))
