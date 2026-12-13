import sys, time; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw_grid import *
if __name__ == '__main__':
    cfg = []
    zones = [(0.236, 0.382), (0.382, 0.618), (0.5, 0.786), (0.618, 0.786)]
    for TF, Ns in (('D', (5, 10, 15, 22, 44)), (240, (6, 12, 24, 36, 60))):
        for N in Ns:
            for TREND, TN, P in (('leg', 20, 2), ('sma', 20, 2), ('sma', 50, 2), ('hhhl', 20, 2), ('hhhl', 20, 3)):
                for F1, F2 in zones:
                    for TRIG in ('touch', 'reject'):
                        for SLF in (0.786, 1.0, 1.236):
                            if SLF <= F2: continue
                            for TPF in (0.0, 0.236, -0.272):
                                for FLAT in (False, True):
                                    cfg.append(dict(SYS='pull', TF=TF, N=N, TREND=TREND, TN=TN, P=P, F1=F1, F2=F2, TRIG=TRIG, SLF=SLF, TPF=TPF, FLAT=FLAT))
    print(len(cfg), 'configs'); t = time.time()
    res = run_grid(cfg, 'tsw_g1.json')
    print('time', round(time.time() - t))
    summarize(res, top=40)
