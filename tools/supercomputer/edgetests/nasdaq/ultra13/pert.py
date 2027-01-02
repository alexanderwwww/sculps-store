# Robustness on IS only: every parameter x0.8 / x1.2 and its neighbouring values.
import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from grid import *
CONT = ['X', 'PF', 'PFL', 'SLA', 'SLBUF', 'TBUF', 'FN', 'F1', 'F2', 'FW', 'Q', 'BODY', 'RMIN', 'RISK', 'BUF']
INT = ['L', 'TL', 'L4', 'L1', 'L30', 'H']
TFN = [30, 60, 120, 240]
def perturb(B):
    out = []
    def add(tag, **kw):
        Q = dict(B); Q.update(kw)
        if Q != B: out.append((tag, Q))
    for k in CONT:
        v = B.get(k, DEF.get(k))
        if k not in B and k not in ('FN',): continue
        if k == 'FN' and B.get('FILT', 'none') == 'none': continue
        if v is None or isinstance(v, bool): continue
        if v == 0:
            continue
        for f in (0.8, 1.2):
            nv = v * f
            if k in ('FN', 'FW'): nv = int(round(nv))
            add(f'{k}x{f}', **{k: round(nv, 4) if isinstance(nv, float) else nv})
    for k in INT:
        if k not in B: continue
        v = B[k]
        for nv in (v - 1, v + 1):
            if nv < 1 or (k == 'H' and nv > 3): continue
            add(f'{k}={nv}', **{k: nv})
    if 'TF' in B:
        j = TFN.index(B['TF'])
        for jj in (j - 1, j + 1):
            if 0 <= jj < len(TFN): add(f'TF={TFN[jj]}', TF=TFN[jj])
    if B.get('TRAIL'):
        j = TFN.index(B['TRAIL'])
        for jj in (j - 1, j + 1):
            if 0 <= jj < len(TFN): add(f'TRAIL={TFN[jj]}', TRAIL=TFN[jj])
    return out
def check(B, D=None, label='', verbose=True, room=NOLIM, **kw):
    D = D or Data()
    base = stats(backtest(make(**B), data=D, room=room, **kw), SUB_IS)
    rows = []
    for tag, Q in perturb(B):
        s = stats(backtest(make(**Q), data=D, room=room, **kw), SUB_IS)
        rows.append((tag, s[IS]['profit'], s['Aug-Dec 2025']['profit'], s['6 months before']['profit'], s[IS]['win%'], s[IS].get('burns', 0) if 'burns' in s[IS] else None))
    mn = min(r[1] for r in rows) if rows else None
    if verbose:
        print(f"== {label} {B}")
        print(f"   BASE IS {base[IS]['profit']:>9} | Aug-Dec25 {base['Aug-Dec 2025']['profit']:>8} | 6m before {base['6 months before']['profit']:>8} | tr {base[IS]['trades']} win {base[IS]['win%']}% worst day {base[IS]['worst_day']}")
        for r in rows: print(f"   {r[0]:12} IS {r[1]:>9} | {r[2]:>8} | {r[3]:>8} | win {r[4]}%")
        print(f"   -> worst perturbed IS {mn}  ({sum(r[1] > 0 for r in rows)}/{len(rows)} positive)")
    return base, rows, mn
if __name__ == '__main__':
    D = Data()
    C = {
     'F-A': dict(SIG='choch', TF=60, L=3, BRK='c30', FILT='h20', H=1, SL=None, PF=0.5, PFL=0.1, TRAIL=60, FLAT=True),
     'F-B': dict(SIG='choch', TF=30, L=4, BRK='c30', FILT='h20', H=1, SL=None, PF=0.5, PFL=0.1, TRAIL=60, FLAT=True),
     'F-C': dict(SIG='agree', L4=2, L1=2, L30=3, FILT='h20', H=1, SL=None, PF=0.5, PFL=0.1, FLAT=True),
     'F-D': dict(SIG='choch', TF=60, L=3, BRK='c30', FILT='h20', H=1, SL=None, PF=0.6, PFL=0.1, TRAIL=60, FLAT=True, FN=24),
     'N-A': dict(SIG='choch', TF=60, L=2, BRK='c30', FILT='h20', H=1, SL='orig', SLA=0.5, TRAIL=60, FLAT=False),
     'N-B': dict(SIG='agree', L4=2, L1=2, L30=3, FILT='h20', H=1, SL='orig', PF=0.5, PFL=0.1, TRAIL=60, FLAT=False),
     'N-C': dict(SIG='turn', X=0.75, FILT='none', H=1, SL='orig', SLA=0.5, PF=0.5, PFL=0.1, FLAT=False),
     'N-D': dict(SIG='choch', TF=60, L=2, BRK='c30', FILT='h20', H=1, SL='orig', SLA=0.6, TRAIL=60, FLAT=False, FN=24),
    }
    for k, B in C.items(): check(B, D, k)
