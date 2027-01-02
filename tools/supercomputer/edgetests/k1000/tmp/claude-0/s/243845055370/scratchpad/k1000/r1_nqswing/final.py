# Final report for round 1: frozen candidates, size chosen per account on TUNE only (0 tune burns + pass for evals, most $/day;
# if none has 0 burns: fewest burns, then most $/day). Reported on TEST, full 2026, 2025; also strict intraday-burn model.
import sys, json, time, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/r1_nqswing'); sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import eng, sig, grid1, adaptive
from multiprocessing import Pool
OUT = '/tmp/claude-0/s/243845055370/scratchpad/k1000/r1_nqswing/'
E1 = (('fix', 100), (300, 300), 5, 1)
CANDS = {
 'C1 ema4h 9/21 flip, stop 100, trail 300, re-entry, flat 16:45': dict(sig='ema4h_9_21', E=E1),
 'C2 same, gated: only weeks when its own last-8-week P&L > 0': dict(sig='ema4h_9_21', E=E1, gate=8),
 'C3 4h momentum (12 bars, 1 ATR) flip, stop 100, trail 300': dict(sig='mom4h_12_t1', E=E1),
 'C4 daily structure (2-bar daily pivots) flip, stop 40': dict(sig='dstruct_s2', E=(('fix', 40), (300, 300), 5, 1)),
}
SIZ50 = [('fix', q) for q in (1, 2, 3, 5, 8, 10, 15, 20, 30, 40)] + [('risk', r) for r in (0.1, 0.25, 0.5, 1.0)]
SIZ150 = [('fix', q) for q in (3, 5, 10, 15, 20, 30, 40, 60, 100)] + [('risk', r) for r in (0.1, 0.25, 0.5, 1.0)]
PYR = [(0, 0, 0, 0), (150, 2, 1.0, 150), (100, 3, 0.5, 50)]
ACC = ['A_eval50', 'B_direct50', 'C_direct150', 'D_eval150', 'D_eval150_noDLL']
ST = {}

def job(a):
    cn, acc, siz, pyr, w, strict = a
    st, pu, sl, E = ST[cn]
    P = dict(TRA=E[1][0], TR=E[1][1], HD=E[2], FLAT=1, REENT=E[3], QMIN=1, ADD=pyr[0], NADD=pyr[1], ADDM=pyr[2], ADDSTOP=pyr[3], STRICT=strict)
    if siz[0] == 'fix': P['QFIX'] = siz[1]
    else: P['RISK'] = siz[1]
    r = eng.evaluate('nq', st, sl, P, acc, w, pul=pu)
    return (cn, acc, siz, pyr, w, strict, {k: (float(v) if not isinstance(v, list) else [int(x) for x in v]) for k, v in r.items()})

if __name__ == '__main__':
    t0 = time.time(); adaptive.build()
    for cn, c in CANDS.items():
        if 'gate' in c: st, pu = adaptive.gated(c['E'], c['sig'], c['gate'])
        else: st, pu = grid1.G[c['sig']]
        ST[cn] = (st, pu, grid1.G[c['E'][0]], c['E'])
    jobs = [(cn, acc, siz, pyr, 'tune', 0) for cn in CANDS for acc in ACC for siz in (SIZ150 if '150' in acc else SIZ50) for pyr in PYR]
    with Pool(4) as p: out = p.map(job, jobs, chunksize=10)
    pick = {}
    for cn, acc, siz, pyr, w, s, r in out:
        ok0 = r['burns'] == 0 and ('eval' not in acc or r['passes'] >= 1) and r['per_day'] > 0
        key = (0 if ok0 else (1 if r['per_day'] > 0 else 2), r['burns'], -r['per_day'])
        if (cn, acc) not in pick or key < pick[(cn, acc)][0]: pick[(cn, acc)] = (key, siz, pyr, r)
    fj = [(cn, acc, v[1], v[2], w, s) for (cn, acc), v in pick.items() for w in ('test', 'full2026', 'y2025') for s in (0, 1)]
    # unit references (10 micro, no account) for the rule itself
    for cn in CANDS:
        for w in ('tune', 'test', 'full2026', 'y2025'): fj.append((cn, 'BIG', ('fix', 10), (0, 0, 0, 0), w, 0))
    with Pool(4) as p: fo = p.map(job, fj, chunksize=4)
    F = {(cn, acc, w, s): r for cn, acc, siz, pyr, w, s, r in fo}
    rep = {}
    for cn in CANDS:
        print('#####', cn)
        u = {w: F[(cn, 'BIG', w, 0)] for w in ('tune', 'test', 'full2026', 'y2025')}
        print('  rule at 10 micro, no account limits: ' + ' | '.join(f"{w} {u[w]['per_day']:+.0f}/d tr {u[w]['trades']:.0f} win {u[w]['win']:.0f}% maxDD {u[w]['maxdd']:.0f}" for w in u))
        rep[cn] = dict(unit10=u, acc={})
        for acc in ACC:
            key, siz, pyr, tu = pick[(cn, acc)]
            te, fu, y5 = F[(cn, acc, 'test', 0)], F[(cn, acc, 'full2026', 0)], F[(cn, acc, 'y2025', 0)]
            tes, fus = F[(cn, acc, 'test', 1)], F[(cn, acc, 'full2026', 1)]
            rep[cn]['acc'][acc] = dict(size=list(siz), pyr=list(pyr), tune=tu, test=te, full2026=fu, y2025=y5, test_strict=tes, full2026_strict=fus)
            dtp = lambda r: r.get('days_to_pass', [])
            print(f"  {acc:16} size {siz} pyr {pyr} | TUNE {tu['per_day']:+5.0f}/d b{tu['burns']:.0f} p{tu['passes']:.0f} | TEST {te['per_day']:+5.0f}/d b{te['burns']:.0f} win {te['win']:.0f}% tr {te['trades']:.0f} (intraday {tes['burns']:.0f}) p{te['passes']:.0f} {dtp(te)} wd {te['worst_day']:+.0f} | 2026 {fu['per_day']:+5.0f}/d b{fu['burns']:.0f} (intra {fus['burns']:.0f}) p{fu['passes']:.0f} {dtp(fu)} | 2025 {y5['per_day']:+5.0f}/d b{y5['burns']:.0f} p{y5['passes']:.0f}")
    json.dump(rep, open(OUT + 'final.json', 'w'), indent=1, default=str)
    print('total', time.time() - t0)
