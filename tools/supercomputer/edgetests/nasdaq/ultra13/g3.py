import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from grid import *
import rob
R = json.load(open('/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13/g2.json'))
import io, contextlib
bases = []
for FLAT in (True, False):
    with contextlib.redirect_stdout(io.StringIO()):
        good = rob.analyse(R, FLAT, top=0)
    seen = set(); n = 0
    for mn, mn2, nn, P, s in good:
        if mn2 is None or mn2 <= 0: continue
        Q = dict(P)
        if Q.get('TF') == 30: Q['BRK'] = 'c30'
        kk = rob.key(Q)
        if kk in seen: continue
        seen.add(kk); bases.append(Q); n += 1
        if n >= 30: break
def variants(B):
    out = [dict(B)]
    def v(**kw):
        Q = dict(B); Q.update(kw); out.append(Q)
    v(ENTRY='fib', FW=45); v(ENTRY='fib', FW=90); v(ENTRY='fib', FW=45, F1=0.236, F2=0.5); v(ENTRY='fib', FW=45, F1=0.5, F2=0.786)
    if not B['FLAT']:
        for s in ('asia', 'london', 'ny'): v(ENTRY='sess', SESS=s)
        v(HMODE='close')
    else:
        v(RTHNOW=False); v(REENTRY=False)
    v(OPP='ignore'); v(EXT=True); v(WSKIP=(2,))
    for pf in (0.3, 0.4, 0.5, 0.6, 0.7): v(PF=pf)
    if B.get('PF') is not None:
        for pfl in (0.0, 0.05, 0.15, 0.2): v(PFL=pfl)
    for tr in (30, 60, 120, 240): v(TRAIL=tr)
    if B.get('TRAIL'):
        for tl in (1, 3): v(TL=tl)
        v(TBUF=0.05)
    for sla in (0.3, 0.4, 0.6, 0.8, 1.0): v(SLA=sla)
    if B.get('SL') == 'orig': v(SLBUF=0.05); v(SLBUF=0.1)
    if B.get('FILT') in ('h20', 'd20', 'both'):
        for fn in (12, 16, 24, 30): v(FN=fn)
    return out
plist = []
for B in bases: plist += variants(B)
if __name__ == '__main__':
    print(len(bases), 'bases', len(plist), 'runs')
    json.dump(bases, open('/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13/g3_bases.json', 'w'))
    run(plist, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13/g3.json')
