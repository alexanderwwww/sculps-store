# Broad IS-only screen of the NY-open family. Prints nothing about OOS.
import sys, os, json, itertools, multiprocessing as mp
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from nyo import *
ISP = {k: PERIODS[k] for k in ('IS (tune here) Jul25-Jun26', 'Aug-Dec 2025', '6 months before')}
DATA = None
def one(p):
    global DATA
    if DATA is None: DATA = Data()
    out = {'p': p}
    r = backtest(make(**p, SIZE=1), data=DATA, room=1e12); out['one'] = stats(r, ISP)
    r = backtest(make(**p, RISKD=300.0, MAXQ=1000), data=DATA, room=1e12, max_micro=1000); out['r300'] = stats(r, ISP)
    return out
def grid(name):
    G = []
    TFS = ['none', 'sma20', 'sma50', 'mom5', 'mom20', 'pd', 'fib22']
    if name == 'orb':
        for ORM, SLF, TGT, WEND, TF, BE in itertools.product([5, 15, 30, 60], [0.5, 1.0], [None, 1.0, 1.5, 2.0, 3.0], ['10:00', '11:30', '13:00'], TFS, [None, 1.0]):
            G.append(dict(SETUP='orb', ORM=ORM, SLF=SLF, TGT=TGT, WEND=WEND, TF=TF, BE=BE))
    if name == 'crt':
        for RS, SB, CTGT, MIDSKIP, WEND, TF in itertools.product(['02:00', '03:00', '04:00', '05:30'], [0.05, 0.1, 0.2], ['opp', 'mid'], [True, False], ['09:30', '10:00', '11:00'], TFS):
            G.append(dict(SETUP='crt', RS=RS, SB=SB, CTGT=CTGT, MIDSKIP=MIDSKIP, WEND=WEND, TF=TF))
    if name == 'sweep':
        for LEVEL, SB, TGT, WEND, TF, BE in itertools.product(['on', 'asia', 'lon', 'pdr', 'pdf'], [0.0, 0.05, 0.1], [None, 1.0, 2.0, 3.0, 'opp'], ['10:30', '11:30', '13:00'], TFS, [None, 1.0]):
            G.append(dict(SETUP='sweep', LEVEL=LEVEL, SB=SB, TGT=TGT, WEND=WEND, TF=TF, BE=BE))
    return G
if __name__ == '__main__':
    name = sys.argv[1]; G = grid(name)
    with mp.Pool(4) as pool: res = pool.map(one, G, chunksize=16)
    json.dump(res, open(f'/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/g1_{name}.json', 'w'))
    print(name, len(res))
