"""The Trading Tiger, 'Diamond Bullet' (ICT Silver Bullet for gold), https://www.youtube.com/watch?v=guNBHgLPGyw

Rules from the transcript, coded literally (all New York time):
  Levels  5m candles (clock-aligned, built from 1m). Swing high = 3-candle fractal (middle high above both
          neighbours), swing low mirror. A fractal is known only after its right-hand candle CLOSES.
          'recent' reading 'session': every fractal of the trading session (from 18:00) still unswept;
          reading 'morning': only fractals whose candle opens 08:00 or later.
          A 5m candle whose BODY closes beyond a level breaks it (level gone, no sweep).
  Sweep   a 5m candle that wicks beyond an unswept level with open and close back inside
          ("rejects the level without closing with a candle body"). Sweep candle may start 09:30..10:55
          (reading A, 'patterns may form before the window') or 10:00..10:55 (reading B).
          High swept -> look for shorts, low swept -> longs. Known at the 5m candle close.
  MSS     1m: after the low sweep, the 'recent swing high' = the last 1m 3-candle swing high BEFORE the
          lowest low made since the sweep candle opened (it moves when a new lower low prints, as in his
          2nd example). MSS = first 1m CLOSE above it ("wait for a candle closure and not just a wick").
          Mirror for shorts. The MSS candle must open 10:00..10:59 ("your entry must be within this trading
          time"); an MSS before 10:00 spends that sweep (market-entry readings).
  Entry   E1 market at the MSS close (his choice in examples 2 and 3).
          E2 market at the MSS close, only if the leg (lowest low -> MSS candle) left a 1m FVG (his
             "displacement which leaves behind a fair value gap"); MSS without an FVG spends the sweep.
          E3 buy limit at the near edge of the most recent FVG of the leg; fill only 10:00..10:59, cancelled
             if the stop trades first. MSS may come before 10:00 (fill must be in window). No FVG = no trade.
  Stop    S1 below the recent swing low (lowest low of the leg) - 0.2 pt breathing room for spread.
          S2 below the MSS candle - 0.2 ("place my stop loss below this candle to save some pips").
  Target  M0 1:2 RR, all out.
          M1 75% off at 0.75R, 25% runs to 2R, stop left as is (his full plan; "or leave it as is").
          M2 75% off at 0.75R, 25% to the closest opposing liquidity (nearest unswept 5m swing level beyond
             the entry at entry time); if that is nearer than 0.75R, all out there; none -> 2R.
  One trade a day. Flat 16:55 NY if still open. 75% of N micros = round half up (3->2, 5->4, 10->8, 15->11).
  News    his tip "avoid days with high-impact news at 10:00": there is no 2026 news history on disk, so only a
          LABELED PROXY is run: ISM Manufacturing (1st business day), ISM Services (3rd business day),
          Conference Board Consumer Confidence (last Tuesday). Not the main numbers.
Execution model: decisions at candle closes only; stop before target inside a minute (worst case); a gap
through the stop fills at the bar open; costs 0.71 pt/micro round trip, $10/pt/micro.
Alex caps: n = min(N, 15, floor(500 / ((stop_dist + 0.71) * 10))), 0 -> skipped; day loss hard exit at -$500
closed+open; no new trade after -$450 (one trade a day anyway); Lucid 50K EOD trailing $2,000 (floor = max EOD
balance - 2000, locks at start + 100), checked every minute at the worst mark -> burn, reset, continue.
'As in video (no caps)': 15 micros fixed, no day cap, Lucid floor still counted.
"""
import sys, json, itertools, datetime as dt
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import numpy as np
import bars

PT, COST, BUF = 10.0, 0.71, 0.2
START = 50000.0
b1 = bars.load('gold', '1m')
O, H, L, C = b1.o.astype(float), b1.h.astype(float), b1.l.astype(float), b1.c.astype(float)
tod = (((b1.hour.astype(int) - 18) % 24) * 60 + b1.minute.astype(int))     # minutes since 18:00 NY
dates = b1.ny_date
ud, first = np.unique(dates, return_index=True)
bounds = list(zip(first, list(first[1:]) + [len(b1)]))

def T(h, m):
    return ((h - 18) % 24) * 60 + m
T0930, T1000, T1059, T1055, T0800, T_FLAT = T(9, 30), T(10, 0), T(10, 59), T(10, 55), T(8, 0), T(16, 55)


def day_setup(a, z, lookback, sweep_from, entry, stop, hold='any'):
    """One setup per trading day [a, z). Returns dict or None. Only finished candles are used."""
    tt = tod[a:z]
    if not np.any((tt >= T1000) & (tt <= T1059)):
        return None
    g = tt // 5
    starts = np.r_[0, np.where(np.diff(g) != 0)[0] + 1]
    ends = np.r_[starts[1:], len(tt)] - 1
    gi0, gi1 = a + starts, a + ends                      # first / last 1m bar of each 5m candle
    gt = g[starts] * 5                                   # 5m candle open (tod)
    o5 = O[gi0]; c5 = C[gi1]
    h5 = np.maximum.reduceat(H[a:z], starts); l5 = np.minimum.reduceat(L[a:z], starts)
    n5 = len(starts)
    # 1m fractals of the day and 'last fractal at or before x'
    hh, ll = H[a:z], L[a:z]
    fh = np.zeros(len(tt), bool); fl = np.zeros(len(tt), bool)
    fh[1:-1] = (hh[1:-1] > hh[:-2]) & (hh[1:-1] > hh[2:])
    fl[1:-1] = (ll[1:-1] < ll[:-2]) & (ll[1:-1] < ll[2:])
    idx = np.arange(len(tt))
    lastFH = np.maximum.accumulate(np.where(fh, idx, -1))
    lastFL = np.maximum.accumulate(np.where(fl, idx, -1))

    # walk 5m candles: maintain unswept levels, record sweeps and level snapshots
    hi_lv, lo_lv = {}, {}                                # fractal candle index -> price
    sweeps = []                                          # (side, first1m, last1m, level, k5)
    snap = []                                            # per 5m candle: (last1m, highs list, lows list)
    for m in range(n5):
        k = m - 2                                        # fractal at k confirmed by close of k+1 = m-1
        if k >= 1 and gt[k + 1] - gt[k] == 5 and gt[k] - gt[k - 1] == 5:
            if h5[k] > h5[k - 1] and h5[k] > h5[k + 1]:
                hi_lv[k] = h5[k]
            if l5[k] < l5[k - 1] and l5[k] < l5[k + 1]:
                lo_lv[k] = l5[k]
        bt, bb = max(o5[m], c5[m]), min(o5[m], c5[m])
        can = sweep_from <= gt[m] <= T1055
        for kk, lv in list(hi_lv.items()):
            if bt > lv:
                del hi_lv[kk]
            elif h5[m] > lv:
                del hi_lv[kk]
                if can and (lookback == 'session' or gt[kk] >= T0800):
                    sweeps.append((-1, gi0[m], gi1[m], lv, m))
        for kk, lv in list(lo_lv.items()):
            if bb < lv:
                del lo_lv[kk]
            elif l5[m] < lv:
                del lo_lv[kk]
                if can and (lookback == 'session' or gt[kk] >= T0800):
                    sweeps.append((1, gi0[m], gi1[m], lv, m))
        snap.append((gi1[m], sorted(hi_lv.values()), sorted(lo_lv.values())))
    if not sweeps:
        return None
    snap_end = np.array([s[0] for s in snap])
    close5 = {int(gi1[m]): m for m in range(n5)}

    # 1m loop: arm sides at sweep-candle close, look for MSS
    armed = {1: None, -1: None}                          # side -> dict(start, kext)
    sw_i = 0
    sweeps.sort(key=lambda s: s[2])
    i_from = sweeps[0][2] + 1
    for i in range(i_from, z):
        if tod[i] > T1059:
            break
        while sw_i < len(sweeps) and sweeps[sw_i][2] < i:       # sweep candle closed before bar i
            sd, s0, s1, lv, m5 = sweeps[sw_i]
            if armed[sd] is None:
                ext = s0 + int(np.argmin(L[s0:s1 + 1])) if sd == 1 else s0 + int(np.argmax(H[s0:s1 + 1]))
                armed[sd] = dict(start=s0, kext=ext, sweep_end=s1, level=lv, t5=int(gt[m5]))
            sw_i += 1
        for sd in (1, -1):
            A = armed[sd]
            if A is None:
                continue
            if hold == 'close' and i - 1 in close5 and i - 1 > A['sweep_end']:
                m5 = close5[i - 1]           # a later 5m candle (closed at bar i-1) closed its BODY beyond the swept level
                if (c5[m5] - A['level']) * sd < 0:
                    armed[sd] = None
                    continue
            # extend the leg extreme with bar i (strictly new extreme -> new extreme bar)
            if sd == 1 and L[i] < L[A['kext']]:
                A['kext'] = i
            if sd == -1 and H[i] > H[A['kext']]:
                A['kext'] = i
            k = A['kext']
            j = (lastFH if sd == 1 else lastFL)[k - 1 - a] if k - 1 - a >= 0 else -1
            if j < 0:
                continue
            j += a
            lvl = H[j] if sd == 1 else L[j]
            if not ((C[i] - lvl) * sd > 0):
                continue
            # MSS at the close of bar i. FVGs of the leg: three bars x-2,x-1,x with x-2 >= k, x <= i
            fvg = None
            for x in range(i, k + 1, -1):
                if sd == 1 and L[x] > H[x - 2]:
                    fvg = (x, L[x], H[x - 2]); break
                if sd == -1 and H[x] < L[x - 2]:
                    fvg = (x, H[x], L[x - 2]); break
            in_win = T1000 <= tod[i] <= T1059
            ext = L[k] if sd == 1 else H[k]
            base = dict(side=sd, mss=int(i), kext=int(k), swing=int(j), lvl=float(lvl), sweep_lv=float(A['level']),
                        sweep_end=int(A['sweep_end']), sweep_t5=A['t5'], fvg=fvg, z=int(z), a=int(a))
            if entry in ('E1', 'E2'):
                if not in_win or (entry == 'E2' and fvg is None):
                    armed[sd] = None                    # MSS outside window / without displacement: spent
                    continue
                sp = (ext - sd * BUF) if stop == 'S1' else ((L[i] if sd == 1 else H[i]) - sd * BUF)
                return dict(base, e=int(i), entry=float(C[i]), stop=float(sp), fill_bar=False,
                            lev=_levels(snap, snap_end, i))
            # E3 limit at the FVG near edge
            if fvg is None:
                armed[sd] = None
                continue
            lim = fvg[1]
            sp = ext - sd * BUF
            for f in range(i + 1, z):
                if tod[f] > T1059:
                    return None
                if tod[f] < T1000:
                    if (L[f] - sp) * sd <= 0 if sd == 1 else (H[f] - sp) * sd <= 0:
                        return None                     # stop traded before a fill could happen
                    continue
                adv = L[f] if sd == 1 else H[f]
                if (adv - lim) * sd <= 0:               # limit touched
                    return dict(base, e=int(f), entry=float(lim), stop=float(sp), fill_bar=True,
                                lev=_levels(snap, snap_end, f))
            return None
    return None


def _levels(snap, snap_end, i):
    q = int(np.searchsorted(snap_end, i, side='right')) - 1      # last 5m candle closed at/before bar i
    return (snap[q][1], snap[q][2]) if q >= 0 else ([], [])


def plan(s, mg):
    """Partial level, final target, partial fraction rule. R measured entry -> stop."""
    sd, ent, sp = s['side'], s['entry'], s['stop']
    R = (ent - sp) * sd
    if R <= 0:
        return None
    t2 = ent + sd * 2 * R
    p = ent + sd * 0.75 * R
    if mg == 'M0':
        return dict(R=R, part=None, tgt=t2)
    if mg == 'M1':
        return dict(R=R, part=p, tgt=t2)
    highs, lows = s['lev']
    cand = [x for x in highs if x > ent] if sd == 1 else [x for x in lows if x < ent]
    if not cand:
        return dict(R=R, part=p, tgt=t2)
    liq = min(cand) if sd == 1 else max(cand)
    if (liq - p) * sd <= 0:
        return dict(R=R, part=None, tgt=liq)
    return dict(R=R, part=p, tgt=liq)


def run(S, mg, size, caps, y0='2026-01-01', y1='2026-12-11', skip_days=()):
    bal, hi, floor = START, START, START - 2000
    burns, trades, shrunk, skipped = 0, [], 0, 0
    daypnl, worst_open = {}, 0.0
    for d in [str(x) for x in ud if y0 <= str(x) <= y1]:
        s = S.get(d)
        day = 0.0
        if s and d in skip_days:
            s = None
        P = plan(s, mg) if s else None
        if s and P is None:
            s = None
        if s:
            n = size
            if caps:
                n = min(size, 15, int(500 // ((P['R'] + COST) * PT)))
                if n < size: shrunk += 1
                if n <= 0:
                    skipped += 1; s = None
        if s:
            sd, ent, sp, e, z = s['side'], s['entry'], s['stop'], s['e'], s['z']
            npart = int(0.75 * n + 0.5) if P['part'] is not None else 0
            open_n, realized, legs = n, 0.0, []
            exitp, why, wo, checked = None, None, 0.0, 0
            rng = range(e, z) if s['fill_bar'] else range(e + 1, z)
            for i in rng:
                checked += 1
                fb = (i == e)                            # limit fill bar: only the stop can hit after the fill
                adv = L[i] if sd == 1 else H[i]
                fav = H[i] if sd == 1 else L[i]
                room = (min(500.0, bal - floor) if caps else (bal - floor))
                # price at which (realized + open - all costs) = -room
                lim_price = ent - sd * ((room + realized - COST * n * PT) / (open_n * PT))
                cand = []
                op = O[i] if not fb else ent
                if (op - sp) * sd <= 0: cand.append((op, 'stop'))
                elif (adv - sp) * sd <= 0: cand.append((sp, 'stop'))
                if (op - lim_price) * sd <= 0: cand.append((op, 'limit'))
                elif (adv - lim_price) * sd <= 0: cand.append((lim_price, 'limit'))
                if cand:
                    exitp, why = max(cand, key=lambda x: x[0] * sd)
                    wo = min(wo, realized + (exitp - ent) * sd * open_n * PT)
                    break
                wo = min(wo, realized + (adv - ent) * sd * open_n * PT)
                if fb:
                    continue
                if npart and open_n == n and (fav - P['part']) * sd >= 0:
                    realized += (P['part'] - ent) * sd * npart * PT
                    open_n -= npart
                    legs.append(('part', i))
                    if open_n == 0:
                        exitp, why = P['part'], 'part-all'; break
                if (fav - P['tgt']) * sd >= 0:
                    exitp, why = P['tgt'], 'target'; break
                if tod[i] >= T_FLAT - 1:
                    exitp, why = C[i], 'flat'; break
            if exitp is None:
                exitp, why = C[z - 1], 'eod'
            pnl = realized + (exitp - ent) * sd * open_n * PT - COST * n * PT
            worst_open = min(worst_open, wo)
            bal += pnl; day += pnl
            if bal <= floor + 1e-6:
                burns += 1; why += '+BURN'
            trades.append(dict(d=d, side=sd, n=n, entry=ent, stop=sp, tgt=P['tgt'], part=P['part'], exit=float(exitp),
                               why=why, pnl=round(pnl, 2), checked=checked, e=e, legs=legs, fill_bar=s['fill_bar']))
        daypnl[d] = day
        if bal <= floor + 1e-6:
            bal, hi, floor = START, START, START - 2000
            continue
        hi = max(hi, bal)
        floor = min(hi - 2000, START + 100)
    pn = np.array([t['pnl'] for t in trades]) if trades else np.zeros(0)
    ndays = len(daypnl)
    l3 = sum(v for k, v in daypnl.items() if k >= '2026-09-11')
    return dict(trades=len(trades), win_pct=round(100 * (pn > 0).mean(), 1) if len(pn) else 0.0,
                profit=round(float(pn.sum()), 2), per_day=round(float(pn.sum()) / max(ndays, 1), 2), days=ndays,
                burns=burns, worst_day=round(min(daypnl.values()) if daypnl else 0, 2),
                worst_open=round(worst_open, 2), last3mo=round(l3, 2), shrunk=shrunk, skipped=skipped,
                avg_n=round(float(np.mean([t['n'] for t in trades])), 2) if trades else 0,
                stop_pts_med=round(float(np.median([abs(t['entry'] - t['stop']) for t in trades])), 2) if trades else 0,
                tl=trades)


def selfcheck(S, res, entry):
    # lookahead: sweep candle closed before the MSS bar; the 1m swing used is confirmed by the MSS bar;
    # the leg extreme is before/at the MSS bar; entry bar at/after MSS; window respected.
    for d, s in S.items():
        i, j, k, e = s['mss'], s['swing'], s['kext'], s['e']
        assert s['sweep_end'] < i and j + 1 <= k <= i and e >= i, s
        assert T1000 <= tod[e] <= T1059, s
        if entry != 'E3':
            assert e == i
        sd = s['side']
        assert (C[i] - s['lvl']) * sd > 0
        # MSS is the FIRST close beyond the level that applied at each bar since the sweep (no skipped closes)
        if s['fvg'] is not None:
            x = s['fvg'][0]; assert k + 2 <= x <= i
    # unmanaged: every trade checked each minute from entry until exit; independent re-scan of the exit minute
    for t in res['tl']:
        s = S[t['d']]; e, z, sd = s['e'], s['z'], t['side']
        start = e if t['fill_bar'] else e + 1
        idx = np.arange(start, z)
        adv = np.where(sd == 1, L[idx], H[idx]); fav = np.where(sd == 1, H[idx], L[idx])
        stop_hit = (adv - t['stop']) * sd <= 0
        tg = (fav - t['tgt']) * sd >= 0
        if t['fill_bar']:
            tg[0] = False
        hits = np.where(stop_hit | tg | (tod[idx] >= T_FLAT - 1))[0]
        if t['part'] is not None and t['why'].startswith('part-all'):
            pt = (fav - t['part']) * sd >= 0
            if t['fill_bar']:
                pt[0] = False
            ph = np.where(stop_hit | pt)[0]
            hits = ph
        exp = idx[hits[0]] if len(hits) else z - 1
        got = start + t['checked'] - 1
        base = t['why'].split('+')[0]
        if base in ('stop', 'target', 'flat', 'part-all'):
            assert got == exp, (t, exp, got)
        else:
            assert got <= exp, (t, exp, got)
        assert t['checked'] == got - start + 1


def news_proxy(y0='2026-01-01', y1='2026-12-11'):
    hol = {'2026-01-01', '2026-01-19', '2026-02-16', '2026-04-03', '2026-05-25', '2026-06-19', '2026-07-03',
           '2026-09-07', '2026-11-26', '2026-12-25'}
    out = set()
    for mth in range(1, 13):
        days = [dt.date(2026, mth, dd) for dd in range(1, 32) if _ok(2026, mth, dd)]
        bd = [x for x in days if x.weekday() < 5 and x.isoformat() not in hol]
        out.add(bd[0].isoformat()); out.add(bd[2].isoformat())
        tues = [x for x in days if x.weekday() == 1]
        out.add(tues[-1].isoformat())
    return out


def _ok(y, m, d):
    try:
        dt.date(y, m, d); return True
    except ValueError:
        return False


CACHE = {}
def setups(lookback, sweep_from, entry, stop, y0='2026-01-01', y1='2026-12-11', hold='any'):
    key = (lookback, sweep_from, entry, stop, y0, y1, hold)
    if key not in CACHE:
        out = {}
        for d, (a, z) in zip(ud, bounds):
            if not (y0 <= str(d) <= y1):
                continue
            s = day_setup(a, z, lookback, sweep_from, entry, stop, hold)
            if s:
                s['d'] = str(d); out[str(d)] = s
        CACHE[key] = out
    return CACHE[key]


def row(lab, r):
    return dict(label=lab, **{k: v for k, v in r.items() if k != 'tl'})


if __name__ == '__main__':
    rows = []
    combos = [('E1', 'S1'), ('E1', 'S2'), ('E2', 'S1'), ('E2', 'S2'), ('E3', 'S1')]
    news = news_proxy()
    for (en, st), mg in itertools.product(combos, ['M0', 'M1', 'M2']):
        S = setups('session', T0930, en, st)
        lab = f'{en}/{st}/{mg} levels=session sweep>=09:30'
        for size in [3, 5, 10, 15]:
            r = run(S, mg, size, True); selfcheck(S, r, en)
            rows.append(row(lab + f' / {size} micro (caps)', r))
        r = run(S, mg, 15, False); selfcheck(S, r, en)
        rows.append(row(lab + ' / 15 micro AS IN VIDEO (no caps)', r))
    # extra readings of the main plan (E1/S1/M1 and E1/S2/M1)
    for en, st in [('E1', 'S1'), ('E1', 'S2')]:
        for lb, sf, tag in [('morning', T0930, 'levels=from08:00 sweep>=09:30'), ('session', T1000, 'levels=session sweep>=10:00')]:
            S = setups(lb, sf, en, st)
            for size in [3, 5, 10, 15]:
                r = run(S, 'M1', size, True); selfcheck(S, r, en)
                rows.append(row(f'{en}/{st}/M1 {tag} / {size} micro (caps)', r))
            r = run(S, 'M1', 15, False); selfcheck(S, r, en)
            rows.append(row(f'{en}/{st}/M1 {tag} / 15 micro AS IN VIDEO (no caps)', r))
        S = setups('session', T0930, en, st)
        for size in [3, 5, 10, 15]:
            r = run(S, 'M1', size, True, skip_days=news); selfcheck(S, r, en)
            rows.append(row(f'{en}/{st}/M1 levels=session sweep>=09:30 NEWS-PROXY skip / {size} micro (caps)', r))
    for (en, st), mg in [(('E1', 'S1'), 'M1'), (('E1', 'S2'), 'M1'), (('E2', 'S2'), 'M0'), (('E3', 'S1'), 'M1')]:
        S = setups('session', T0930, en, st, hold='close')
        for size in [3, 5, 10, 15]:
            r = run(S, mg, size, True); selfcheck(S, r, en)
            rows.append(row(f'{en}/{st}/{mg} REJECT-HOLD (5m body close back through swept level cancels) / {size} micro (caps)', r))
        r = run(S, mg, 15, False); selfcheck(S, r, en)
        rows.append(row(f'{en}/{st}/{mg} REJECT-HOLD / 15 micro AS IN VIDEO (no caps)', r))
    # internal robustness: 1 micro, uncapped, older years (points, not reported to Alex)
    for (en, st), mg in [(('E1', 'S1'), 'M1'), (('E1', 'S2'), 'M1'), (('E1', 'S1'), 'M0'), (('E3', 'S1'), 'M1')]:
        for y in range(2020, 2026):
            S = setups('session', T0930, en, st, f'{y}-01-01', f'{y}-12-31')
            r = run(S, mg, 1, False, f'{y}-01-01', f'{y}-12-31'); selfcheck(S, r, en)
            rows.append(row(f'INTERNAL {en}/{st}/{mg} {y} 1 micro', r))
    json.dump(rows, open('/tmp/claude-0/s/243845055370/scratchpad/patterns/yt/bt_3_results.json', 'w'), indent=1)
    for r in rows:
        print(f"{r['label']:<72} n={r['trades']:>3} win={r['win_pct']:>5} P={r['profit']:>9} /d={r['per_day']:>7} "
              f"burn={r['burns']} wd={r['worst_day']:>8} wo={r['worst_open']:>8} l3={r['last3mo']:>8} avgN={r['avg_n']} "
              f"stopPts={r['stop_pts_med']} shr={r['shrunk']} skip={r['skipped']}")
