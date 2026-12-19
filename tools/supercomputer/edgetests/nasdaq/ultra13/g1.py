import sys; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from grid import *
sigs = []
for TF in (30, 60, 240):
    for L in (1, 2, 3, 4):
        for BRK in ('c30', 'ctf'):
            for BOS in (False, True):
                sigs.append(dict(SIG='choch', TF=TF, L=L, BRK=BRK, BOS=BOS))
for Q in (0.6, 0.7, 0.8):
    for BODY in (0.0, 0.3, 0.5):
        for RMIN in (0.0, 0.8, 1.0, 1.2):
            for DAYC in ('full', 'rth'):
                sigs.append(dict(SIG='daily', Q=Q, BODY=BODY, RMIN=RMIN, DAYC=DAYC))
for SWN in (None, 2, 4, 8):
    for WIN in ('any', 'rth'):
        for REF in ('full', 'rth'):
            sigs.append(dict(SIG='sweep', SWN=SWN, WIN=WIN, REF=REF))
for X in (0.5, 0.6, 0.75, 0.9, 1.0, 1.25, 1.5):
    sigs.append(dict(SIG='turn', X=X))
for L4 in (1, 2, 3):
    for L1 in (1, 2, 3):
        for L30 in (1, 2, 3):
            sigs.append(dict(SIG='agree', L4=L4, L1=L1, L30=L30))
plist = []
for s in sigs:
    for FILT in ('none', 'd20', 'h20', 'both', 'agree'):
        for H in (1, 2, 3):
            for FLAT in (False, True):
                for SL in ('orig', None):
                    P = dict(s); P.update(FILT=FILT, H=H, FLAT=FLAT, SL=SL); plist.append(P)
if __name__ == '__main__':
    run(plist, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13/g1.json')
