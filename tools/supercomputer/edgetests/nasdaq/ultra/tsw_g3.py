import sys, time; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw_grid import *
if __name__ == '__main__':
    cfg = []
    for TF, N in (('D', 5), ('D', 10), (240, 24), (240, 36), (240, 60)):
        for TREND, TN in (('hhhl', 20), ('sma', 50), ('leg', 20), ('sma+hhhl', 50)):
            for F1, F2, TRIG in ((0.382, 0.618, 'reject'), (0.5, 0.786, 'reject'), (0.5, 0.786, 'touch'), (0.618, 0.786, 'touch'), (0.618, 0.786, 'reject')):
                for SLF in (1.0, 1.236):
                    for TPF in (0.0, -0.272):
                        for SLMAX in (None, 0.5, 1.0):
                            for WIN in (None, (9.5, 15.0), (3.0, 15.0)):
                                for BE in (None, 1.0):
                                    cfg.append(dict(SYS='pull', TF=TF, N=N, TREND=TREND, TN=TN, P=2, F1=F1, F2=F2, TRIG=TRIG, SLF=SLF, TPF=TPF, SLMAX=SLMAX, WIN=WIN, BE=BE, FLAT=True))
    print(len(cfg), 'configs'); t = time.time()
    res = run_grid(cfg, 'tsw_g3.json')
    print('time', round(time.time() - t))
