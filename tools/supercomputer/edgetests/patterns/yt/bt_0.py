"""QuantCrawler 'Asia gold opening range' (video jHEXI0JQtn0), coded as said in the video.

Rules (all New York time):
  range  = first 30m candle of the session, 18:00-18:30, high to low (wicks)
  signal = first 5m candle (built from 1m) closing ABOVE range high -> long, BELOW range low -> short,
           entry at that 5m close; signals only from 5m bars that close after 18:30 and before 01:00
  stop   = range midpoint
  target = reading A: 2.2 R (R = |entry - midpoint|)      reading B: 2.2 x range height from entry
  exit   = target, stop, or flat at 01:00 (close of the 00:59 1m bar)
  skip Sunday-evening sessions (trading date Monday); one trade per session; no scale out
Management: from the first 1m bar after entry, every minute: gap beyond stop -> fill at open;
  stop touched -> fill at stop; target touched -> fill at target; both in one minute -> stop (worst case).
Costs: 0.71 pt per micro round trip (=$7.10).
Account (Alex): size so (stop_dist + cost) * n * $10 <= $500 (shrink n, skip if 0), hard flatten at -$500
  open, max 15 micro, Lucid 50K EOD trailing DD $2,000 (floor locks at start+$100), equity marked 17:00 NY,
  breach checked on intraday worst equity; burn -> reset and continue.
Report window: trading dates 2026-01-01 .. 2026-12-11. Older years only as 'internal'.
"""
import sys, json
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import numpy as np
import bars

PV = 10.0          # $ per point per micro
COST = 0.71        # points per micro round trip
DAYCAP = 500.0

b = bars.load('gold', '1m')
T, O, H, L, C = b.t, b.o, b.h, b.l, b.c
MS = ((b.hour.astype(int) * 60 + b.minute.astype(int)) - 1080) % 1440   # minutes since 18:00
D = b.ny_date
WD = b.weekday
day_start = np.flatnonzero(np.r_[True, D[1:] != D[:-1]])
day_end = np.r_[day_start[1:], len(D)]
RANGE_END, FLAT = 30, 7 * 60          # 18:30 and 01:00 in session minutes


def signal(s, e):
    """Return the setup for one session or None. Uses only bars finished before the entry time."""
    ms = MS[s:e]
    rr = np.flatnonzero(ms < RANGE_END)
    if len(rr) < 20 or ms[rr[0]] > 2:         # range candle missing / badly gapped -> no trade
        return None
    rh, rl = H[s + rr].max(), L[s + rr].min()
    if rh <= rl:
        return None
    # 5m candles from 1m, between 18:30 and 01:00
    k = np.flatnonzero((ms >= RANGE_END) & (ms < FLAT))
    if not len(k):
        return None
    g = ms[k] // 5
    starts = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
    ends = np.r_[starts[1:], len(g)]
    for a, z in zip(starts, ends):
        last = s + k[z - 1]                    # last 1m bar of this 5m candle
        bar_close_min = (g[a] + 1) * 5         # nominal 5m close time (session minutes)
        if bar_close_min >= FLAT:
            break
        # the 5m candle is complete only once its last minute has closed; if the data is missing
        # the last minutes we still only act at the 5m close time, on the last price known then
        cl = C[last]
        d = 1 if cl > rh else (-1 if cl < rl else 0)
        if d:
            return dict(rh=rh, rl=rl, mid=(rh + rl) / 2, d=d, px=cl, sig_close_min=bar_close_min,
                        last_idx=last, range_last_idx=s + rr[-1])
    return None


def manage(st, s, e, tp_mode, n, capped):
    d, px, mid = st['d'], st['px'], st['mid']
    R = abs(px - mid)
    tgt = px + d * (2.2 * R if tp_mode == 'A' else 2.2 * (st['rh'] - st['rl']))
    hard = None
    if capped:   # flatten if open loss incl. cost reaches $500 (only matters on gaps)
        hard = px - d * (DAYCAP / (PV * n) - COST)
    mae = 0.0
    j0 = st['last_idx'] + 1
    checked = 0
    for j in range(j0, e):
        if MS[j] < st['sig_close_min']:
            continue                           # 1m bars inside the signal candle are already past
        if MS[j] >= FLAT:                      # flat at 01:00: last close before 01:00
            jj = j - 1
            return dict(exit=C[jj], why='time', mae=mae, j_exit=jj, checked=checked, tgt=tgt)
        checked += 1
        o, h, l = O[j], H[j], L[j]
        stops = [mid] + ([hard] if hard is not None else [])
        stp = max(stops) if d == 1 else min(stops)
        adverse = (px - l) if d == 1 else (h - px)
        if d == 1:
            if o <= stp:
                mae = max(mae, px - o)
                return dict(exit=o, why='stop_gap', mae=mae, j_exit=j, checked=checked, tgt=tgt)
            if l <= stp:
                mae = max(mae, px - stp)
                return dict(exit=stp, why='stop' if stp == mid else 'cap', mae=mae, j_exit=j, checked=checked, tgt=tgt)
            mae = max(mae, adverse)
            if h >= tgt:
                return dict(exit=tgt, why='tp', mae=mae, j_exit=j, checked=checked, tgt=tgt)
        else:
            if o >= stp:
                mae = max(mae, o - px)
                return dict(exit=o, why='stop_gap', mae=mae, j_exit=j, checked=checked, tgt=tgt)
            if h >= stp:
                mae = max(mae, stp - px)
                return dict(exit=stp, why='stop' if stp == mid else 'cap', mae=mae, j_exit=j, checked=checked, tgt=tgt)
            mae = max(mae, adverse)
            if l <= tgt:
                return dict(exit=tgt, why='tp', mae=mae, j_exit=j, checked=checked, tgt=tgt)
    # session data ended before 01:00 (holiday / short session): out at last known price
    jj = e - 1
    return dict(exit=C[jj], why='data_end', mae=mae, j_exit=jj, checked=checked, tgt=tgt)


def run(tp_mode, size, capped, date_from, date_to, skip_sunday=True):
    trades, days = [], []
    for s, e in zip(day_start, day_end):
        dd = D[s]
        if dd < np.datetime64(date_from) or dd > np.datetime64(date_to):
            continue
        days.append(dd)
        if skip_sunday and WD[s] == 0:
            continue
        st = signal(s, e)
        if st is None:
            continue
        stop_dist = abs(st['px'] - st['mid'])
        n = size
        if capped:
            n = min(size, 15, int(DAYCAP // ((stop_dist + COST) * PV)))
            if n <= 0:
                trades.append(dict(date=dd, skipped=True, stop_dist=stop_dist, want=size))
                continue
        m = manage(st, s, e, tp_mode, n, capped)
        pts = (m['exit'] - st['px']) * st['d'] - COST
        trades.append(dict(date=dd, skipped=False, d=st['d'], px=st['px'], mid=st['mid'], rh=st['rh'],
                           rl=st['rl'], n=n, want=size, stop_dist=stop_dist, pnl=pts * n * PV,
                           mae_usd=(m['mae'] + COST) * n * PV, why=m['why'], j_exit=m['j_exit'],
                           last_idx=st['last_idx'], sig_close_min=st['sig_close_min'],
                           range_last_idx=st['range_last_idx'], checked=m['checked'], tgt=m['tgt']))
    return trades, days


def account(trades, days):
    """Lucid 50K-style EOD trailing $2,000. One trade per session, all closed by 01:00, so the 17:00
    mark equals the closed balance. Breach checked on worst intraday equity (balance - open MAE)."""
    start = 50000.0
    bal, peak, burns = start, start, 0
    floor = start - 2000
    by = {t['date']: t for t in trades if not t['skipped']}
    for dd in days:
        t = by.get(dd)
        if t is None:
            continue
        if bal - t['mae_usd'] <= floor or bal + t['pnl'] <= floor:
            burns += 1
            bal, peak, floor = start, start, start - 2000
            continue
        bal += t['pnl']
        peak = max(peak, bal)
        floor = min(max(floor, peak - 2000), start + 100)
    return burns


def summary(label, trades, days, last3_from='2026-09-11'):
    tk = [t for t in trades if not t['skipped']]
    pnl = np.array([t['pnl'] for t in tk]) if tk else np.zeros(0)
    wins = (pnl > 0).sum()
    gp, gl = pnl[pnl > 0].sum(), -pnl[pnl < 0].sum()
    shr = sum(1 for t in tk if t['n'] < t['want'])
    skp = sum(1 for t in trades if t['skipped'])
    l3 = sum(t['pnl'] for t in tk if t['date'] >= np.datetime64(last3_from))
    whys = {}
    for t in tk:
        whys[t['why']] = whys.get(t['why'], 0) + 1
    out = dict(label=label, micros=tk[0]['want'] if tk else 0, trades=len(tk),
               win_pct=round(100 * wins / max(len(tk), 1), 1),
               profit_2026=round(float(pnl.sum()), 0),
               per_day_2026=round(float(pnl.sum()) / max(len(days), 1), 1),
               burns_2026=account(trades, days),
               worst_day=round(float(pnl.min()) if len(pnl) else 0.0, 0),
               worst_open_dd_in_trade=round(max([t['mae_usd'] for t in tk] or [0]), 0),
               last3mo=round(l3, 0), pf=round(gp / gl, 2) if gl else None,
               shrunk=shr, skipped_no_fit=skp, exits=whys,
               avg_n=round(float(np.mean([t['n'] for t in tk])), 1) if tk else 0,
               median_stop_pts=round(float(np.median([t['stop_dist'] for t in trades])), 2) if trades else 0)
    return out


def self_check(trades):
    """Lookahead + unmanaged-trade audit, independent of manage()."""
    bad = []
    for t in trades:
        if t['skipped']:
            continue
        # lookahead: range finished before the signal candle; entry not before the 5m close
        if not (MS[t['range_last_idx']] < RANGE_END <= t['sig_close_min'] - 5 + 5):
            bad.append(('range', t['date']))
        if MS[t['last_idx']] >= t['sig_close_min']:
            bad.append(('entry_after_close', t['date']))
        # every minute between entry and exit re-checked: nothing hit stop or target earlier
        for j in range(t['last_idx'] + 1, t['j_exit']):
            if MS[j] < t['sig_close_min']:
                continue
            if t['d'] == 1 and (L[j] <= t['mid'] or H[j] >= t['tgt']):
                bad.append(('missed_exit', t['date'], j)); break
            if t['d'] == -1 and (H[j] >= t['mid'] or L[j] <= t['tgt']):
                bad.append(('missed_exit', t['date'], j)); break
        if MS[t['j_exit']] >= FLAT:
            bad.append(('exit_after_0100', t['date']))
        if D[t['j_exit']] != t['date']:
            bad.append(('exit_other_day', t['date']))
    return bad


if __name__ == '__main__':
    A0, A1 = '2026-01-01', '2026-12-11'
    res, audit = [], {}
    for tp in ('A', 'B'):
        name = {'A': 'TP 2.2R', 'B': 'TP 2.2x range'}[tp]
        tr, dy = run(tp, 1, False, A0, A1)
        res.append(summary(f'as in video (no caps), 1 MGC, {name}', tr, dy))
        audit[f'{tp}-nocap'] = self_check(tr)
        for sz in (3, 5, 10, 15):
            tr, dy = run(tp, sz, True, A0, A1)
            res.append(summary(f'{sz} micro, Alex caps, {name}', tr, dy))
            audit[f'{tp}-{sz}'] = self_check(tr)
            if sz == 15:   # daily cap proof
                tk = [t for t in tr if not t['skipped']]
                audit[f'{tp}-15-maxloss'] = round(min(t['pnl'] for t in tk), 2)
                audit[f'{tp}-15-maxopen'] = round(max(t['mae_usd'] for t in tk), 2)
    # internal robustness: 2020-2025, 1 MGC no caps (not for the report)
    internal = []
    for tp in ('A', 'B'):
        for y in range(2020, 2026):
            tr, dy = run(tp, 1, False, f'{y}-01-01', f'{y}-12-31')
            s_ = summary(f'INTERNAL {y} 1MGC TP{tp}', tr, dy, last3_from=f'{y}-10-01')
            internal.append({k: s_[k] for k in ('label', 'trades', 'win_pct', 'profit_2026', 'pf')})
    # 2026 with Sundays included (to check his Sunday claim), 1 MGC TP A
    tr, dy = run('A', 1, False, A0, A1, skip_sunday=False)
    sund = summary('INFO 2026 incl Sundays 1MGC TP2.2R', tr, dy)
    print(json.dumps(dict(results=res, audit={k: (v if not isinstance(v, list) else len(v)) for k, v in audit.items()},
                          audit_detail={k: v[:5] for k, v in audit.items() if isinstance(v, list) and v},
                          internal=internal, with_sundays=sund), default=str, indent=1))
