"""Lucid account models applied to trade lists (points per contract). Size in micro (10 micro = 1 GC mini, same $ and cost per micro-equivalent).
EOD model: burn = 17:00 balance <= floor (all systems here are flat by 16:55). Intraday flag: worst mark during a trade (MAE) <= floor.
Soft DLL: if a trade's worst mark reaches day-start - DLL, it is closed there and the day ends (account kept).
Alex day cap (rule 41 gold $500 / 15 micro): same mechanics as the DLL, applied first. After a burn (or a pass, eval) a fresh account starts."""
import numpy as np
from core import PT, COST

MODELS = {
    'A_eval50':   dict(start=50000, room=2000, lock=50100, dll=('fixed', 1200), maxm=40, target=3000, cons=0.40),
    'B_direct50': dict(start=50000, room=2000, lock=50100, dll=('direct', 1200, 52100), maxm=40),
    'C_direct150': dict(start=150000, room=5000, lock=150100, dll=('direct', 3000, 155100), maxm=100),
    'D_eval150':  dict(start=150000, room=4500, lock=150100, dll=('fixed', 3000), maxm=100, target=9000, cons=0.40),
    'D_eval150_noDLL': dict(start=150000, room=4500, lock=150100, dll=None, maxm=100, target=9000, cons=0.40),
}

def size_of(t, sizing, maxm):
    kind, v = sizing
    if kind == 'fixed': n = v
    else: n = int(v // ((t['risk'] + COST) * PT))      # risk $ per trade
    return max(0, min(int(n), maxm))

def run(trades_by_day, days, model, sizing, cap=None):
    """trades_by_day: dict k -> list of trades (sorted by jin). days: ordered list of k in the window (all trading days).
    cap: (day_loss_cap_$, max_micro) for Alex's rule; None = firm rules only."""
    M = MODELS[model]; maxm = M['maxm'] if cap is None else min(M['maxm'], cap[1])
    bal = M['start']; peak = bal; burns = []; intr = []; passes = []; daypnl = []
    pass_idx = []; acct_start_i = 0; acct_days = []; total = 0.0; worst = 0.0; ntr = 0; wins = 0
    for i, k in enumerate(days):
        floor = min(peak - M['room'], M['lock'])
        if M.get('dll') is None: dll = None
        elif M['dll'][0] == 'fixed': dll = M['dll'][1]
        else: dll = M['dll'][1] if peak <= M['dll'][2] else max(M['dll'][1], 0.6 * (peak - M['start']))
        sod = bal; day = 0.0; blocked = False
        for t in trades_by_day.get(k, []):
            if blocked: break
            n = size_of(t, sizing, maxm)
            if n <= 0: continue
            ntr += 1
            worst_eq = bal + n * PT * t['mae']
            limit = -1e18
            if dll is not None: limit = max(limit, sod - dll)
            if cap is not None: limit = max(limit, sod - cap[0])
            if worst_eq <= floor and worst_eq > limit: intr.append(str(k))
            if worst_eq <= limit:
                p = limit - bal - n * COST * PT; blocked = True
            else:
                p = n * PT * t['pnl'] - n * COST * PT
            bal += p; day += p; wins += p > 0
        daypnl.append(day); total += day; worst = min(worst, day)
        if bal <= floor:
            burns.append(i); bal = M['start']; peak = bal; acct_days.append(i - acct_start_i + 1); acct_start_i = i + 1; continue
        peak = max(peak, bal)
        if 'target' in M:
            prof = bal - M['start']
            dp = daypnl[acct_start_i:i + 1]
            if prof >= M['target'] and max(dp) <= M['cons'] * prof:
                passes.append(i - acct_start_i + 1); pass_idx.append(i); bal = M['start']; peak = bal; acct_start_i = i + 1
    nd = len(days)
    dp = np.array(daypnl)
    r = dict(per_day=round(total / nd, 1), total=round(total, 0), days=nd, burns=len(burns), intraday_flags=len(set(intr)),
             worst_day=round(worst, 0), trades=ntr, win_pct=round(100 * wins / max(ntr, 1), 1), up_days_pct=round(100 * np.mean(dp > 0), 1))
    if 'target' in M:
        r['passes'] = len(passes); r['days_to_pass'] = passes[:6]
        r['first_pass_day'] = (pass_idx[0] + 1) if pass_idx else None
        r['burns_before_first_pass'] = sum(1 for b in burns if not pass_idx or b < pass_idx[0])
    return r

def by_day(trades):
    out = {}
    for t in trades: out.setdefault(t['k'], []).append(t)
    for v in out.values(): v.sort(key=lambda t: t['jin'])
    return out

def merge(*lists):
    return by_day([t for l in lists for t in l])

# ---------- minute-level account (concurrent trades, caps and DLL on the combined worst mark each minute) ----------
from core import N as NMIN
def marks(d, t):
    """Per-minute worst and close marks (pts per contract) of trade t from jin to jout; realized pnl from jout on."""
    k, s, e, a, z = t['k'], t['side'], t['entry'], t['jin'], t['jout']
    Hh, Ll, Cc = d['H'][k, a:z + 1], d['L'][k, a:z + 1], d['C'][k, a:z + 1]
    w = (Ll - e) if s > 0 else (e - Hh); c = (Cc - e) * s
    w = w.copy(); c = c.copy()
    if t['why'] == 'stop': w[-1] = t['pnl']
    else: w[-1] = min(w[-1], t['pnl'])
    w = np.maximum(w, t['mae']); c[-1] = t['pnl']; w = np.minimum(w, c)
    return w, c

def run_min(d, trades_by_day, days, model, sizing, cap=None):
    M = MODELS[model]; maxm = M['maxm'] if cap is None else min(M['maxm'], cap[1])
    bal = M['start']; peak = bal; burns = []; intr = 0; passes = []; pass_idx = []; daypnl = []; acct_start_i = 0
    ntr = 0; wins = 0; maxlot = 0
    for i, k in enumerate(days):
        floor = min(peak - M['room'], M['lock'])
        if M.get('dll') is None: dll = None
        elif M['dll'][0] == 'fixed': dll = M['dll'][1]
        else: dll = M['dll'][1] if peak <= M['dll'][2] else max(M['dll'][1], 0.6 * (peak - M['start']))
        limit = -1e18
        if dll is not None: limit = max(limit, -dll)
        if cap is not None: limit = max(limit, -cap[0])
        W_ = np.zeros(NMIN); Cl = np.zeros(NMIN); lots = np.zeros(NMIN); starts = []
        for t in trades_by_day.get(k, []):
            n = size_of(t, sizing, maxm)
            n = int(min(n, maxm - lots[t['jin']:t['jout'] + 1].max()))
            if n <= 0: continue
            w, c = marks(d, t); a, z = t['jin'], t['jout']
            cost = n * COST * PT
            W_[a:z + 1] += n * PT * w - cost; Cl[a:z + 1] += n * PT * c - cost
            W_[z + 1:] += n * PT * t['pnl'] - cost; Cl[z + 1:] += n * PT * t['pnl'] - cost
            lots[a:z + 1] += n; starts.append((a, n * PT * t['pnl'] - cost)); maxlot = max(maxlot, lots.max())
        hit = np.where(W_ <= limit)[0]
        if len(hit):
            m = hit[0]
            # trades that started after m never happen; everything open at m closes at the limit
            day = limit; tr_here = [s for s in starts if s[0] <= m]
            wmin = W_[:m + 1].min()
        else:
            day = Cl[-1] if starts else 0.0; tr_here = starts; wmin = W_.min() if starts else 0.0
        ntr += len(tr_here); wins += sum(1 for s in tr_here if s[1] > 0)
        if bal + max(wmin, limit) <= floor: intr += 1
        bal += day; daypnl.append(day)
        if bal <= floor:
            burns.append(i); bal = M['start']; peak = bal; acct_start_i = i + 1; continue
        peak = max(peak, bal)
        if 'target' in M:
            prof = bal - M['start']; dp = daypnl[acct_start_i:i + 1]
            if prof >= M['target'] and max(dp) <= M['cons'] * prof:
                passes.append(i - acct_start_i + 1); pass_idx.append(i); bal = M['start']; peak = bal; acct_start_i = i + 1
    nd = len(days); dp = np.array(daypnl)
    r = dict(per_day=round(float(dp.sum()) / nd, 1), total=round(float(dp.sum()), 0), days=nd, burns=len(burns), intraday_flags=intr,
             worst_day=round(float(dp.min()), 0), best_day=round(float(dp.max()), 0), trades=ntr, win_pct=round(100 * wins / max(ntr, 1), 1),
             up_days_pct=round(100 * float(np.mean(dp > 0)), 1), max_micro_open=int(maxlot))
    if 'target' in M:
        r['passes'] = len(passes); r['days_to_pass'] = passes[:6]
        r['first_pass_day'] = (pass_idx[0] + 1) if pass_idx else None
        r['burns_before_first_pass'] = sum(1 for b in burns if not pass_idx or b < pass_idx[0])
    return r
