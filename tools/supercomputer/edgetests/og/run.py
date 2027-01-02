"""Mark Fisher ACD, faithful: OR (15/30 min from the open), A = f x 10-day average RTH range,
A up = ORH + A, A down = ORL - A, A counts only after OR/2 consecutive 1m closes beyond it,
enter next bar open, stop = other side of the OR, flat at the close (NQ 15:59, gold 13:29 COMEX).
Optional pivot-range filter (prior day (H+L+C)/3 and (H+L)/2). His reversal note ("reversals only
work going into a weekend or a long holiday") -> optional Friday/pre-holiday reversal at the stop.
Every variant chosen on 2026-01-01..2026-06-11 per micro only. Engine (1m management, costs,
Lucid sims, rule 41/42) = og/backtest/og.py; run_trade wrapped to allow the reversal leg."""
import sys, json, numpy as np, datetime as dt
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/og/backtest')
import og

base_run = og.run_trade

def run_trade_rev(d, sig, N, cfg, room):
    pnl, i = base_run(d, sig, N, cfg, room)
    if not sig.get('rev') or i >= len(d['o']) - 2:
        return pnl, i
    s = sig['side']
    # was this exit the stop (not the room cap, not the session end)?
    stopped = (d['l'][i] <= sig['stop']) if s == 1 else (d['h'][i] >= sig['stop'])
    exp = s * (sig['stop'] - sig['px']) * cfg['pt'] * N - cfg['cost'] * cfg['pt'] * N
    if not stopped or (room is not None and abs(pnl + room) < 1e-6):
        return pnl, i
    room2 = None if room is None else room + pnl
    if room2 is not None and room2 <= 0:
        return pnl, i
    leg = dict(i=i + 1, side=-s, px=d['o'][i + 1], stop=sig['far'])
    if leg['side'] * (leg['px'] - leg['stop']) <= 0:
        return pnl, i
    p2, i2 = base_run(d, leg, N, cfg, room2)
    return pnl + p2, i2

og.run_trade = run_trade_rev

def make_signals(D, p, holidays):
    afrac, orlen, pivf, rev = p
    out = {}
    for k in range(12, len(D)):
        s = og.s_acd(D, k, (afrac, orlen, pivf))
        if s:
            d = D[k]
            s['far'] = d['h'][:orlen].max() if s['side'] == 1 else d['l'][:orlen].min()
            # long stopped at ORL -> reverse short, stop at ORH; short stopped at ORH -> long, stop ORL
            nxt = D[k + 1]['date'] if k + 1 < len(D) else None
            gap = (dt.date.fromisoformat(nxt) - dt.date.fromisoformat(d['date'])).days if nxt else 3
            s['rev'] = bool(rev) and gap >= 3     # Friday into the weekend or into a holiday
        out[k] = s
    return out

GRID = [(a, o, pv, rv) for a in (0.05, 0.1, 0.15) for o in (15, 30) for pv in (0, 1) for rv in (0, 1)]
out = {}
for inst in ('nq', 'gold'):
    D = og.days_for(inst); cfg = og.INST[inst]
    cache = {p: make_signals(D, p, None) for p in GRID}
    tune = sorted(((og.per_micro(D, cache[p], cfg, *og.TUNE)['net'], p) for p in GRID), key=lambda x: -x[0])
    best = tune[0][1]; sg = cache[best]
    # lookahead check on the last signal: ADR from the 10 prior days only, OR from the first orlen bars
    k = max(kk for kk, s in sg.items() if s); s = sg[k]; d = D[k]
    adr = np.mean([D[j]['H'] - D[j]['L'] for j in range(k - 10, k)])
    lvl = (d['h'][:best[1]].max() + best[0] * adr) if s['side'] == 1 else (d['l'][:best[1]].min() - best[0] * adr)
    run = d['c'][s['i'] - best[1] // 2:s['i']]
    assert (run > lvl).all() if s['side'] == 1 else (run < lvl).all()
    def sizes(acct, mode, lo, hi):
        A = og.ACCTS[acct]; g41 = inst == 'gold' and mode == 'rule41'; N = []
        for kk, x in sg.items():
            if x and lo <= D[kk]['date'] <= hi:
                dist = abs(x['px'] - x['stop']) + cfg['cost']
                N.append(int(min(15 if g41 else A['maxm'], (min(A['risk'], 400) if g41 else A['risk']) // (dist * cfg['pt']))))
        N = np.array(N); return dict(median=int(np.median(N)), min=int(N.min()), max=int(N.max()), skipped=int((N < 1).sum()))
    r = dict(tune=[(str(p), n) for n, p in tune[:8]], chosen=str(best),
             per_micro={w: og.per_micro(D, sg, cfg, *rg) for w, rg in (('tune', og.TUNE), ('test', og.TEST), ('y2026', og.Y26), ('y2025', og.Y25), ('all', ('2020-01-01', '2026-12-31')))})
    og.FIXED = None
    for mode in (['firm'] if inst == 'nq' else ['rule41', 'firm']):
        for acct in og.ACCTS:
            for w, rg in (('test', og.TEST), ('y2026', og.Y26), ('y2025', og.Y25)):
                r[f'{acct}|{mode}|{w}'] = og.sim_full(D, sg, cfg, inst, acct, *rg, mode)
            r[f'{acct}|{mode}|sizes_test'] = sizes(acct, mode, *og.TEST)
    out[inst] = r
    print(inst, json.dumps(r), flush=True)
json.dump(out, open('/tmp/claude-0/s/243845055370/scratchpad/og/fisher_acd/results.json', 'w'), indent=1)
