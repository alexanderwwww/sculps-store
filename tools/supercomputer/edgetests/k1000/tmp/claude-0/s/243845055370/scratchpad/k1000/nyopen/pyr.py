"""Pyramid on NY-open trend trades. One unit at the signal; add one unit each time a minute closes `step` pts beyond the
previous entry (filled at the next minute open), up to `adds` adds. Every add pulls the shared stop to (newest fill - lock)
(never loosens). All units exit at the shared stop or 15:59 close. Returns (pnl summed over units, worst open P&L below
day start in pts, risk of the first unit, exit minute, units used max)."""
import numpy as np
from core import N
import strats

def simp(d, k, j, side, stop_pts, step, adds, lock, tend=N - 1):
    O, H, L, C = d['O'][k], d['H'][k], d['L'][k], d['C'][k]
    fills = [O[j]]; st = O[j] - side * stop_pts; worst = 0.0; pend = False
    for i in range(j, tend + 1):
        if pend:
            fills.append(O[i]); pend = False
            st = max(st, O[i] - lock) if side > 0 else min(st, O[i] + lock)
        adverse = L[i] if side > 0 else H[i]
        openp = sum((adverse - f) * side for f in fills)
        if (side > 0 and L[i] <= st) or (side < 0 and H[i] >= st):
            px = min(st, O[i]) if side > 0 else max(st, O[i])
            pnl = sum((px - f) * side for f in fills)
            worst = min(worst, pnl)
            return pnl, -worst, len(fills), i
        worst = min(worst, openp)
        if len(fills) <= adds and (C[i] - fills[-1]) * side >= step and i < tend: pend = True
    pnl = sum((C[tend] - f) * side for f in fills)
    return pnl, -worst, len(fills), tend

def orb_pyr(d, p):
    out = []; orm = p['orm']
    for k in range(11, len(d['dates'])):
        H, L, C, O = d['H'][k], d['L'][k], d['C'][k], d['O'][k]
        orh = H[:orm].max(); orl = L[:orm].min()
        for j in range(orm + 4, p.get('lastentry', 240), 5):
            side = 1 if C[j] > orh else (-1 if C[j] < orl else 0)
            if not side: continue
            if not strats._filt(d, k, side, p, j + 1): break
            pg, mae, u, x = simp(d, k, j + 1, side, p['stop'], p['step'], p['adds'], p['lock'])
            out.append((k, pg, mae, p['stop'], x, 1 + p['adds'], u)); break
    return out

def onb_pyr(d, p):
    out = []
    for k in range(11, len(d['dates'])):
        hi = d['onh'][k]; lo = d['onl'][k]
        if np.isnan(hi): continue
        O, C = d['O'][k], d['C'][k]; ok_up = O[0] < hi; ok_dn = O[0] > lo
        for j in range(p.get('start', 0), p.get('lastentry', 30)):
            side = 1 if (ok_up and C[j] > hi) else (-1 if (ok_dn and C[j] < lo) else 0)
            if not side: continue
            if not strats._filt(d, k, side, p, j + 1): break
            pg, mae, u, x = simp(d, k, j + 1, side, p['stop'], p['step'], p['adds'], p['lock'])
            out.append((k, pg, mae, p['stop'], x, 1 + p['adds'], u)); break
    return out

def gap_pyr(d, p):
    out = []
    for k in range(11, len(d['dates'])):
        g = d['O'][k, 0] - d['pdc'][k]
        if abs(g) < p['g'] * d['adr'][k]: continue
        side = 1 if g > 0 else -1
        if not strats._filt(d, k, side, p, 1): continue
        pg, mae, u, x = simp(d, k, p.get('delay', 1), side, p['stop'], p['step'], p['adds'], p['lock'])
        out.append((k, pg, mae, p['stop'], x, 1 + p['adds'], u))
    return out
FAMP = dict(orb_pyr=orb_pyr, onb_pyr=onb_pyr, gap_pyr=gap_pyr)
