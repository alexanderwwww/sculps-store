import sys, itertools; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from rgrid import run
if __name__ == '__main__':
    TFS = ['none', 'mom3', 'mom5', 'mom7', 'mom10', 'sma50', 'mom5+sma50']
    G = [dict(SETUP='orb', ORM=a, SLF=b, TGT=c, TF=d, FIRST=e, WEND=f, MAXTR=g) for a, b, c, d, e, f, g in itertools.product(
        [5, 15, 30, 45, 60], [0.25, 0.5, 0.75, 1.0], [1.0, 1.5, 2.0, 3.0, None], TFS, [True, False], ['11:30', '13:00'], [1, 2])]
    G += [dict(SETUP='orb', ORM=a, SLA=b, TGT=c, TF=d, FIRST=e, WEND=f) for a, b, c, d, e, f in itertools.product(
        [5, 15, 30, 45, 60], [0.1, 0.15, 0.2, 0.3], [1.0, 1.5, 2.0, 3.0, None], TFS, [True, False], ['11:30', '13:00'])]
    print(len(G)); run(G, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra/g3_orb.json')
