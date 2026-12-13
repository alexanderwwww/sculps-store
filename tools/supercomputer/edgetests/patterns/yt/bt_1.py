"""Peachy Investor gold NY 30-min ORB, 50% retrace entry (https://www.youtube.com/watch?v=T8rBjP1SLko).

Rules as she says them, coded literally:
  ORB      = high/low of 1m bars opening 08:20..08:49 New York (her "8:20 Eastern, first 30 minutes").
  Bias     = first 5m candle (clock-aligned, from 08:50) that CLOSES above ORB high -> long day,
             below ORB low -> short day.  One bias per day (the first break).
  Entry    = after the break, a later 5m candle trades to the ORB midpoint (low <= mid for long)
             and CLOSES back on the bias side (close > mid).  Enter at that 5m close.
             'strict' reading adds her "long wicks on the bottom": bullish body and the
             lower wick >= 50% of the candle range (mirror for shorts).
             Setup dies if price touches the far ORB edge before a reaction prints.
  Stop     = 'wide'  : the far ORB edge ("if you're entering 50%, you want to risk the bottom of orb")
             'tight' : 0.1 beyond the reaction candle's extreme ("right underneath that reaction area")
  Target   = 'orb'   : the near ORB edge ("from 50% of orb back to the top of orb")
             'hod'   : session high of day so far at entry (low of day for shorts) ("targeting high of day")
  HTF      = optional proxy for her 1h trend: last CLOSED 1h bar close vs 1h EMA50.
  One trade a day, entries until 16:00 NY, flat at 16:55 NY.
Managed on every 1m bar after the entry bar: gap through stop -> fill at bar open; stop before
target inside one bar (worst case).  Costs 0.71 pt per micro round trip, $10/pt/micro.
Alex caps: size = min(N, floor(500 / ((stop_dist + 0.71) * 10))), 0 -> trade skipped; day loss
cap $500 (closed+open, hard exit at -$500), no new trade once day <= -$450; Lucid 50K EOD trailing
$2,000 (floor = max EOD balance - 2000, locks at start+100), breach checked every minute at the worst
mark -> burn, reset, continue.
"""
import sys, json, itertools
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import numpy as np
import bars
import talib

PT, COST = 10.0, 0.71
START = 50000.0

b1 = bars.load('gold', '1m')
h1 = bars.load('gold', '1h')
ema50 = talib.EMA(h1.c.astype(float), 50)
j1h = bars.htf_index(b1, h1)          # last CLOSED 1h bar at the close of each 1m bar

tod = (((b1.hour.astype(int) - 18) % 24) * 60 + b1.minute.astype(int))   # minutes since 18:00 NY
dates = b1.ny_date
ud, first = np.unique(dates, return_index=True)
bounds = list(zip(first, list(first[1:]) + [len(b1)]))

O, H, L, C = b1.o, b1.h, b1.l, b1.c
T_ORB0, T_ORB1 = 860, 890          # 08:20 .. 08:50
T_ENTRY_END = 1320                 # 16:00 (5m candle must close by then)
T_FLAT = 1375                      # 16:55: exit at close of the 1m bar opening 16:54


def find_setups(strict, htf):
    """Per trading day, at most one setup. Uses only finished candles."""
    out = {}
    for d, (a, z) in zip(ud, bounds):
        tt = tod[a:z]
        orb = np.where((tt >= T_ORB0) & (tt < T_ORB1))[0]
        if len(orb) < 25:
            continue
        oh, ol = H[a + orb].max(), L[a + orb].min()
        mid = (oh + ol) / 2
        post = np.where((tt >= T_ORB1) & (tt < T_ENTRY_END))[0]
        if not len(post):
            continue
        grp = tt[post] // 5
        bias, setup = 0, None
        for g in np.unique(grp):
            ix = a + post[grp == g]
            if tod[ix[0]] // 5 * 5 + 5 > T_ENTRY_END:
                break
            # the 5m candle is finished at its last 1m bar; it must be complete (closes at boundary)
            o5, h5, l5, c5 = O[ix[0]], H[ix].max(), L[ix].min(), C[ix[-1]]
            if bias == 0:
                if c5 > oh: bias = 1
                elif c5 < ol: bias = -1
                continue
            if bias == 1:
                if l5 <= ol:            # far edge touched before a reaction: setup failed
                    break
                ok = l5 <= mid and c5 > mid and c5 < oh
                if ok and strict:
                    rng = h5 - l5
                    ok = c5 > o5 and rng > 0 and (min(o5, c5) - l5) >= 0.5 * rng
            else:
                if h5 >= oh:
                    break
                ok = h5 >= mid and c5 < mid and c5 > ol
                if ok and strict:
                    rng = h5 - l5
                    ok = c5 < o5 and rng > 0 and (h5 - max(o5, c5)) >= 0.5 * rng
            if not ok:
                continue
            e = ix[-1]                                  # entry at the close of this 1m bar
            if htf:
                k = j1h[e]
                if k < 50 or np.isnan(ema50[k]):
                    break
                if bias == 1 and not h1.c[k] > ema50[k]: break
                if bias == -1 and not h1.c[k] < ema50[k]: break
            hod, lod = H[a:e + 1].max(), L[a:e + 1].min()
            setup = dict(d=str(d), e=int(e), z=int(z), side=bias, entry=float(c5), oh=float(oh),
                         ol=float(ol), mid=float(mid), rh=float(h5), rl=float(l5),
                         hod=float(hod), lod=float(lod), react_close_tod=int(tod[e]))
            break
        if setup:
            out[str(d)] = setup
    return out


def levels(s, stop, tgt):
    if s['side'] == 1:
        sp = s['ol'] if stop == 'wide' else s['rl'] - 0.1
        tp = s['oh'] if tgt == 'orb' else max(s['hod'], s['oh'])
    else:
        sp = s['oh'] if stop == 'wide' else s['rh'] + 0.1
        tp = s['ol'] if tgt == 'orb' else min(s['lod'], s['ol'])
    return sp, tp


def run(setups, stop, tgt, size, caps, y0='2026-01-01', y1='2026-12-11'):
    bal, hi, floor = START, START, START - 2000
    burns, trades, shrunk, skipped = 0, [], 0, 0
    daypnl = {}
    worst_open = 0.0
    for d in [str(x) for x in ud if y0 <= str(x) <= y1]:
        s = setups.get(d)
        day = 0.0
        if s:
            side, ent, e, z = s['side'], s['entry'], s['e'], s['z']
            sp, tp = levels(s, stop, tgt)
            dist = (ent - sp) * side
            if dist <= 0 or (tp - ent) * side <= 0:
                s = None
            else:
                n = size
                if caps:
                    n = min(size, 15, int(500 // ((dist + COST) * PT)))
                    if n < size: shrunk += 1
                    if n <= 0:
                        skipped += 1; s = None
        if s:
            exitp, why, wo, checked = None, None, 0.0, 0
            for i in range(e + 1, z):
                checked += 1
                worst = L[i] if side == 1 else H[i]
                # account floor (Lucid trailing) and the $500 day cap, at the worst mark of the minute
                lim_price = None
                if caps:
                    room = min(500.0, bal - floor)              # $ the trade may lose incl. cost
                    lim_price = ent - side * (room / (n * PT) - COST)
                else:
                    room = bal - floor
                    lim_price = ent - side * (room / (n * PT) - COST)
                # stop first (worst case), then floor/day cap, then target
                cand = []
                if (O[i] - sp) * side <= 0: cand.append((O[i], 'stop'))
                elif (worst - sp) * side <= 0: cand.append((sp, 'stop'))
                if (O[i] - lim_price) * side <= 0: cand.append((O[i], 'limit'))
                elif (worst - lim_price) * side <= 0: cand.append((lim_price, 'limit'))
                if cand:
                    # the one hit first going against us = the less adverse price
                    exitp, why = max(cand, key=lambda x: x[0] * side)
                    wo = min(wo, (exitp - ent) * side * n * PT)
                    break
                wo = min(wo, (worst - ent) * side * n * PT)
                best = H[i] if side == 1 else L[i]
                if (best - tp) * side >= 0:
                    exitp, why = tp, 'target'; break
                if tod[i] >= T_FLAT - 1:
                    exitp, why = C[i], 'flat'; break
            if exitp is None:
                exitp, why = C[z - 1], 'eod'
            pnl = (exitp - ent) * side * n * PT - COST * n * PT
            worst_open = min(worst_open, wo)
            bal += pnl; day += pnl
            if bal <= floor + 1e-6:
                burns += 1
                why += '+BURN'
            trades.append(dict(d=d, side=side, n=n, entry=ent, stop=sp, tp=tp, exit=float(exitp),
                               why=why, pnl=round(pnl, 2), checked=checked, e=e))
        daypnl[d] = day
        if bal <= floor + 1e-6:
            bal, hi, floor = START, START, START - 2000
            continue
        hi = max(hi, bal)
        floor = min(hi - 2000, START + 100)
    pn = np.array([t['pnl'] for t in trades]) if trades else np.zeros(0)
    ndays = len(daypnl)
    l3 = sum(v for k, v in daypnl.items() if k >= '2026-09-11')
    return dict(trades=len(trades), win_pct=round(100 * (pn > 0).mean(), 1) if len(pn) else 0,
                profit=round(pn.sum(), 2), per_day=round(pn.sum() / max(ndays, 1), 2), days=ndays,
                burns=burns, worst_day=round(min(daypnl.values()) if daypnl else 0, 2),
                worst_open=round(worst_open, 2), last3mo=round(l3, 2), shrunk=shrunk,
                skipped=skipped, avg_n=round(np.mean([t['n'] for t in trades]), 2) if trades else 0,
                tl=trades)


def selfcheck(setups, res):
    # lookahead: ORB fully formed before the first 5m candle used; entry = close of reaction candle
    for s in setups.values():
        e = s['e']; a = int(np.searchsorted(dates, np.datetime64(s['d'])))
        assert s['react_close_tod'] >= T_ORB1 + 9, s           # break candle + reaction candle at least
        orb = (tod[a:e + 1] >= T_ORB0) & (tod[a:e + 1] < T_ORB1)
        assert abs(H[a:e + 1][orb].max() - s['oh']) < 1e-9 and abs(L[a:e + 1][orb].min() - s['ol']) < 1e-9
        assert abs(H[a:e + 1].max() - s['hod']) < 1e-9 and abs(L[a:e + 1].min() - s['lod']) < 1e-9
        assert h1.te[j1h[e]] <= b1.te[e]                        # 1h bar used was closed
    # unmanaged: every trade checked each minute from entry+1 to its exit; independent recheck
    for t in res['tl']:
        s = setups[t['d']]; e, z = s['e'], s['z']
        assert t['checked'] >= 1 or t['why'] == 'eod', t
        seg = slice(e + 1, e + 1 + t['checked'])
        if t['why'] == 'target':
            # no stop touch on any minute before the exit minute
            adv = L[seg] if t['side'] == 1 else H[seg]
            assert np.all((adv[:-1] - t['stop']) * t['side'] > 0), t
        # independent re-scan: the exit minute must be the FIRST minute where stop, target or 16:54 hits
        sd = t['side']; idx = np.arange(e + 1, z)
        adv = np.where(sd == 1, L[idx], H[idx]); fav = np.where(sd == 1, H[idx], L[idx])
        hits = np.where(((adv - t['stop']) * sd <= 0) | ((fav - t['tp']) * sd >= 0) | (tod[idx] >= T_FLAT - 1))[0]
        exp = idx[hits[0]] if len(hits) else z - 1
        got = e + t['checked']
        if t['why'].split('+')[0] in ('stop', 'target', 'flat'):
            assert got == exp, (t, exp)
        else:
            assert got <= exp, (t, exp)


setups_cache = {}
def get_setups(strict, htf):
    k = (strict, htf)
    if k not in setups_cache:
        setups_cache[k] = find_setups(strict, htf)
    return setups_cache[k]


if __name__ == '__main__':
    rows = []
    for strict, htf, stop, tgt in itertools.product([False, True], [False, True], ['wide', 'tight'], ['orb', 'hod']):
        S = get_setups(strict, htf)
        lab = f"{'strict' if strict else 'simple'}-wick / {'1h-EMA50' if htf else 'no-HTF'} / stop {stop} / target {tgt}"
        for size in [3, 5, 10, 15]:
            r = run(S, stop, tgt, size, True)
            selfcheck(S, r)
            rows.append(dict(label=lab + f' / {size} micro (caps)', **{k: v for k, v in r.items() if k != 'tl'}))
        r = run(S, stop, tgt, 15, False)
        selfcheck(S, r)
        rows.append(dict(label=lab + ' / 15 micro AS IN VIDEO (no caps)', **{k: v for k, v in r.items() if k != 'tl'}))
        # internal robustness, points per trade at 1 micro uncapped, older years
        for y in range(2020, 2026):
            ri = run(S, stop, tgt, 1, False, f'{y}-01-01', f'{y}-12-31')
            rows.append(dict(label='INTERNAL ' + lab + f' / {y} 1 micro', **{k: v for k, v in ri.items() if k != 'tl'}))
    json.dump(rows, open('/tmp/claude-0/s/243845055370/scratchpad/patterns/yt/bt_1_results.json', 'w'), indent=1)
    for r in rows:
        if r['label'].startswith('INTERNAL'): continue
        print(f"{r['label']:<78} n={r['trades']:>3} win={r['win_pct']:>5} P={r['profit']:>9} /d={r['per_day']:>7} "
              f"burn={r['burns']} wd={r['worst_day']:>8} wo={r['worst_open']:>8} l3={r['last3mo']:>8} avgN={r['avg_n']} shr={r['shrunk']} skip={r['skipped']}")
