"""Trap To Trend: Asia box sweep-and-reverse at the London open (https://www.youtube.com/watch?v=SSmTU2OBZtI).

Rules as he says them, coded literally (all times New York):
  Box      = highest wick / lowest wick of the 12 fifteen-minute candles 20:00..22:45 (1m bars 20:00..22:59).
  Grade    = compare tonight's box width with the last five sessions' boxes.
             'x1.5' (base): skip when width > 1.5 x mean of the last 5  (his gold night: 48 vs 24-39 -> 1.52x, "be cautious")
             'max5'       : skip when width > the widest of the last 5
             'none'       : no grading
  Cancel   = 23:00..02:00: "price may close outside the box and remain outside ... canceled".
             'remain' (base): the last 15m close before 02:00 (the 01:45 candle) is outside the box -> cancel
             'any'          : any 15m close outside the box in 23:00..02:00 -> cancel
  Trigger  = London window 02:00..05:00. Price pushes beyond one edge (a wick above box high / below box low
             since 02:00), then a 15m candle CLOSES back inside the box -> enter at that close, toward the far side.
             'wick' (base): the candle that pushed out may itself be the trigger if it closes back inside
             'close'      : a 15m candle must first CLOSE outside, then a later 15m close back inside
             Never on the push itself before a candle has closed (only 15m closes are used).
             If both edges were swept before a close back inside: skip the day (messy).
  Stop     = sweep extreme (highest high / lowest low since 02:00 up to the trigger close) + one tick (0.1).
  Target   = 'far'   (base): the far side of the Asia box
             'round'       : the next $10 round number at or beyond the far side ("the next logical level")
  R:R      = only if (target - entry)/(entry - stop) >= MINRR; base 2.0 (his 2.7 taken, 1.2 "too close"), also 1.5.
             First trigger of the day decides; if it fails R:R the day is done (no second look).
  One trade a day. Managed on every 1m bar after the entry bar until stop / target / 16:55 flat.
  Worst case inside a bar (stop before target); a gap through the stop fills at the bar open.
Costs 0.71 pt per micro round trip, $10/pt/micro.
Alex caps: size = min(N, 15, floor(500 / ((stop_dist + 0.71) * 10))), 0 -> trade skipped (impossible);
day loss cap $500 closed+open (hard exit at -$500 at the worst mark of the minute); Lucid 50K EOD trailing $2,000
(floor = max EOD balance - 2000, stops trailing at start+100), breach checked every minute -> burn, reset, continue.
'As in video (no caps)': 15 micro fixed, no day cap, no size shrink (only the account floor counts burns).
"""
import sys, json, itertools
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import numpy as np
import bars

PT, COST, TICK = 10.0, 0.71, 0.1
START = 50000.0
OUT = '/tmp/claude-0/s/243845055370/scratchpad/patterns/yt/bt_2_results.json'

b1 = bars.load('gold', '1m')
tod = (((b1.hour.astype(int) - 18) % 24) * 60 + b1.minute.astype(int))   # minutes since 18:00 NY
dates = b1.ny_date
ud, first = np.unique(dates, return_index=True)
bounds = list(zip(first, list(first[1:]) + [len(b1)]))
O, H, L, C = b1.o, b1.h, b1.l, b1.c

T_BOX0, T_BOX1 = 120, 300      # 20:00 .. 23:00
T_PRE1 = 480                   # 02:00
T_LON1 = 660                   # 05:00
T_FLAT = 1375                  # 16:55


def c15(a, z, t0, t1):
    """15m candles (clock aligned from 18:00) from the 1m bars of day [a,z) with tod in [t0,t1).
    Returns list of (last_1m_index, open, high, low, close, first_1m_index)."""
    tt = tod[a:z]
    idx = np.where((tt >= t0) & (tt < t1))[0]
    out = []
    if not len(idx):
        return out
    g = tt[idx] // 15
    for k in np.unique(g):
        ix = a + idx[g == k]
        out.append((int(ix[-1]), O[ix[0]], H[ix].max(), L[ix].min(), C[ix[-1]], int(ix[0])))
    return out


# ---------- per-day raw box data (computed once)
DAY = {}
widths = []
for d, (a, z) in zip(ud, bounds):
    tt = tod[a:z]
    bx = np.where((tt >= T_BOX0) & (tt < T_BOX1))[0]
    if len(bx) < 150:                      # need a real 3-hour box (>= 150 of 180 minutes)
        continue
    bh, bl = float(H[a + bx].max()), float(L[a + bx].min())
    prev = widths[-5:]
    DAY[str(d)] = dict(a=int(a), z=int(z), bh=bh, bl=bl, w=bh - bl, prev=list(prev),
                       box_last=int(a + bx[-1]))
    widths.append(bh - bl)


def find_setups(grade, cancel, trig, tgt, minrr):
    out, why = {}, {}
    for d, D in DAY.items():
        a, z, bh, bl, w, prev = D['a'], D['z'], D['bh'], D['bl'], D['w'], D['prev']
        if grade != 'none':
            if len(prev) < 5:
                why[d] = 'noprev'; continue
            if grade == 'x1.5' and w > 1.5 * np.mean(prev): why[d] = 'wide'; continue
            if grade == 'max5' and w > max(prev): why[d] = 'wide'; continue
        pre = c15(a, z, T_BOX1, T_PRE1)
        outside = [(c > bh or c < bl) for (_, _, _, _, c, _) in pre]
        if cancel == 'remain' and pre and outside[-1]: why[d] = 'cancel'; continue
        if cancel == 'any' and any(outside): why[d] = 'cancel'; continue
        lon = c15(a, z, T_PRE1, T_LON1)
        if not lon:
            why[d] = 'nolondon'; continue
        up = dn = False; cup = cdn = False
        swh, swl = -1e18, 1e18
        setup = None
        for (e, o, h, l, c, e0) in lon:
            swh, swl = max(swh, h), min(swl, l)
            if h > bh: up = True
            if l < bl: dn = True
            inside = bl < c < bh
            if trig == 'close':
                if c > bh: cup = True
                if c < bl: cdn = True
                su, sd = cup, cdn
            else:
                su, sd = up, dn
            if not inside or not (su or sd):
                continue
            if su and sd:
                why[d] = 'both'; break
            side = -1 if su else 1
            ent = float(c)
            sp = swh + TICK if side == -1 else swl - TICK
            if side == -1:
                tp = bl if tgt == 'far' else np.floor(bl / 10.0) * 10.0
            else:
                tp = bh if tgt == 'far' else np.ceil(bh / 10.0) * 10.0
            risk, rew = (ent - sp) * side, (tp - ent) * side
            if risk <= 0 or rew <= 0 or rew / risk < minrr:
                why[d] = 'rr'; break
            setup = dict(d=d, e=int(e), z=z, side=side, entry=ent, stop=float(sp), tp=float(tp),
                         bh=bh, bl=bl, rr=rew / risk, trig_tod=int(tod[e]), sweep=float(swh if side == -1 else swl))
            break
        if setup:
            out[d] = setup
        elif d not in why:
            why[d] = 'notrigger'
    return out, why


def run(setups, size, caps, y0='2026-01-01', y1='2026-12-11'):
    bal, hi, floor = START, START, START - 2000
    burns, trades, shrunk, skipped = 0, [], 0, 0
    daypnl = {}
    worst_open = 0.0
    impossible = 0
    for d in [str(x) for x in ud if y0 <= str(x) <= y1]:
        s = setups.get(d)
        day = 0.0
        if s:
            side, ent, e, z, sp, tp = s['side'], s['entry'], s['e'], s['z'], s['stop'], s['tp']
            dist = (ent - sp) * side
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
                room = min(500.0, bal - floor) if caps else (bal - floor)
                lim_price = ent - side * (room / (n * PT) - COST)
                cand = []
                if (O[i] - sp) * side <= 0: cand.append((O[i], 'stop'))
                elif (worst - sp) * side <= 0: cand.append((sp, 'stop'))
                if (O[i] - lim_price) * side <= 0: cand.append((O[i], 'limit'))
                elif (worst - lim_price) * side <= 0: cand.append((lim_price, 'limit'))
                if cand:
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
            worst_open = min(worst_open, wo - COST * n * PT)
            bal += pnl; day += pnl
            if bal <= floor + 1e-6:
                burns += 1; why += '+BURN'
            trades.append(dict(d=d, side=side, n=n, entry=ent, stop=sp, tp=tp, exit=float(exitp),
                               why=why, pnl=round(pnl, 2), checked=checked, e=e, rr=round(s['rr'], 2),
                               dist=round(dist, 2)))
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
                skipped_too_wide_for_cap=skipped,
                avg_n=round(np.mean([t['n'] for t in trades]), 2) if trades else 0,
                exits=whys, tl=trades)


def selfcheck(setups, res):
    for s in setups.values():
        D = DAY[s['d']]; a, e = D['a'], s['e']
        # lookahead: box fully closed before anything after it; trigger = close of a finished 15m candle in London
        assert D['box_last'] < e
        assert T_PRE1 <= s['trig_tod'] < T_LON1, s
        assert (s['trig_tod'] + 1) % 15 == 0 or tod[e + 1] // 15 != tod[e] // 15, s   # last 1m of its 15m candle
        lw = (tod[a:e + 1] >= T_PRE1)
        seg_h, seg_l = H[a:e + 1][lw], L[a:e + 1][lw]
        if s['side'] == -1:
            assert abs(seg_h.max() - s['sweep']) < 1e-9 and seg_h.max() > s['bh']
        else:
            assert abs(seg_l.min() - s['sweep']) < 1e-9 and seg_l.min() < s['bl']
        assert s['bl'] < C[e] < s['bh'] and C[e] == s['entry']
    for t in res['tl']:
        s = setups[t['d']]; e, z = s['e'], s['z']
        sd = t['side']; idx = np.arange(e + 1, z)
        adv = np.where(sd == 1, L[idx], H[idx]); fav = np.where(sd == 1, H[idx], L[idx])
        hits = np.where(((adv - t['stop']) * sd <= 0) | ((fav - t['tp']) * sd >= 0) | (tod[idx] >= T_FLAT - 1))[0]
        exp = idx[hits[0]] if len(hits) else z - 1
        got = e + t['checked']
        k = t['why'].split('+')[0]
        if k in ('stop', 'target', 'flat'):
            assert got == exp, (t, exp)          # exit on the first minute stop/target/flat touched
        else:
            assert got <= exp, (t, exp)          # cap/floor exit can only come earlier
        assert t['checked'] >= 1


if __name__ == '__main__':
    BASE = dict(grade='x1.5', cancel='remain', trig='wick', tgt='far', minrr=2.0)
    variants = [('BASE literal', BASE)]
    for k, vals in [('grade', ['none', 'max5']), ('cancel', ['any']), ('trig', ['close']),
                    ('tgt', ['round']), ('minrr', [1.5])]:
        for v in vals:
            p = dict(BASE); p[k] = v
            variants.append((f'{k}={v}', p))
    rows, funnel = [], {}
    for name, p in variants:
        S, W = find_setups(**p)
        lab = f"{name} [grade {p['grade']}, cancel {p['cancel']}, trig {p['trig']}, tgt {p['tgt']}, RR>={p['minrr']}]"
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
        if name == 'BASE literal':
            base_trades = r['tl']
        for y in range(2020, 2026):
            ri = run(S, 1, False, f'{y}-01-01', f'{y}-12-31')
            rows.append(dict(label='INTERNAL ' + lab + f' / {y} 1 micro', size=1, **{k: v for k, v in ri.items() if k != 'tl'}))
    json.dump(dict(rows=rows, funnel=funnel, base_trades_2026_nocap=base_trades), open(OUT, 'w'), indent=1, default=str)
    for k, v in funnel.items():
        print('FUNNEL 2026', k, v)
    for r in rows:
        print(f"{r['label']:<112} n={r['trades']:>3} win={r['win_pct']:>5} P={r['profit']:>9} /d={r['per_day']:>7} "
              f"burn={r['burns']} wd={r['worst_day']:>8} wo={r['worst_open']:>8} l3={r['last3mo']:>8} avgN={r['avg_n']} "
              f"shr={r['shrunk']} imp={r['skipped_too_wide_for_cap']} ex={r['exits']}")
