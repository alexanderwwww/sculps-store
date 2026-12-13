import sys, time; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw_grid import *
if __name__ == '__main__':
    cfg = []
    for TF, Ns, EXs in (('D', (5, 10, 20, 55), (None, 5, 10)), (240, (6, 12, 30), (None, 6, 12))):
        for N in Ns:
            for TREND, TN, P in (('none', 20, 2), ('sma', 20, 2), ('sma', 50, 2), ('hhhl', 20, 2)):
                for SLA in (0.5, 1.0, 2.0):
                    for TPA in (None, 1.0, 2.0):
                        for EXN in EXs:
                            for FLAT in (False, True):
                                cfg.append(dict(SYS='brk', TF=TF, N=N, TREND=TREND, TN=TN, P=P, SLA=SLA, TPA=TPA, EXN=EXN, FLAT=FLAT))
    for TREND, TN, P, N in [('sma', t, 2, 22) for t in (5, 10, 20, 50)] + [('hhhl', 20, p, 22) for p in (2, 3)] + [('leg', 20, 2, n) for n in (5, 10, 22)] + [('prev', 20, 2, 22)]:
        for ENT in ((9, 0), (9, 30), (10, 0)):
            for SLA in (0.25, 0.5, 1.0):
                for TPA in (None, 0.5, 1.0):
                    for SIDES in ('both', 'long'):
                        cfg.append(dict(SYS='morn', TF='D', N=N, TREND=TREND, TN=TN, P=P, ENT=ENT, SLA=SLA, TPA=TPA, SIDES=SIDES, FLAT=True))
    print(len(cfg), 'configs'); t = time.time()
    res = run_grid(cfg, 'tsw_g2.json')
    print('time', round(time.time() - t))
