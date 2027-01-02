import sys; sys.path.insert(0,'/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from pert import *
D=Data()
BF=dict(SIG='choch', TF=60, L=3, BRK='c30', FILT='h20', FN=24, H=1, SL=None, SLA=0.5, PF=0.5, PFL=0.1, TRAIL=60, FLAT=True)
BN=dict(SIG='agree', L4=3, L1=1, L30=3, FILT='h20', H=1, SL='orig', SLA=0.6, PF=0.5, PFL=0.1, TRAIL=60, WSKIP=(2,), FLAT=False)
for nm,B in (('BEST_FLAT',BF),('BEST_NIGHT',BN)):
    check(B, D, nm)
    print('   toggles:')
    tg=[('no trend filter',dict(FILT='none')),('d20 filter',dict(FILT='d20')),('no trail',dict(TRAIL=None)),('no profit floor',dict(PF=None)),
        ('no stop cap',dict(SLA=None)),('BRK ctf',dict(BRK='ctf')),('BOS too',dict(BOS=True)),('Wed allowed',dict(WSKIP=())),('Wed skipped',dict(WSKIP=(2,))),
        ('FN 20',dict(FN=20)),('H=2',dict(H=2)),('H=3',dict(H=3)),('TL=1',dict(TL=1)),('TL=3',dict(TL=3)),('SL orig',dict(SL='orig')),('SL none',dict(SL=None))]
    for t,kw in tg:
        P=dict(B); P.update(kw)
        if P==B: continue
        s=stats(backtest(make(**P),data=D,room=NOLIM),SUB_IS)
        print(f"   {t:16} IS {s[IS]['profit']:>9} | {s['Aug-Dec 2025']['profit']:>8} | {s['6 months before']['profit']:>8} | win {s[IS]['win%']}% wd {s[IS]['worst_day']}")
