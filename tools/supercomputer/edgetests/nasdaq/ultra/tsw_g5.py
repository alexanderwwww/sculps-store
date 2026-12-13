import sys, time; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra')
from tsw_grid import *
if __name__ == '__main__':
    cfg = []
    bases = [dict(SYS='pull', TF='D', N=5, TREND='leg', F1=0.382, TRIG='reject', SLF=1.0, TPF=-0.272, WIN=(9.5, 15.0), FLAT=True),
             dict(SYS='pull', TF='D', N=6, TREND='hhhl', F1=0.382, TRIG='reject', SLF=0.786, TPF=-0.272, WIN=(10.0, 15.0), FLAT=True),
             dict(SYS='pull', TF='D', N=5, TREND='hhhl', F1=0.382, TRIG='reject', SLF=0.786, TPF=-0.272, WIN=(9.5, 15.0), FLAT=True),
             dict(SYS='pull', TF=240, N=36, TREND='leg', F1=0.618, F2=0.786, TRIG='touch', SLF=1.0, TPF=-0.272, WIN=(3.0, 15.0), FLAT=True)]
    for bi, b in enumerate(bases):
        for SLMAX in (None, 0.25, 0.35, 0.5, 0.75):
            for ADDS, ADDSTEP, LOCK in ((0, 1.0, 0.0), (1, 0.25, 0.0), (1, 0.5, 0.0), (1, 1.0, 0.0), (2, 0.25, 0.0), (2, 0.5, 0.0), (2, 0.5, 0.5), (3, 0.33, 0.0)):
                for BE in (None, 0.5, 1.0):
                    if ADDS and BE is not None: continue
                    cfg.append({**b, 'SLMAX': SLMAX, 'ADDS': ADDS, 'ADDSTEP': ADDSTEP, 'LOCK': LOCK, 'BE': BE, 'TAG': bi})
    print(len(cfg), 'configs'); t = time.time()
    res = run_grid(cfg, 'tsw_g5.json')
    print('time', round(time.time() - t))
