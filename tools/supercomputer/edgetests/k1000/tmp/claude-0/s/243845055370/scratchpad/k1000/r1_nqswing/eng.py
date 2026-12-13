# Round 1 engine: NASDAQ swing/trend on 1-minute execution with exact Lucid account models.
# State series st[k] (desired direction known at the OPEN of 1m bar k, computed only from finished candles) -> a change
# triggers flip/entry at o[k]. Stops / trail / pyramid / daily loss / EOD trailing floor walked minute by minute.
# FLAT=1: Lucid forces flat 16:45 NY -> position closed at the 16:44 bar close and re-opened at the 18:00 open (same
# stop/trail levels), extra round-trip cost charged. FLAT=0: true overnight hold (NOT allowed on Lucid, reference only).
import sys, numpy as np, numba as nb
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import bars

ACCT = {  # start, room, lock, dll0, dll_switch_bal (0=never), target(0=direct), consistency, maxq
    'A_eval50':   dict(start=50000., room=2000., lock=50100., dll0=1200., sw=0., tgt=3000., cons=0.40, maxq=40),
    'B_direct50': dict(start=50000., room=2000., lock=50100., dll0=1200., sw=52100., tgt=0., cons=0., maxq=40),
    'C_direct150':dict(start=150000., room=5000., lock=150100., dll0=3000., sw=155100., tgt=0., cons=0., maxq=100),
    'D_eval150':  dict(start=150000., room=4500., lock=150100., dll0=3000., sw=0., tgt=9000., cons=0.40, maxq=100),
    'D_eval150_noDLL': dict(start=150000., room=4500., lock=150100., dll0=1e9, sw=0., tgt=9000., cons=0.40, maxq=100),
}

@nb.njit(cache=True)
def run(o, h, l, c, sm, dayid, st, pul, slp, PV, COST,
        start, room, lock, dll0, sw, tgt, cons, maxq,
        rule_day, QFIX, RISK, QMIN, TRA, TR, HD, ADD, NADD, ADDM, ADDSTOP, FLAT, STRICT, REENT):
    # returns daily arrays: eqEOD(after resets: P&L of the day), flags
    n = len(o)
    nd = dayid[-1] - dayid[0] + 1
    dpnl = np.zeros(nd); dburn = np.zeros(nd, np.int8); dpass = np.zeros(nd, np.int8); dintra = np.zeros(nd, np.int8)
    dminq = np.zeros(nd)
    bal = start; peak = start; floor = start - room; dll = dll0; peakprof = 0.0
    daybase = bal; daylock = False
    # eval tracking
    ev_prof_days = np.zeros(nd); ev_n = 0; ev_start_day = 0
    pos = 0; qty = 0.0; avg = 0.0; base = 0.0; stop = 0.0; best = 0.0; nadd = 0; held = 0
    carry = False; cd = 0; cq = 0.0; cavg = 0.0
    ntr = 0; nwin = 0
    d0 = dayid[0]
    minEq = bal
    flatdone = False
    for k in range(n):
        di = dayid[k] - d0
        newday = (k == 0) or (dayid[k] != dayid[k - 1])
        if newday:
            daybase = bal; daylock = False; minEq = bal; flatdone = False
            if carry:
                carry = False
                if cd != 0 and st[k] == cd:
                    # re-open at the 18:00 open, same qty, same levels; cost again
                    pos = cd; qty = cq; avg = o[k]
                    # shift base/stop untouched (price levels); the gap P&L is the 16:45->18:00 move we miss
                    bal -= COST * PV * qty
        # ---- signal change at the open of k
        chg = k > 0 and st[k] != st[k - 1]
        ree = REENT == 1 and pos == 0 and pul[k] != 0 and pul[k] == st[k]
        if (chg or ree) and sm[k] < 1365:
            d = st[k]
            if pos != 0 and d != pos:
                bal += ((o[k] - avg) * pos - COST) * PV * qty
                ntr += 1
                if (o[k] - base) * pos > 0: nwin += 1
                pos = 0; qty = 0.0
            if d != 0 and pos == 0 and not daylock:
                sl = slp[k]
                cush = bal - floor
                if QFIX > 0:
                    q = QFIX
                else:
                    q = np.floor(RISK * cush / ((sl + COST) * PV))
                # the full stop never exceeds the day limit
                lim = min(rule_day, dll) - (daybase - bal)
                qd = np.floor(lim / ((sl + COST) * PV))
                if q > qd: q = qd
                if q > maxq: q = maxq
                if q >= QMIN:
                    pos = d; qty = q; avg = o[k]; base = o[k]; stop = o[k] - sl * d; best = o[k]; nadd = 0; held = 0
        if pos != 0:
            # ---- stop (incl. gap)
            hit = False; px = 0.0
            limd = min(rule_day, dll)
            tpd = avg + ((daybase - limd - bal) / (PV * qty)) * pos   # price where the day reaches -limit
            es = max(stop, tpd) if pos > 0 else min(stop, tpd)
            if pos > 0 and l[k] <= es:
                hit = True; px = min(es, o[k]) if newday else es
                if tpd >= stop: daylock = True
            elif pos < 0 and h[k] >= es:
                hit = True; px = max(es, o[k]) if newday else es
                if tpd <= stop: daylock = True
            if not hit:
                # pyramid adds at resting levels
                while NADD > 0 and nadd < NADD:
                    lvl = base + ADD * (nadd + 1) * pos
                    reach = (h[k] >= lvl) if pos > 0 else (l[k] <= lvl)
                    if not reach: break
                    fill = max(lvl, o[k]) if pos > 0 else min(lvl, o[k])
                    aq = np.floor(ADDM * qty)
                    if qty + aq > maxq: aq = maxq - qty
                    if aq < 1: break
                    avg = (avg * qty + fill * aq) / (qty + aq); qty += aq; nadd += 1
                    ns = fill - ADDSTOP * pos
                    if (ns - stop) * pos > 0: stop = ns
                tpd = avg + ((daybase - limd - bal) / (PV * qty)) * pos
                # trail
                if pos > 0:
                    if h[k] > best: best = h[k]
                    if TR > 0 and best - base >= TRA:
                        ns = best - TR
                        if ns > stop: stop = ns
                    if l[k] <= max(stop, tpd): hit = True; px = max(stop, tpd)
                else:
                    if l[k] < best: best = l[k]
                    if TR > 0 and base - best >= TRA:
                        ns = best + TR
                        if ns < stop: stop = ns
                    if h[k] >= min(stop, tpd): hit = True; px = min(stop, tpd)
            # ---- daily loss (rule 42 / DLL soft): worst price of the bar
            if not hit:
                wpx = l[k] if pos > 0 else h[k]
                eqw = bal + (wpx - avg) * pos * PV * qty
                lim = min(rule_day, dll)
                if daybase - eqw >= lim:
                    # exit at the price where the day reaches -lim (or the open if already beyond)
                    tp = avg + ((daybase - lim - bal) / (PV * qty)) * pos
                    px = (min(tp, o[k]) if pos > 0 else max(tp, o[k])) if newday else tp
                    hit = True; daylock = True
            if hit:
                bal += ((px - avg) * pos - COST) * PV * qty
                if daybase - bal >= limd - 1.0: daylock = True
                ntr += 1
                if (px - base) * pos > 0: nwin += 1
                pos = 0; qty = 0.0
        # intraday min equity
        if pos != 0:
            wpx = l[k] if pos > 0 else h[k]
            e = bal + (wpx - avg) * pos * PV * qty
        else:
            e = bal
        if e < minEq: minEq = e
        if daybase - e >= min(rule_day, dll): daylock = True
        # ---- 16:45 flat (Lucid) / max hold
        lastbar = (k == n - 1) or (dayid[k + 1] != dayid[k])
        if pos != 0 and not flatdone and (sm[k] >= 1364 or lastbar):
            flatdone = True
            held += 1
            if FLAT == 1 or held >= HD:
                bal += ((c[k] - avg) * pos - COST) * PV * qty
                if held < HD and not daylock:
                    carry = True; cd = pos; cq = qty
                else:
                    ntr += 1
                    if (c[k] - base) * pos > 0: nwin += 1
                pos = 0; qty = 0.0
        if carry and not (sm[k] >= 1364):
            pass
        # ---- end of day mark (17:00)
        if lastbar:
            eq = bal + ((c[k] - avg) * pos * PV * qty if pos != 0 else 0.0)
            dpnl[di] += eq - daybase - (0.0)
            if minEq <= floor: dintra[di] = 1
            burned = eq <= floor or (STRICT == 1 and minEq <= floor)
            if burned:
                dburn[di] = 1
                if STRICT == 1 and minEq <= floor and eq > floor:
                    dpnl[di] += (floor - eq)  # liquidated at the floor
                bal = start; peak = start; floor = start - room; dll = dll0; peakprof = 0.0
                pos = 0; qty = 0.0; carry = False; ev_n = 0
                ev_start_day = di + 1
                continue
            # carried position value is in eq; for EOD floor use eq
            if eq > peak: peak = eq
            nf = peak - room
            if nf > lock: nf = lock
            if nf > floor: floor = nf
            if sw > 0 and eq > sw:
                pp = eq - start
                if pp > peakprof: peakprof = pp
                if 0.6 * peakprof > dll: dll = 0.6 * peakprof
            if tgt > 0:
                ev_prof_days[ev_n] = eq - daybase; ev_n += 1
                tot = eq - start
                if tot >= tgt:
                    mx = 0.0
                    for z in range(ev_n):
                        if ev_prof_days[z] > mx: mx = ev_prof_days[z]
                    if mx <= cons * tot:
                        dpass[di] = 1
                        bal = start; peak = start; floor = start - room; dll = dll0
                        pos = 0; qty = 0.0; carry = False; ev_n = 0; ev_start_day = di + 1
                        continue
            # mark-to-market base for carried overnight positions (FLAT=0): bal stays realized;
            # daybase next day = bal (realized). Open P&L counted via eq when closed later -> correct day split:
            if pos != 0:
                # move open P&L into the day: realize virtually by shifting avg
                bal += (c[k] - avg) * pos * PV * qty
                avg = c[k]
    return dpnl, dburn, dpass, dintra, ntr, nwin


# ------------------------------------------------------------------ data helpers
_cache = {}
def data(inst):
    if inst in _cache: return _cache[inst]
    M = bars.load(inst, '1m')
    keep = M.ny_date >= np.datetime64('2024-06-01')
    o = M.o[keep].astype(np.float64); h = M.h[keep].astype(np.float64); l = M.l[keep].astype(np.float64); c = M.c[keep].astype(np.float64)
    t = M.t[keep]
    sm = ((M.hour[keep].astype(np.int64) * 60 + M.minute[keep] - 1080) % 1440).astype(np.int64)
    dd = M.ny_date[keep]
    dayid = (dd - np.datetime64('2020-01-01')).astype(np.int64)
    _cache[inst] = dict(t=t, o=o, h=h, l=l, c=c, sm=sm, dayid=dayid, date=dd)
    return _cache[inst]

WIN = {'tune': ('2026-01-01', '2026-06-11'), 'test': ('2026-06-12', '2026-12-11'),
       'full2026': ('2026-01-01', '2026-12-11'), 'y2025': ('2025-01-01', '2025-12-31')}

def state_on_1m(X, te, s):
    """s[i] is known at bar close te[i]; returns st[k] for each 1m bar = last s with te <= t[k]."""
    idx = np.searchsorted(te, X['t'], side='right') - 1
    st = np.where(idx >= 0, s[np.maximum(idx, 0)], 0).astype(np.int64)
    return st

def evaluate(inst, st, slp, P, acct, win, rule_day=None, pul=None):
    X = data(inst)
    a, b = WIN[win]
    m = (X['date'] >= np.datetime64(a)) & (X['date'] <= np.datetime64(b))
    ix = np.nonzero(m)[0]; s0, s1 = ix[0], ix[-1] + 1
    A = ACCT[acct]
    PV, COST = (2.0, 1.5) if inst == 'nq' else (10.0, 0.71)
    if rule_day is None: rule_day = 2000.0 if inst == 'nq' else 1e9
    stw = st[s0:s1].copy(); stw[0] = 0
    pw = (np.zeros(s1 - s0, np.int64) if pul is None else pul[s0:s1].copy())
    r = run(X['o'][s0:s1], X['h'][s0:s1], X['l'][s0:s1], X['c'][s0:s1], X['sm'][s0:s1], X['dayid'][s0:s1], stw, pw, slp[s0:s1],
            PV, COST, A['start'], A['room'], A['lock'], A['dll0'], A['sw'], A['tgt'], A['cons'], float(A['maxq']),
            float(rule_day), float(P.get('QFIX', 0)), float(P.get('RISK', 0.5)), float(P.get('QMIN', 1)),
            float(P.get('TRA', 0)), float(P.get('TR', 0)), int(P.get('HD', 3)), float(P.get('ADD', 0)), int(P.get('NADD', 0)),
            float(P.get('ADDM', 1.0)), float(P.get('ADDSTOP', 0)), int(P.get('FLAT', 1)), int(P.get('STRICT', 0)), int(P.get('REENT', 0)))
    dpnl, dburn, dpass, dintra, ntr, nwin = r
    days = np.unique(X['dayid'][s0:s1]) - X['dayid'][s0]
    dp = dpnl[days]; tot = dp.sum(); nd = len(days)
    cum = np.cumsum(dp); mdd = float((np.maximum.accumulate(np.r_[0, cum]) - np.r_[0, cum]).max())
    res = dict(maxdd=mdd, per_day=tot / nd, total=tot, days=nd, burns=int(dburn[days].sum()), intra=int(dintra[days].sum()),
               passes=int(dpass[days].sum()), trades=int(ntr), win=100.0 * nwin / max(ntr, 1), worst_day=float(dp.min()),
               best_day=float(dp.max()))
    if dpass[days].sum() > 0:
        pd_ = np.nonzero(dpass[days])[0]; bd = np.nonzero(dburn[days])[0]
        ev = np.sort(np.concatenate([pd_, bd])); prev = -1; dtp = []
        for e in ev:
            if dpass[days][e]: dtp.append(e - prev)
            prev = e
        res['days_to_pass'] = dtp
    return res
