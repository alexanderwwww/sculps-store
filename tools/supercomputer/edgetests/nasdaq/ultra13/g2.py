import sys; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from grid import *
sigs = []
for TF in (30, 60, 120):
    for L in (2, 3, 4):
        for BRK in ('c30', 'ctf'):
            for BOS in (False, True):
                sigs.append(dict(SIG='choch', TF=TF, L=L, BRK=BRK, BOS=BOS))
for L4 in (1, 2, 3):
    for L1 in (1, 2, 3):
        for L30 in (2, 3):
            sigs.append(dict(SIG='agree', L4=L4, L1=L1, L30=L30))
for X in (0.5, 0.6, 0.75):
    sigs.append(dict(SIG='turn', X=X))
plist = []
for s in sigs:
    for FILT in ('none', 'd20', 'h20', 'both'):
        for H in (1, 2, 3):
            for FLAT in (False, True):
                for SL in ('orig', None):
                    for SLA in (None, 0.5):
                        for PF in (None, 0.5):
                            for TRAIL in (None, 60):
                                P = dict(s); P.update(FILT=FILT, H=H, FLAT=FLAT, SL=SL, SLA=SLA, PF=PF, PFL=0.1, TRAIL=TRAIL)
                                plist.append(P)
if __name__ == '__main__':
    run(plist, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13/g2.json')
