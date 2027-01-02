"""Modern Scalping: 'I Scalped 1MINUTE VWAP + EMA 9/21 on Gold 100 Times' (youtube 6Os8adDzDU8) and the companion
'1-Minute or 5-Minute Scalping? I Tested Both EMA 9/21 + VWAP on Gold' (s3J6vs22hH8).

Indicators (on the trade timeframe, 1m or 5m built from 1m, clock aligned from 18:00 NY):
  EMA 9, EMA 21 of closes (continuous chart, talib), session VWAP of typical price x Dukascopy tick volume,
  reset at the 18:00 NY session open. ATR14 only for the 'tangled' and 'near VWAP' tolerances.
Variants (all longs; shorts are the exact mirror):
  A 'pullback' (main video): EMA9 > EMA21 and close > VWAP. Pullback = within the last K=5 bars some low touched
    EMA9 (top of the 9/21 band) while every close in those bars stayed above VWAP. Confirmation candle = the bar just
    closed: close > open and close > EMA9. Buy stop at its high + 0.1. Stop = lowest low of the pullback bars - 0.1.
  B 'reclaim' (variant in the video): a candle closes above VWAP (previous close at/below), every close since stays
    above VWAP, at most 30 bars ago; EMA9 > EMA21; within the last K bars after the reclaim a low came within
    0.25 x ATR of VWAP (pullback toward VWAP and holds); confirmation candle as above; buy stop at its high + 0.1;
    stop below the pullback low.
  C 'fib' (companion): EMA9 > EMA21, close > VWAP; impulse = swing high (highest high of the prior 30 bars) from the
    lowest low of the 60 bars before it; the pullback low since the swing high retraced 38.2%..61.8% of the impulse
    and was made before the confirmation bar (reaction); confirmation = bullish candle that closes above the previous
    bar's high (reclaims short-term structure). Buy stop at its high + 0.1, stop below the pullback low.
Filters (both, always on, as he says): sideways around VWAP = close crossed VWAP >= 3 times in the last 20 bars;
  EMAs tangled = EMA9/EMA21 crossed in the last 10 bars or |EMA9-EMA21| < 0.1 x ATR14.
Order: placed when the confirmation candle closes, valid 3 bars of the trade timeframe, cancelled if price trades
  through the stop first. One position at a time; a new signal must come from a candle that closed after the last exit.
Target: fixed R multiple, readings 1.0 and 1.5 ('1 to 1.5'). Window: no session given -> 'all' (entries 18:00..16:50,
  flat 16:55) and an extra reading 'ny' (confirmation candle closing 08:00..12:00 NY).
Fill: buy stop fills at max(stop price, bar open). Fill bar: stop counted if touched, target not (worst case).
  Later 1m bars: stop checked before target. Every open trade is checked every 1m bar until it closes.
Costs 0.71 pt / micro round trip, $10 / pt / micro.
Alex caps: n = min(size, 15, floor(min(500, 500 + day closed P&L) / ((stop dist + 0.71) x 10)));
  n = 0 -> that trade impossible (skipped). No new trade once the day is down $450 closed. Hard exit when the day is
  down $500 closed+open or equity reaches the floor (worst 1m mark). Lucid 50K EOD trailing $2,000 (floor = max EOD
  balance - 2000, stops at start + 100); balance at/under floor -> burn, reset to 50K, continue.
'As in video (no caps)': fixed 15 micro, no day cap, no shrink; only the account floor counts burns.
"""
import sys, json
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import numpy as np
import talib
import bars
from numpy.lib.stride_tricks import sliding_window_view as swv

PT, COST, TICK, START = 10.0, 0.71, 0.1, 50000.0
K, VALID, CHOP_N, CHOP_M, TANG_N = 5, 3, 3, 20, 10
OUT = '/tmp/claude-0/s/243845055370/scratchpad/patterns/yt/bt_5_results.json'
D0 = '2024-12-20'                                   # internal warm-up + 2025 robustness year

B = bars.load('gold', '1m')
m = B.between(D0, '2026-12-11')
B = B.sel(m)
tod1 = (((B.hour.astype(int) - 18) % 24) * 60 + B.minute.astype(int))   # minutes since 18:00 NY at bar open
O1, H1, L1, C1 = B.o, B.h, B.l, B.c
DATE1 = np.array([str(x) for x in B.ny_date])
T_FLAT, T_LASTFILL = 1375, 1370                    # 16:55 flat, 16:50 last fill
NY_W = (840, 1080)                                 # 08:00 .. 12:00 (confirmation candle close time)


def build_tf(tf):
    """Returns dict of TF arrays + last1m index of each TF bar (decision time = close of that 1m bar)."""
    if tf == 1:
        last = np.arange(len(B)); first = last.copy()
        o, h, l, c, v = O1, H1, L1, C1, B.v
        endt = tod1 + 1
    else:
        key = B.day.astype(np.int64) * 10000 + tod1 // tf
        chg = np.r_[True, key[1:] != key[:-1]]
        first = np.where(chg)[0]; last = np.r_[first[1:] - 1, len(B) - 1]
        o = O1[first]; c = C1[last]
        h = np.maximum.reduceat(H1, first); l = np.minimum.reduceat(L1, first)
        v = np.add.reduceat(B.v, first)
        endt = (tod1[first] // tf) * tf + tf
    day = B.day[first]
    sess_start = np.r_[True, day[1:] != day[:-1]]
    sidx = np.zeros(len(o), np.int64)                 # bar number inside the session
    run = 0
    for i in range(len(o)):
        run = 0 if sess_start[i] else run + 1
        sidx[i] = run
    tp = (h + l + c) / 3.0
    pv = tp * v
    # session-reset cumulative sums
    g = np.cumsum(sess_start) - 1
    cpv = np.cumsum(pv); cv = np.cumsum(v)
    st = np.where(sess_start)[0]
    base_pv = np.r_[0, cpv[st[1:] - 1]] if len(st) > 1 else np.array([0.0])
    base_v = np.r_[0, cv[st[1:] - 1]] if len(st) > 1 else np.array([0.0])
    vw = (cpv - base_pv[g]) / np.maximum(cv - base_v[g], 1e-12)
    e9 = talib.EMA(c, 9); e21 = talib.EMA(c, 21)
    atr = talib.ATR(h, l, c, 14)
    return dict(tf=tf, o=o, h=h, l=l, c=c, v=v, vw=vw, e9=e9, e21=e21, atr=atr, last=last, first=first,
                endt=endt, sidx=sidx, day=day)


def roll(x, n, fn):
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        out[n - 1:] = fn(swv(x, n), axis=1)
    return out


def signals(T, var):
    """List of (sig_1m_idx, side, entry, stop) from CLOSED trade-timeframe candles only."""
    o, h, l, c, vw, e9, e21, atr, sidx = T['o'], T['h'], T['l'], T['c'], T['vw'], T['e9'], T['e21'], T['atr'], T['sidx']
    n = len(c)
    side_vw = np.sign(c - vw)
    xvw = np.r_[0, (side_vw[1:] != side_vw[:-1]).astype(float)]
    chop = roll(xvw, CHOP_M, np.sum) >= CHOP_N
    de = np.sign(e9 - e21)
    xe = np.r_[0, (de[1:] != de[:-1]).astype(float)]
    tangled = (roll(xe, TANG_N, np.sum) > 0) | (np.abs(e9 - e21) < 0.1 * atr)
    ok = (sidx >= CHOP_M) & ~chop & ~tangled & np.isfinite(e21) & np.isfinite(atr)
    out = []
    for sd in (1, -1):
        if sd == 1:
            trend = (e9 > e21) & (c > vw)
            conf = (c > o) & (c > e9)
            ext_l, ext_h = l, h
        else:
            trend = (e9 < e21) & (c < vw)
            conf = (c < o) & (c < e9)
            ext_l, ext_h = -h, -l          # mirror: work in negated prices
        # negated arrays so the long code serves both sides
        L_, H_, C_, VW, E9 = ext_l, ext_h, sd * c, sd * vw, sd * e9
        if var == 'A':
            touch = (L_ <= E9).astype(float)
            above = (C_ > VW).astype(float)
            anyt = roll(touch, K, np.max) > 0
            alla = roll(above, K, np.min) > 0
            pl = roll(L_, K, np.min)
            s = trend & conf & anyt & alla & ok & (sidx >= K)
            for i in np.where(s)[0]:
                out.append((i, sd, sd * (H_[i] + TICK), sd * (pl[i] - TICK)))
        elif var == 'B':
            above = C_ > VW
            runlen = np.zeros(n, np.int64); r = 0
            for i in range(n):
                r = r + 1 if (above[i] and sidx[i] > 0) else (1 if above[i] else 0)
                runlen[i] = r
            cand = np.where(trend & conf & ok & (runlen >= 2) & (runlen <= 30))[0]
            for i in cand:
                k0 = i - runlen[i] + 1                         # reclaim candle
                if k0 < 1 or sidx[k0] == 0 or not (C_[k0 - 1] <= VW[k0 - 1]):
                    continue
                a = max(k0 + 1, i - K + 1)
                near = np.any(L_[a:i + 1] <= VW[a:i + 1] + 0.25 * atr[a:i + 1])
                if not near:
                    continue
                pl = L_[a:i + 1].min()
                out.append((i, sd, sd * (H_[i] + TICK), sd * (pl - TICK)))
        elif var == 'C':
            prevH = np.r_[np.nan, H_[:-1]]
            cand = np.where(trend & ok & (C_ > sd * o) & (C_ > prevH) & (sidx >= 90))[0]
            for i in cand:
                j = i - 30 + int(np.argmax(H_[i - 30:i]))      # swing high in the prior 30 bars
                if j >= i - 1:
                    continue                                    # need a pullback after the high
                lo = L_[j - 60:j + 1].min()
                seg = L_[j + 1:i + 1]
                kpl = int(np.argmin(seg)); pl = seg[kpl]
                if j + 1 + kpl >= i:
                    continue                                    # pullback low made before the confirmation bar
                imp = H_[j] - lo
                if imp <= 0:
                    continue
                rt = (H_[j] - pl) / imp
                if not (0.382 <= rt <= 0.618):
                    continue
                out.append((i, sd, sd * (H_[i] + TICK), sd * (pl - TICK)))
    res = []
    last, endt = T['last'], T['endt']
    for (i, sd, ent, stp) in out:
        if (ent - stp) * sd <= 0:
            continue
        exp_bar = min(i + VALID, n - 1)
        exp1 = int(T['last'][exp_bar])                         # pending order lives through VALID more TF bars
        if T['day'][exp_bar] != T['day'][i]:
            exp1 = int(np.where(B.day == T['day'][i])[0][-1])
        res.append(dict(s=int(last[i]), tb=int(i), side=int(sd), entry=float(ent), stop=float(stp),
                        exp=exp1, endt=int(endt[i])))
    res.sort(key=lambda x: (x['s'], -x['side']))
    return res


DAYS = sorted(set(DATE1))
DAY_RANGE = {}
for d in DAYS:
    ix = np.where(DATE1 == d)[0]
    DAY_RANGE[d] = (int(ix[0]), int(ix[-1]) + 1)


def run(sigs, R, window, size, caps, y0='2026-01-01', y1='2026-12-11'):
    bal, hi, floor = START, START, START - 2000
    burns, trades, shrunk, skipped, capstop = 0, [], 0, 0, 0
    daypnl, worst_open = {}, 0.0
    bysday = {}
    for s in sigs:
        bysday.setdefault(DATE1[s['s']], []).append(s)
    for d in [x for x in DAYS if y0 <= x <= y1]:
        a, z = DAY_RANGE[d]
        day = 0.0
        busy_until = -1
        for s in bysday.get(d, []):
            if s['s'] <= busy_until:
                continue
            if window == 'ny' and not (NY_W[0] <= s['endt'] <= NY_W[1]):
                continue
            if caps and day <= -450:
                capstop += 1; break
            side, ent, sp = s['side'], s['entry'], s['stop']
            tp = ent + R * (ent - sp)
            # pending order
            f, fp = None, None
            for i in range(s['s'] + 1, min(s['exp'], z - 1) + 1):
                if tod1[i] >= T_LASTFILL:
                    break
                if ((L1[i] <= sp) if side == 1 else (H1[i] >= sp)) and not (
                        (H1[i] >= ent) if side == 1 else (L1[i] <= ent)):
                    break                                       # stop traded first -> setup invalid
                if (O1[i] - ent) * side >= 0:
                    f, fp = i, O1[i]; break
                if (H1[i] >= ent) if side == 1 else (L1[i] <= ent):
                    f, fp = i, ent; break
            if f is None:
                continue
            dist = (fp - sp) * side
            if dist <= 0:
                busy_until = f; continue
            n = size
            if caps:
                room0 = min(500.0, 500.0 + day)            # the floor is not a sizing rule: hitting it = burn
                n = min(size, 15, int(room0 // ((dist + COST) * PT)))
                if n < size: shrunk += 1
                if n <= 0:
                    skipped += 1; busy_until = f; continue
            exitp, why, wo, checked = None, None, 0.0, 0
            for i in range(f, z):
                checked += 1
                worst = L1[i] if side == 1 else H1[i]
                room = min(500.0 + day, bal - floor) if caps else (bal - floor)
                lim = fp - side * (room / (n * PT) - COST)
                po = fp if i == f else O1[i]
                cand = []
                if (po - sp) * side <= 0: cand.append((po, 'stop'))
                elif (worst - sp) * side <= 0: cand.append((sp, 'stop'))
                if (po - lim) * side <= 0: cand.append((po, 'limit'))
                elif (worst - lim) * side <= 0: cand.append((lim, 'limit'))
                if cand:
                    exitp, why = max(cand, key=lambda x: x[0] * side)
                    wo = min(wo, (exitp - fp) * side * n * PT)
                    break
                wo = min(wo, (worst - fp) * side * n * PT)
                best = H1[i] if side == 1 else L1[i]
                if i > f and (best - tp) * side >= 0:
                    exitp, why = tp, 'target'; break
                if tod1[i] >= T_FLAT - 1:
                    exitp, why = C1[i], 'flat'; break
            if exitp is None:
                exitp, why = C1[z - 1], 'eod'; i = z - 1
            pnl = (exitp - fp) * side * n * PT - COST * n * PT
            worst_open = min(worst_open, wo - COST * n * PT)
            bal += pnl; day += pnl
            busy_until = i
            burned = bal <= floor + 1e-6
            trades.append(dict(d=d, side=side, n=n, entry=float(fp), stop=sp, tp=tp, exit=float(exitp),
                               why=why + ('+BURN' if burned else ''), pnl=round(pnl, 2), f=f, x=i,
                               checked=checked, dist=round(dist, 2), s=s['s']))
            if burned:
                burns += 1; break
        daypnl[d] = day
        if bal <= floor + 1e-6:
            bal, hi, floor = START, START, START - 2000
            continue
        hi = max(hi, bal)
        floor = min(hi - 2000, START + 100)
    pn = np.array([t['pnl'] for t in trades]) if trades else np.zeros(0)
    nd = len(daypnl)
    whys = {}
    for t in trades:
        k = t['why'].split('+')[0]; whys[k] = whys.get(k, 0) + 1
    return dict(trades=len(trades), win_pct=round(100 * (pn > 0).mean(), 1) if len(pn) else 0.0,
                profit=round(float(pn.sum()), 2), per_day=round(float(pn.sum()) / max(nd, 1), 2), days=nd,
                burns=burns, worst_day=round(min(daypnl.values()) if daypnl else 0, 2),
                worst_open=round(worst_open, 2),
                last3mo=round(sum(v for k, v in daypnl.items() if k >= '2026-09-11'), 2),
                shrunk=shrunk, impossible=skipped, daycap_days=capstop,
                avg_n=round(float(np.mean([t['n'] for t in trades])), 2) if trades else 0,
                avg_stop_pts=round(float(np.mean([t['dist'] for t in trades])), 2) if trades else 0,
                exits=whys, tl=trades)


def selfcheck(T, sigs, res):
    # 1) signal uses only closed candles: decision 1m bar is the last 1m bar of the confirmation candle, fill later
    for t in res['tl']:
        assert t['f'] > t['s'], t
    for s in sigs:
        assert T['last'][s['tb']] == s['s']
        if T['tf'] > 1 and s['s'] + 1 < len(B) and B.day[s['s'] + 1] == B.day[s['s']]:
            assert tod1[s['s'] + 1] // T['tf'] != tod1[s['s']] // T['tf']      # candle complete at decision
    # 2) every open trade checked each minute until the first stop/target/flat minute
    for t in res['tl']:
        f, sd = t['f'], t['side']
        a, z = DAY_RANGE[t['d']]
        idx = np.arange(f, z)
        adv = np.where(sd == 1, L1[idx], H1[idx]); fav = np.where(sd == 1, H1[idx], L1[idx])
        hit = ((adv - t['stop']) * sd <= 0) | (((fav - t['tp']) * sd >= 0) & (idx > f)) | (tod1[idx] >= T_FLAT - 1)
        hits = np.where(hit)[0]
        exp = idx[hits[0]] if len(hits) else z - 1
        got = f + t['checked'] - 1
        k = t['why'].split('+')[0]
        assert got == t['x'], t
        if k in ('stop', 'target', 'flat'):
            assert got == exp, (t, exp)
        else:
            assert got <= exp, (t, exp)
    # 3) one position at a time
    tl = res['tl']
    for p, q in zip(tl, tl[1:]):
        assert q['s'] > p['x'], (p, q)


def lookahead_test(tf, var):
    """Recompute indicators + signals on data cut at a point; signals before the cut must be identical."""
    global B, O1, H1, L1, C1, tod1, DATE1
    T = build_tf(tf); full = signals(T, var)
    cut = int(len(B) * 0.97)
    save = (B, O1, H1, L1, C1, tod1, DATE1)
    B = B.sel(np.arange(cut)); O1, H1, L1, C1 = B.o, B.h, B.l, B.c
    tod1 = save[5][:cut]; DATE1 = save[6][:cut]
    T2 = build_tf(tf); part = signals(T2, var)
    B, O1, H1, L1, C1, tod1, DATE1 = save
    lim = cut - 1 - VALID * tf - 2
    a = [(s['s'], s['side'], round(s['entry'], 4), round(s['stop'], 4)) for s in full if s['s'] < lim]
    b = [(s['s'], s['side'], round(s['entry'], 4), round(s['stop'], 4)) for s in part if s['s'] < lim]
    assert a == b, (tf, var, len(a), len(b))
    return len(a)


if __name__ == '__main__':
    rows, keep, nsig = [], {}, {}
    for tf in (1, 5):
        T = build_tf(tf)
        for var in ('A', 'B', 'C'):
            S = signals(T, var)
            nsig[f'{tf}m {var}'] = sum(1 for s in S if DATE1[s['s']] >= '2026-01-01')
            for window in ('all', 'ny'):
                for R in (1.0, 1.5):
                    lab = f'{tf}m {var} R{R} {window}'
                    for size in (3, 5, 10, 15):
                        r = run(S, R, window, size, True); selfcheck(T, S, r)
                        rows.append(dict(label=lab + f' {size}mic caps', size=size, **{k: v for k, v in r.items() if k != 'tl'}))
                    r = run(S, R, window, 15, False); selfcheck(T, S, r)
                    rows.append(dict(label=lab + ' 15mic AS IN VIDEO (no caps)', size=15, **{k: v for k, v in r.items() if k != 'tl'}))
                    keep[lab] = r['tl'][:400]
                    ri = run(S, R, window, 1, False, '2025-01-01', '2025-12-31')
                    rows.append(dict(label='INTERNAL 2025 ' + lab + ' 1mic', size=1, **{k: v for k, v in ri.items() if k != 'tl'}))
    la = {f'{tf}m{v}': lookahead_test(tf, v) for tf in (1, 5) for v in ('A', 'B', 'C')}
    json.dump(dict(rows=rows, nsig2026=nsig, lookahead_ok=la, trades_nocap=keep), open(OUT, 'w'), indent=1, default=str)
    print('signals 2026', nsig)
    print('lookahead test passed, signals compared:', la)
    for r in rows:
        print(f"{r['label']:<44} n={r['trades']:>5} win={r['win_pct']:>5} P={r['profit']:>10} /d={r['per_day']:>8} "
              f"burn={r['burns']:>2} wd={r['worst_day']:>8} wo={r['worst_open']:>8} l3={r['last3mo']:>9} avgN={r['avg_n']} "
              f"stp={r['avg_stop_pts']} shr={r['shrunk']} imp={r['impossible']} cap={r['daycap_days']} ex={r['exits']}")
