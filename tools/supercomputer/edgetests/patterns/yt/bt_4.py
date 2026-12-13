"""Trade with Pat: 'The ULTIMATE Gold Scalping Strategy (15 Minute ORB)' (https://www.youtube.com/watch?v=9J2fkhpyHdA).

Rules coded from the transcript (angle0/subs/9J2fkhpyHdA.txt), all times New York:
  Step 1  Range = high / low of the first 15-minute candle 09:30..09:45 (1m bars 09:30..09:44, >= 12 of 15 present).
  Step 2  On 5-minute candles (clock aligned, 09:45, 09:50, ...): wait for a 5m CLOSE above the range high (long)
          or below the range low (short). Wicks do not count ("avoid that initial wick").
  Step 3  Retest entry: after that 5m candle has closed, a resting limit at the broken edge
          (buy limit at range high / sell limit at range low). Filled on the first later 1m bar that trades
          through the edge, at the edge (or at the bar open if it opened beyond the edge: a resting limit fills there).
          Stop "below the range": range low - 0.1 for longs, range high + 0.1 for shorts.
          Target "a fixed nearby level" picked by eye -> readings TGT = 0.5 x range width, 1.0 x range width.
  Filter  "since the beginning of 2026 ... huge downtrend. So all I'm looking for is sell trades":
          FILT = 'none' : both sides, the first 5m close outside decides the day
                 'ytd'  : last CLOSED daily close vs the open of the calendar year -> below = sells only, above = buys only
                 'sma50': last CLOSED daily close vs the 50-day SMA of closed daily closes
          With a filter, a 5m close outside on the wrong side is ignored (his example: close above, back inside, ignored).
  Window  He trades the morning stream. DEADLINE = 12:00 (base) or 16:00 (loose): the 5m break and the fill must
          both happen before it, otherwise no trade. Trade managed every 1m bar until stop / target / 16:55 flat.
  Step 4  (grid / martingale re-entries with larger size) NOT coded: it breaks the $500 day cap and 15-micro limit.
  One trade a day. Fill bar: stop counted if touched, target not counted (worst case). Later bars: stop before target.
Costs 0.71 pt per micro round trip, $10/pt/micro.
Alex caps: size = min(N, 15, floor(500 / ((stop_dist + 0.71) * 10))), 0 -> impossible (skipped); hard exit when the day
is down $500 closed+open (worst mark of each minute); Lucid 50K EOD trailing $2,000 (floor = max EOD balance - 2000,
stops trailing at start+100), floor touched intraday -> burn, reset, continue.
'As in video (no caps)': 15 micro fixed, no day cap, no size shrink (only the account floor counts burns).
"""
import sys, json
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import numpy as np
import bars

PT, COST, TICK = 10.0, 0.71, 0.1
START = 50000.0
OUT = '/tmp/claude-0/s/243845055370/scratchpad/patterns/yt/bt_4_results.json'

b1 = bars.load('gold', '1m')
d1 = bars.load('gold', '1d')
tod = (((b1.hour.astype(int) - 18) % 24) * 60 + b1.minute.astype(int))   # minutes since 18:00 NY
ud, first = np.unique(b1.ny_date, return_index=True)
bounds = list(zip(first, list(first[1:]) + [len(b1)]))
O, H, L, C, T = b1.o, b1.h, b1.l, b1.c, b1.t

T_R0, T_R1 = 930, 945          # 09:30 .. 09:45
T_FLAT = 1375                  # 16:55
DEADLINES = {'12:00': 1080, '16:00': 1320}

# daily context from CLOSED daily bars only
dD = np.array([str(x) for x in d1.ny_date])
dC, dO = d1.c, d1.o
year_open = {}
for k in range(len(d1)):
    y = dD[k][:4]
    if y not in year_open: year_open[y] = (float(dO[k]), int(d1.t[k]))

DAY = {}
for d, (a, z) in zip(ud, bounds):
    d = str(d)
    tt = tod[a:z]
    rx = np.where((tt >= T_R0) & (tt < T_R1))[0]
    if len(rx) < 12:
        continue
    rh, rl = float(H[a + rx].max()), float(L[a + rx].min())
    if rh - rl <= 0:
        continue
    # last daily bar closed by 09:45 of this day = previous session (te <= time of the range close)
    t945 = int(T[a + rx[-1]]) + 60
    j = int(np.searchsorted(d1.te, t945, side='right') - 1)
    if j < 50:
        continue
    assert d1.te[j] <= t945 and dD[j] < d
    pc = float(dC[j])
    sma = float(dC[j - 49:j + 1].mean())
    yo, yot = year_open[d[:4]]           # open of the year's first session (18:00 the evening before: known by 09:45)
    assert yot < t945
    DAY[d] = dict(a=int(a), z=int(z), rh=rh, rl=rl, w=rh - rl, rlast=int(a + rx[-1]),
                  ytd=(1 if pc > yo else -1), sma50=(1 if pc > sma else -1))


def c5(a, z, t0, t1):
    """5m candles (clock aligned) from 1m bars with tod in [t0,t1): (last_idx, o, h, l, c, end_tod)."""
    tt = tod[a:z]
    idx = np.where((tt >= t0) & (tt < t1))[0]
    out = []
    if not len(idx): return out
    g = tt[idx] // 5
    for k in np.unique(g):
        ix = a + idx[g == k]
        out.append((int(ix[-1]), O[ix[0]], H[ix].max(), L[ix].min(), C[ix[-1]], int(k * 5 + 5)))
    return out


def find_setups(filt, tgt, dl):
    T_DL = DEADLINES[dl]
    out, why = {}, {}
    for d, D in DAY.items():
        a, z, rh, rl, w = D['a'], D['z'], D['rh'], D['rl'], D['w']
        allow = None if filt == 'none' else D[filt]
        side = None
        for (e, o, h, l, c, endt) in c5(a, z, T_R1, T_DL):
            s = 1 if c > rh else (-1 if c < rl else 0)
            if s == 0: continue
            if allow is not None and s != allow: continue
            side, brk, brk_end = s, e, endt
            break
        if side is None:
            why[d] = 'nobreak'; continue
        edge = rh if side == 1 else rl
        stop = (rl - TICK) if side == 1 else (rh + TICK)
        tp = edge + side * tgt * w
        fill = None
        for i in range(brk + 1, z):
            if tod[i] < brk_end: continue          # 5m candle not finished (cannot happen: brk is its last 1m)
            if tod[i] >= T_DL: break
            if (L[i] <= edge) if side == 1 else (H[i] >= edge):
                fill = i; break
        if fill is None:
            why[d] = 'noretest'; continue
        ent = min(O[fill], edge) if side == 1 else max(O[fill], edge)
        if (ent - stop) * side <= 0:
            why[d] = 'gap_through_stop'; continue
        out[d] = dict(d=d, brk=brk, f=int(fill), z=z, side=side, entry=float(ent), stop=float(stop), tp=float(tp),
                      rh=rh, rl=rl, brk_end=brk_end, filt=filt)
    return out, why


def run(setups, size, caps, y0='2026-01-01', y1='2026-12-11'):
    bal, hi, floor = START, START, START - 2000
    burns, trades, shrunk, skipped = 0, [], 0, 0
    daypnl, worst_open = {}, 0.0
    for d in [str(x) for x in ud if y0 <= str(x) <= y1]:
        s = setups.get(d)
        day = 0.0
        if s:
            side, ent, f, z, sp, tp = s['side'], s['entry'], s['f'], s['z'], s['stop'], s['tp']
            dist = (ent - sp) * side
            n = size
            if caps:
                n = min(size, 15, int(500 // ((dist + COST) * PT)))
                if n < size: shrunk += 1
                if n <= 0: skipped += 1; s = None
        if s:
            exitp, why, wo, checked = None, None, 0.0, 0
            for i in range(f, z):
                checked += 1
                worst = L[i] if side == 1 else H[i]
                room = min(500.0, bal - floor) if caps else (bal - floor)
                lim_price = ent - side * (room / (n * PT) - COST)
                po = ent if i == f else O[i]           # on the fill bar the trade starts at the entry price
                cand = []
                if (po - sp) * side <= 0: cand.append((po, 'stop'))
                elif (worst - sp) * side <= 0: cand.append((sp, 'stop'))
                if (po - lim_price) * side <= 0: cand.append((po, 'limit'))
                elif (worst - lim_price) * side <= 0: cand.append((lim_price, 'limit'))
                if cand:
                    exitp, why = max(cand, key=lambda x: x[0] * side)
                    wo = min(wo, (exitp - ent) * side * n * PT)
                    break
                wo = min(wo, (worst - ent) * side * n * PT)
                best = H[i] if side == 1 else L[i]
                if i > f and (best - tp) * side >= 0:
                    exitp, why = tp, 'target'; break
                if tod[i] >= T_FLAT - 1:
                    exitp, why = C[i], 'flat'; break
            if exitp is None:
                exitp, why = C[z - 1], 'eod'
            pnl = (exitp - ent) * side * n * PT - COST * n * PT
            worst_open = min(worst_open, wo - COST * n * PT)
            bal += pnl; day += pnl
            if bal <= floor + 1e-6:
                burns += 1; why += '+BURN'
            trades.append(dict(d=d, side=side, n=n, entry=ent, stop=sp, tp=tp, exit=float(exitp), why=why,
                               pnl=round(pnl, 2), checked=checked, f=f, dist=round(dist, 2)))
        daypnl[d] = day
        if bal <= floor + 1e-6:
            bal, hi, floor = START, START, START - 2000
            continue
        hi = max(hi, bal)
        floor = min(hi - 2000, START + 100)
    pn = np.array([t['pnl'] for t in trades]) if trades else np.zeros(0)
    ndays = len(daypnl)
    l3 = sum(v for k, v in daypnl.items() if k >= '2026-09-11')
    whys = {}
    for t in trades:
        k = t['why'].split('+')[0]; whys[k] = whys.get(k, 0) + 1
    return dict(trades=len(trades), win_pct=round(100 * (pn > 0).mean(), 1) if len(pn) else 0,
                profit=round(pn.sum(), 2), per_day=round(pn.sum() / max(ndays, 1), 2), days=ndays,
                burns=burns, worst_day=round(min(daypnl.values()) if daypnl else 0, 2),
                worst_open=round(worst_open, 2), last3mo=round(l3, 2), shrunk=shrunk,
                impossible=skipped, avg_n=round(np.mean([t['n'] for t in trades]), 2) if trades else 0,
                exits=whys, tl=trades)


def selfcheck(setups, res):
    for s in setups.values():
        D = DAY[s['d']]
        assert D['rlast'] < s['brk'] < s['f'], s                       # range closed, break candle closed, then fill
        assert tod[s['brk']] >= T_R1 and tod[s['f']] >= s['brk_end']
        ix = np.arange(D['a'], s['brk'] + 1)
        ix = ix[(tod[ix] >= (tod[s['brk']] // 5) * 5)]
        assert C[s['brk']] > s['rh'] if s['side'] == 1 else C[s['brk']] < s['rl']   # the 5m CLOSE is outside
        if s['filt'] != 'none':
            assert s['side'] == D[s['filt']]
        # no earlier 1m bar between the break close and the fill touched the edge
        mid = np.arange(s['brk'] + 1, s['f'])
        edge = s['rh'] if s['side'] == 1 else s['rl']
        if len(mid):
            assert (L[mid].min() > edge) if s['side'] == 1 else (H[mid].max() < edge)
    for t in res['tl']:
        s = setups[t['d']]; f, z, sd = s['f'], s['z'], t['side']
        idx = np.arange(f, z)
        adv = np.where(sd == 1, L[idx], H[idx]); fav = np.where(sd == 1, H[idx], L[idx])
        hit = ((adv - t['stop']) * sd <= 0) | (((fav - t['tp']) * sd >= 0) & (idx > f)) | (tod[idx] >= T_FLAT - 1)
        hits = np.where(hit)[0]
        exp = idx[hits[0]] if len(hits) else z - 1
        got = f + t['checked'] - 1
        k = t['why'].split('+')[0]
        if k in ('stop', 'target', 'flat'):
            assert got == exp, (t, exp)        # closed on the first minute its stop / target / flat was reached
        else:
            assert got <= exp, (t, exp)        # day-cap / floor exit can only come earlier
        assert t['checked'] >= 1, t
        if k == 'eod':                         # early-close session (holiday): flat on its last 1m bar
            assert tod[z - 1] < T_FLAT - 1 and got == z - 1, t


if __name__ == '__main__':
    rows, funnel, keep = [], {}, {}
    for dl in ['12:00', '16:00']:
        for filt in ['ytd', 'sma50', 'none']:
            for tgt in [0.5, 1.0]:
                S, W = find_setups(filt, tgt, dl)
                lab = f'filter {filt}, target {tgt}x range, window to {dl}'
                f = {}
                for d, wy in W.items():
                    if '2026-01-01' <= d <= '2026-12-11': f[wy] = f.get(wy, 0) + 1
                f['setup'] = sum(1 for d in S if '2026-01-01' <= d <= '2026-12-11')
                funnel[lab] = f
                for size in [3, 5, 10, 15]:
                    r = run(S, size, True); selfcheck(S, r)
                    rows.append(dict(label=lab + f' / {size} micro (caps)', size=size, **{k: v for k, v in r.items() if k != 'tl'}))
                r = run(S, 15, False); selfcheck(S, r)
                rows.append(dict(label=lab + ' / 15 micro AS IN VIDEO (no caps)', size=15, **{k: v for k, v in r.items() if k != 'tl'}))
                keep[lab] = r['tl']
                for y in range(2020, 2026):
                    ri = run(S, 1, False, f'{y}-01-01', f'{y}-12-31')
                    rows.append(dict(label='INTERNAL ' + lab + f' / {y} 1 micro', size=1, **{k: v for k, v in ri.items() if k != 'tl'}))
    # range width stats 2026 (to explain the size shrink)
    w26 = np.array([D['w'] for d, D in DAY.items() if '2026-01-01' <= d <= '2026-12-11'])
    stats = dict(days=len(w26), median=float(np.median(w26)), p25=float(np.percentile(w26, 25)),
                 p75=float(np.percentile(w26, 75)), max=float(w26.max()),
                 ytd_short_days=sum(1 for d, D in DAY.items() if d >= '2026-01-01' and D['ytd'] == -1),
                 sma_short_days=sum(1 for d, D in DAY.items() if d >= '2026-01-01' and D['sma50'] == -1))
    json.dump(dict(rows=rows, funnel=funnel, width2026=stats, trades_nocap=keep), open(OUT, 'w'), indent=1, default=str)
    print('RANGE WIDTH 2026', stats)
    for k, v in funnel.items():
        print('FUNNEL 2026', k, v)
    for r in rows:
        print(f"{r['label']:<82} n={r['trades']:>3} win={r['win_pct']:>5} P={r['profit']:>9} /d={r['per_day']:>7} "
              f"burn={r['burns']} wd={r['worst_day']:>8} wo={r['worst_open']:>8} l3={r['last3mo']:>8} avgN={r['avg_n']} "
              f"shr={r['shrunk']} imp={r['impossible']} ex={r['exits']}")
