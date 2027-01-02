# ORB refinement grid, IS only.
import sys, os, json, itertools, multiprocessing as mp
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from nyo import *
from grid1 import one
if __name__ == '__main__':
    G = []
    for ORM, SLF, TGT, TF, TF2, FIRST, WEND in itertools.product([15, 30], [0.3, 0.5, 0.7], [1.5, 2.0, 3.0, None],
            ['mom3', 'mom5', 'mom7', 'mom10', 'sma50', 'mom5+sma50', 'mom5+sma20'], ['none', 'gap', 'on'], [True, False], ['11:30', '13:00']):
        G.append(dict(SETUP='orb', ORM=ORM, SLF=SLF, TGT=TGT, TF=TF, TF2=TF2, FIRST=FIRST, WEND=WEND))
    with mp.Pool(4) as pool: res = pool.map(one, G, chunksize=16)
    json.dump(res, open('/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/g2_orb.json', 'w'))
    print(len(res))
