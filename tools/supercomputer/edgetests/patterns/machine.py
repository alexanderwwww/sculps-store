# Decision machine v1 (Alex 13 Dec 2026): only rules that passed the never-seen year (Yahoo Jul 2024-Jun 2025) AND the
# Dukascopy IS/OOS. One position per instrument at a time, rules in priority order; size so that the FULL stop of one
# trade can never exceed the day limit (Nasdaq $2,000 rule 42; gold $500 rule 41), max 15 micro; out for the day once
# the day is down to the limit. Data: Yahoo futures, hourly path, Jul 2024 - Dec 2026 (stop first inside an hour).
import sys, json, numpy as np, datetime as dt
sys.path.insert(0, '.'); import validate_ext as V
RULES = {
 'nq': [dict(name='2h advance block -> buy (continuation)', tf='2h', pat='ADVANCEBLOCK', filt='none', mode='fade', H=16, tp=0.25, sl=3.0),
        dict(name='12h closing marubozu -> follow', tf='12h', pat='CLOSINGMARUBOZU', filt='none', mode='with', H=8, tp=0.25, sl=2.0),
        dict(name='2h inside-bar break against daily -> fade', tf='2h', pat='INSIDE_BREAK', filt='htf', mode='fade', H=16, tp=0.25, sl=3.0)],
 'gold': [dict(name='12h short line -> follow', tf='12h', pat='SHORTLINE', filt='none', mode='with', H=8, tp=0.25, sl=1.0),
          dict(name='12h spinning top in trend -> fade', tf='12h', pat='SPINNINGTOP', filt='trend', mode='fade', H=8, tp=0.25, sl=2.0)],
}
DAYLIM = {'nq': 2000.0, 'gold': 500.0}; PTV = {'nq': 2.0, 'gold': 10.0}; CAP = 15
def run(inst, rules, daylim=None, cap=CAP):
    V.TRADES = []
    for r in rules: V.evaluate(inst, r['tf'], [dict(r, inst=inst)])
    T = sorted(V.TRADES, key=lambda x: (x['t_in'], [r['name'] for r in rules].index(x['rule'])))
    lim = daylim or DAYLIM[inst]; busy = 0; day = {}; out = []
    for x in T:
        if x['t_in'] < busy: continue
        if day.get(x['day'], 0) <= -lim: continue
        q = int(min(cap, lim / (x['sl_pts'] * PTV[inst])))
        if q < 1: continue
        usd = x['pts'] * PTV[inst] * q
        day[x['day']] = day.get(x['day'], 0) + usd; busy = x['t_out']
        out.append(dict(x, q=q, usd=usd))
    return out
def report(inst, out):
    for p in ('EXT', 'IS', 'OOS', 'ALL'):
        z = [x for x in out if p == 'ALL' or x['per'] == p]
        if not z: continue
        days = {}
        for x in z: days[x['day']] = days.get(x['day'], 0) + x['usd']
        wk = (max(x['t_in'] for x in z) - min(x['t_in'] for x in z)) / 604800 or 1
        print(f"  {inst} {p:3}: {len(z)} trades, win {100*np.mean([x['usd']>0 for x in z]):.1f}%, profit ${sum(x['usd'] for x in z):+,.0f} (${sum(x['usd'] for x in z)/wk:+,.0f}/wk), worst trade ${min(x['usd'] for x in z):+,.0f}, worst day ${min(days.values()):+,.0f}, avg size {np.mean([x['q'] for x in z]):.1f} micro")
if __name__ == '__main__':
    for inst in ('nq', 'gold'):
        print(f"== {inst} rules: " + '; '.join(r['name'] for r in RULES[inst]))
        o = run(inst, RULES[inst]); report(inst, o)
        for r in RULES[inst]:
            z = [x for x in o if x['rule'] == r['name']]
            if z: print(f"     {r['name']}: {len(z)} trades, win {100*np.mean([x['usd']>0 for x in z]):.1f}%, ${sum(x['usd'] for x in z):+,.0f}")
        json.dump(o, open(f'results/machine_{inst}.json', 'w'))
