"""Final: size sweep (shows the $1,000/day math) and per-account report for the frozen candidates."""
import sys, os, json, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grid import W, d, KS
import account as A, strats
HERE = os.path.dirname(os.path.abspath(__file__))
S2 = json.load(open(HERE + '/stage2.json'))
C1 = dict(rz=480, stop_mode='mid', tgt_x=0.5, trend='none', last=1020)   # Asia range 18:00-02:00 break, stop mid, target edge+0.5R
C2 = dict(fa=480, at=860, min_move_adr=0.2, sl_adr=0.25, tp_adr=0.5, fade=False, trail_adr=None)
C3 = dict(trend='sma50d', stop_mode='opp', tgt_mode='rng', tgt_x=1.0, tend=1080)
cands = {'asia_break_mid': strats.range_break(d, KS, **C1), 'london_follow_0820': strats.follow(d, KS, **C2), 'pat_0930_sma50': strats.pat(d, KS, **C3)}
out = {'sweep': {}, 'report': {}}
for nm, tr in cands.items():
    bd = A.by_day(tr)
    for m, sizes in [('B_direct50', [1, 2, 3, 4, 6, 8, 10, 20, 40]), ('C_direct150', [3, 5, 8, 10, 15, 20, 30, 50, 100])]:
        for n in sizes:
            r = {w: A.run_min(d, bd, W[w], m, ('fixed', n)) for w in ['tune', 'test', 'full']}
            out['sweep'][f'{nm} {m} {n}'] = r
            print(f"{nm:20s} {m:12s} {n:4d} micro  TUNE {r['tune']['per_day']:8.1f} b{r['tune']['burns']} | TEST {r['test']['per_day']:8.1f} b{r['test']['burns']} f{r['test']['intraday_flags']} | 2026 {r['full']['per_day']:8.1f} b{r['full']['burns']}")
json.dump(out, open(HERE + '/final_sweep.json', 'w'), indent=1)
