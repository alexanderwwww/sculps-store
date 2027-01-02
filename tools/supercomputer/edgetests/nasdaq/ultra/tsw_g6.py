import sys, time; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw_grid import *
if __name__ == '__main__':
    cfg = []
    trends = [('sma', t, 22) for t in (5, 8, 10, 13, 20)] + [('leg', 20, n) for n in (3, 4, 5, 7, 10)] + [('mom', t, 22) for t in (3, 5, 10)]
    for TREND, TN, N in trends:
        for ENT in ((9, 0), (9, 30), (10, 0), (10, 30), (11, 0)):
            for SLA in (0.2, 0.25, 0.35, 0.5, 0.75, 1.0):
                for TPA in (None, 0.5, 1.0, 1.5):
                    cfg.append(dict(SYS='morn', TF='D', N=N, TREND=TREND, TN=TN, ENT=ENT, SLA=SLA, TPA=TPA, FLAT=True))
    print(len(cfg), 'configs'); t = time.time()
    res = run_grid(cfg, 'tsw_g6.json')
    print('time', round(time.time() - t))
