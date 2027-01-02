import sys, time; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw_grid import *
if __name__ == '__main__':
    S2 = {'TF': 240, 'N': 36, 'F1': 0.618, 'F2': 0.786, 'TRIG': 'touch'}
    cfg = []
    for SETS in (({},), ({}, S2)):
        for WIN in ((9.5, 15.0), None):
            for MAXD in (1, 2, 3, 5, None):
                for SLF in (1.0, 1.236):
                    for TPF in (0.0, -0.272, -0.618):
                        for BE, ADDS in ((None, 0), (0.5, 0), (None, 2)):
                            cfg.append(dict(SYS='pull', TF='D', N=5, TREND='leg', F1=0.382, TRIG='reject', SLF=SLF, TPF=TPF, WIN=WIN, FLAT=False,
                                            MAXD=MAXD, BE=BE, ADDS=ADDS, ADDSTEP=0.5, SETS=SETS))
    print(len(cfg), 'configs'); t = time.time()
    res = run_grid(cfg, 'tsw_g8.json')
    print('time', round(time.time() - t))
