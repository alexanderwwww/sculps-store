import sys, time; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw_grid import *
if __name__ == '__main__':
    cfg = []
    for N in (4, 5, 6, 7, 8):
        for TREND, TN in (('leg', 20), ('hhhl', 20), ('sma', 20), ('sma', 50)):
            for F1 in (0.236, 0.3, 0.382, 0.45, 0.5, 0.618):
                for SLF in (0.786, 1.0, 1.236):
                    if SLF <= F1: continue
                    for TPF in (0.0, -0.272, -0.5):
                        for WIN in ((9.5, 15.0), (10.0, 15.0), (9.5, 14.0), (8.0, 15.0), (9.5, 12.0)):
                            for SLMAX in (None, 0.6):
                                cfg.append(dict(SYS='pull', TF='D', N=N, TREND=TREND, TN=TN, P=2, F1=F1, F2=1.0, TRIG='reject', SLF=SLF, TPF=TPF, SLMAX=SLMAX, WIN=WIN, FLAT=True))
    print(len(cfg), 'configs'); t = time.time()
    res = run_grid(cfg, 'tsw_g4.json')
    print('time', round(time.time() - t))
