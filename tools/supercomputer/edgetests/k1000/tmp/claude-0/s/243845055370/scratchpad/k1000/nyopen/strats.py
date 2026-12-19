"""Ten+ NY-open Nasdaq families. Every function: (d, p) -> list of (day, pnl_pts_gross, mae_pts, risk_pts).
Decisions only at the close of finished bars; fills at the next minute open or at resting limit/stop levels."""
import numpy as np
from core import sim, N

def _filt(d, k, side, p, j=None):
    f = p.get('filt', 'none')
    if f == 'none': return True
    ok = True
    if 'tr' in f: ok &= d['tr'][k] == side
    if 'vw' in f and j is not None: ok &= (d['C'][k, j - 1] - d['vwap'][k, j - 1]) * side > 0
    if 'ema' in f and j is not None:
        b = j // 5 - 1
        if b < 0: b5 = (k - 1, -1)
        else: b5 = (k, b)
        e9, e21, e50 = d['e9'][b5], d['e21'][b5], d['e50'][b5]
        ok &= (side > 0 and e9 > e21 > e50) or (side < 0 and e9 < e21 < e50)
    if 'macd' in f and j is not None:
        b = j // 5 - 1; b5 = (k, b) if b >= 0 else (k - 1, -1)
        ok &= (d['macd'][b5] - d['sig'][b5]) * side > 0
        r = d['rsi'][b5]; ok &= (50 < r < 75) if side > 0 else (25 < r < 50)
    return bool(ok)

def _stops(d, k, side, e_ref, p, orh, orl):
    sm = p['stop']
    if sm == 'opp': st = orl if side > 0 else orh
    elif sm == 'mid': st = (orh + orl) / 2
    elif isinstance(sm, (int, float)): st = e_ref - side * sm
    elif sm.startswith('adr'): st = e_ref - side * float(sm[3:]) * d['adr'][k]
    return st

def orb(d, p):
    """S1 opening range breakout. p: orm (minutes), conf (1|5 minute close), stop, R (target multiple or None), tend, filt, maxt, minr/maxr (range vs adr)."""
    out = []; orm = p['orm']; tend = p.get('tend', N - 1); conf = p.get('conf', 1)
    for k in range(11, len(d['dates'])):
        H, L, C, O = d['H'][k], d['L'][k], d['C'][k], d['O'][k]
        orh = H[:orm].max(); orl = L[:orm].min(); r = orh - orl; a = d['adr'][k]
        if 'maxr' in p and r > p['maxr'] * a: continue
        if 'minr' in p and r < p['minr'] * a: continue
        j = orm + conf - 1; nt = 0; cut = p.get('lastentry', 240)
        while j < cut and nt < p.get('maxt', 1):
            c = C[j]
            side = 1 if c > orh else (-1 if c < orl else 0)
            if side and (j + 1) % conf == 0 or (side and conf == 1):
                if p.get('only') and side != p['only']: j += 1; continue
                if not _filt(d, k, side, p, j + 1): j += conf; continue
                e = O[j + 1]; st = _stops(d, k, side, e, p, orh, orl)
                risk = (e - st) * side
                if risk <= 2 or ('rcap' in p and risk > p['rcap']): j += conf; continue
                tg = e + side * p['R'] * risk if p.get('R') else None
                pg, mae, x = sim(d, k, j + 1, side, st, tg, tend, p.get('trail'), p.get('be'))
                out.append((k, pg, mae, risk, x)); nt += 1
                if pg > 0 and p.get('stopwin', True): break
                j = x + 1; continue
            j += 1
    return out

def vwap_pb(d, p):
    """S2 EMA-stack + VWAP pullback: 5m gate e9>e21>e50, close>vwap (+opt MACD/RSI). Pullback: 5m low touches e21 (or vwap),
    5m close back above e9 and green (validation) -> next open. Stop below pullback low - buf, capped. Exit R / trail / tend."""
    out = []; tend = p.get('tend', N - 1)
    o5, h5, l5, c5, e9, e21, e50 = d['o5'], d['h5'], d['l5'], d['c5'], d['e9'], d['e21'], d['e50']
    K = c5.shape[1]; start = p.get('start', 3); last = p.get('lastbar', 60)
    for k in range(11, len(d['dates'])):
        nt = 0; b = start; busy = -1
        while b < min(last, K - 1) and nt < p.get('maxt', 2):
            j = (b + 1) * 5
            if j <= busy: b += 1; continue
            for side in (1, -1):
                if p.get('only') and side != p['only']: continue
                stack = (e9[k, b] > e21[k, b] > e50[k, b]) if side > 0 else (e9[k, b] < e21[k, b] < e50[k, b])
                if not stack: continue
                vw = d['vwap'][k, j - 1]
                if (c5[k, b] - vw) * side <= 0: continue
                lvl = e21[k, b] if p.get('touch', 'e21') == 'e21' else vw
                touch = (l5[k, b] <= lvl + p.get('tb', 0)) if side > 0 else (h5[k, b] >= lvl - p.get('tb', 0))
                val = ((c5[k, b] > e9[k, b]) and c5[k, b] > o5[k, b]) if side > 0 else ((c5[k, b] < e9[k, b]) and c5[k, b] < o5[k, b])
                if not (touch and val): continue
                if p.get('macd') and ((d['macd'][k, b] - d['sig'][k, b]) * side <= 0): continue
                if p.get('rsi'):
                    rr = d['rsi'][k, b]
                    if not ((50 < rr < 75) if side > 0 else (25 < rr < 50)): continue
                if p.get('trf') and d['tr'][k] != side: continue
                e = d['O'][k, j]
                lo = min(l5[k, b], l5[k, b - 1]) if side > 0 else max(h5[k, b], h5[k, b - 1])
                st = lo - side * p.get('buf', 3)
                risk = (e - st) * side
                if risk > p.get('cap', 60): st = e - side * p.get('cap', 60); risk = p.get('cap', 60)
                if risk < p.get('minrisk', 5): st = e - side * p.get('minrisk', 5); risk = p.get('minrisk', 5)
                tg = e + side * p['R'] * risk if p.get('R') else None
                pg, mae, x = sim(d, k, j, side, st, tg, tend, p.get('trail'), p.get('be'))
                out.append((k, pg, mae, risk, x)); nt += 1; busy = x
                if pg > 0 and p.get('stopwin', False): nt = 99
                break
            b += 1
    return out

def first_hour(d, p):
    """S3 momentum continuation: at minute T (e.g. 60 = 10:30), move from 09:30 open >= x*adr -> follow at next open,
    optional vwap/ema filter, stop = fraction f of the move (or fixed), hold to tend with optional trail."""
    out = []; T = p['T']; tend = p.get('tend', N - 1)
    for k in range(11, len(d['dates'])):
        O, C = d['O'][k], d['C'][k]; a = d['adr'][k]
        mv = C[T - 1] - O[0]
        if abs(mv) < p['x'] * a: continue
        side = 1 if mv > 0 else -1
        if p.get('fade'): side = -side
        if not _filt(d, k, side, p, T): continue
        e = O[T]
        risk = p['stopf'] * abs(mv) if p.get('stopf') else p['stop']
        risk = min(max(risk, 10), p.get('cap', 200))
        st = e - side * risk
        tg = e + side * p['R'] * risk if p.get('R') else None
        pg, mae, x = sim(d, k, T, side, st, tg, tend, p.get('trail'), p.get('be'))
        out.append((k, pg, mae, risk, x))
    return out

def trend_day(d, p):
    """S4 trend-day hold: at minute T, price beyond OR (orm) side and on vwap side for the whole day so far (no close across vwap
    since minute orm) -> enter, stop at vwap - buf or fixed, hold to close."""
    out = []; T = p['T']; orm = p.get('orm', 30)
    for k in range(11, len(d['dates'])):
        H, L, C, O = d['H'][k], d['L'][k], d['C'][k], d['O'][k]; vw = d['vwap'][k]
        orh = H[:orm].max(); orl = L[:orm].min()
        c = C[T - 1]
        if c > orh and (C[orm:T] > vw[orm:T]).all(): side = 1
        elif c < orl and (C[orm:T] < vw[orm:T]).all(): side = -1
        else: continue
        if not _filt(d, k, side, p, T): continue
        e = O[T]
        if p.get('stop') == 'vwap': risk = max(abs(e - vw[T - 1]) + p.get('buf', 5), 10)
        else: risk = p['stop']
        risk = min(risk, p.get('cap', 150)); st = e - side * risk
        tg = e + side * p['R'] * risk if p.get('R') else None
        pg, mae, x = sim(d, k, T, side, st, tg, N - 1, p.get('trail'), p.get('be'))
        out.append((k, pg, mae, risk, x))
    return out

def gap(d, p):
    """S5 gap play at 09:30 open (09:30+delay): gap = open - prior RTH close vs adr; follow or fade."""
    out = []; dl = p.get('delay', 0)
    for k in range(11, len(d['dates'])):
        g = d['O'][k, 0] - d['pdc'][k]; a = d['adr'][k]
        if abs(g) < p['g'] * a or ('gmax' in p and abs(g) > p['gmax'] * a): continue
        side = (1 if g > 0 else -1) * (1 if p['mode'] == 'follow' else -1)
        if dl and (d['C'][k, dl - 1] - d['O'][k, 0]) * side < 0 and p.get('confirm'): continue
        if not _filt(d, k, side, p, max(dl, 1)): continue
        e = d['O'][k, dl]; risk = p['stop']; st = e - side * risk
        if p['mode'] == 'fade' and p.get('R') == 'fill': tg = d['pdc'][k]; risk = risk
        else: tg = e + side * p['R'] * risk if p.get('R') else None
        pg, mae, x = sim(d, k, dl, side, st, tg, p.get('tend', N - 1), p.get('trail'), p.get('be'))
        out.append((k, pg, mae, risk, x))
    return out

def level_break(d, p):
    """S6/S10 overnight high/low (lvl='on') or prior-day high/low (lvl='pd') breakout during RTH: first 1m close beyond -> next open.
    If price opens already beyond the level, skip that side."""
    out = []; tend = p.get('tend', N - 1)
    for k in range(11, len(d['dates'])):
        hi = d['onh'][k] if p['lvl'] == 'on' else d['pdh'][k]; lo = d['onl'][k] if p['lvl'] == 'on' else d['pdl'][k]
        if np.isnan(hi) or np.isnan(lo): continue
        O, C = d['O'][k], d['C'][k]
        ok_up = O[0] < hi; ok_dn = O[0] > lo
        for j in range(p.get('start', 0), p.get('lastentry', 180)):
            side = 1 if (ok_up and C[j] > hi) else (-1 if (ok_dn and C[j] < lo) else 0)
            if not side: continue
            if p.get('only') and side != p['only']: break
            if not _filt(d, k, side, p, j + 1): break
            e = O[j + 1]; risk = p['stop']; st = e - side * risk
            tg = e + side * p['R'] * risk if p.get('R') else None
            pg, mae, x = sim(d, k, j + 1, side, st, tg, tend, p.get('trail'), p.get('be'))
            out.append((k, pg, mae, risk, x)); break
    return out

def orb_fvg(d, p):
    """S7 OR break then FVG retest: after first 5m close beyond the OR (orm), find a 5m bullish FVG (h5[b-2] < l5[b]) formed in the
    break leg; rest a limit at the FVG top; stop below FVG bottom - buf; target R or trail. Wait up to W 5m bars."""
    out = []; orm = p['orm']; K = d['c5'].shape[1]
    for k in range(11, len(d['dates'])):
        H, L = d['H'][k], d['L'][k]; h5, l5, c5 = d['h5'][k], d['l5'][k], d['c5'][k]
        orh = H[:orm].max(); orl = L[:orm].min(); b0 = orm // 5
        side = 0
        for b in range(b0, min(K - 1, 48)):
            if c5[b] > orh: side = 1; break
            if c5[b] < orl: side = -1; break
        if not side or (p.get('only') and side != p['only']): continue
        if not _filt(d, k, side, p, (b + 1) * 5): continue
        gapf = None
        for bb in range(max(b0, 2), b + 1):
            if side > 0 and h5[bb - 2] < l5[bb]: gapf = (l5[bb], h5[bb - 2])
            if side < 0 and l5[bb - 2] > h5[bb]: gapf = (h5[bb], l5[bb - 2])
        if gapf is None:
            # FVG may form on next bars
            for bb in range(b + 1, min(b + 4, K)):
                if side > 0 and h5[bb - 2] < l5[bb]: gapf = (l5[bb], h5[bb - 2]); b = bb; break
                if side < 0 and l5[bb - 2] > h5[bb]: gapf = (h5[bb], l5[bb - 2]); b = bb; break
        if gapf is None: continue
        top, bot = gapf
        ent = top if p.get('lvl', 'top') == 'top' else (top + bot) / 2
        st = bot - side * p.get('buf', 3); risk = (ent - st) * side
        if risk < 4: st = ent - side * 4; risk = 4
        if risk > p.get('cap', 80): continue
        j0 = (b + 1) * 5; jend = min(N - 2, j0 + p.get('W', 12) * 5)
        for j in range(j0, jend):
            if (side > 0 and d['L'][k, j] <= ent) or (side < 0 and d['H'][k, j] >= ent):
                # filled at ent within minute j (or at open if it gapped through); manage from this minute (stop checked same minute)
                fill = min(ent, d['O'][k, j]) if side > 0 else max(ent, d['O'][k, j])
                tg = fill + side * p['R'] * risk if p.get('R') else None
                # simulate from next minute, with this minute's adverse extreme counted
                adverse = (fill - d['L'][k, j]) if side > 0 else (d['H'][k, j] - fill)
                if adverse >= (fill - st) * side:
                    out.append((k, -(fill - st) * side, adverse, risk, j)); break
                pg, mae, x = sim(d, k, j + 1, side, st, tg, p.get('tend', N - 1), p.get('trail'), p.get('be'))
                pg += (d['O'][k, j + 1] - fill) * side
                out.append((k, pg, max(mae + (d['O'][k, j + 1] - fill) * -side, adverse), risk, x)); break
    return out

def fib_drive(d, p):
    """S8 opening-drive fib pullback: by minute T the drive from the 09:30 open (open to running extreme) >= x*adr;
    rest a limit at fib f of the drive (from extreme back toward open); stop at fib sf; target extreme (R='ext') or R."""
    out = []; T = p['T']
    for k in range(11, len(d['dates'])):
        O, H, L, C = d['O'][k], d['H'][k], d['L'][k], d['C'][k]; a = d['adr'][k]
        o = O[0]; hi = H[:T].max(); lo = L[:T].min()
        up = hi - o; dn = o - lo
        if up >= dn and up >= p['x'] * a: side = 1; ext = hi; base = min(o, lo)
        elif dn > up and dn >= p['x'] * a: side = -1; ext = lo; base = max(o, hi)
        else: continue
        if not _filt(d, k, side, p, T): continue
        leg = abs(ext - base)
        ent = ext - side * p['f'] * leg; st = ext - side * p['sf'] * leg; risk = abs(ent - st)
        if risk < 5 or risk > p.get('cap', 120): continue
        if (C[T - 1] - ent) * side <= 0: continue   # already below the level at T -> skip
        tg = ext if p.get('R') == 'ext' else (ent + side * p['R'] * risk if p.get('R') else None)
        for j in range(T, p.get('lastentry', 240)):
            if (side > 0 and H[j] > ext) or (side < 0 and L[j] < ext): ext = H[j] if side > 0 else L[j]  # new extreme; keep level fixed
            if (side > 0 and L[j] <= ent) or (side < 0 and H[j] >= ent):
                fill = min(ent, O[j]) if side > 0 else max(ent, O[j])
                adverse = (fill - L[j]) if side > 0 else (H[j] - fill)
                if adverse >= abs(fill - st): out.append((k, -abs(fill - st), adverse, risk, j)); break
                pg, mae, x = sim(d, k, j + 1, side, st, tg, p.get('tend', N - 1), p.get('trail'), p.get('be'))
                pg += (O[j + 1] - fill) * side
                out.append((k, pg, max(mae + (O[j + 1] - fill) * -side, adverse), risk, x)); break
    return out

def macd_cross(d, p):
    """S9 5m MACD cross in the direction of the EMA stack and VWAP during a window; stop = cap or swing; exit R/trail/opposite cross."""
    out = []; K = d['c5'].shape[1]
    for k in range(11, len(d['dates'])):
        m, s = d['macd'][k], d['sig'][k]; nt = 0; busy = -1
        for b in range(p.get('start', 3), p.get('lastbar', 30)):
            j = (b + 1) * 5
            if j <= busy or nt >= p.get('maxt', 1): continue
            cu = m[b] > s[b] and m[b - 1] <= s[b - 1]; cd = m[b] < s[b] and m[b - 1] >= s[b - 1]
            side = 1 if cu else (-1 if cd else 0)
            if not side: continue
            if p.get('zero') and m[b] * side < 0: continue
            if not _filt(d, k, side, dict(filt=p.get('filt', 'ema+vw')), j): continue
            e = d['O'][k, j]; risk = p['stop']; st = e - side * risk
            tg = e + side * p['R'] * risk if p.get('R') else None
            pg, mae, x = sim(d, k, j, side, st, tg, p.get('tend', N - 1), p.get('trail'), p.get('be'))
            out.append((k, pg, mae, risk, x)); nt += 1; busy = x
    return out

def power_hour(d, p):
    """S12 afternoon continuation: at minute T (e.g. 330 = 15:00) follow the day direction (close vs open and vwap), hold to close."""
    out = []; T = p['T']
    for k in range(11, len(d['dates'])):
        O, C = d['O'][k], d['C'][k]; vw = d['vwap'][k, T - 1]
        mv = C[T - 1] - O[0]
        if abs(mv) < p.get('x', 0) * d['adr'][k]: continue
        side = 1 if mv > 0 else -1
        if (C[T - 1] - vw) * side <= 0: continue
        if not _filt(d, k, side, p, T): continue
        e = O[T]; risk = p['stop']; st = e - side * risk
        pg, mae, x = sim(d, k, T, side, st, None, N - 1, p.get('trail'))
        out.append((k, pg, mae, risk, x))
    return out

FAM = dict(orb=orb, vwap_pb=vwap_pb, first_hour=first_hour, trend_day=trend_day, gap=gap, level_break=level_break,
           orb_fvg=orb_fvg, fib_drive=fib_drive, macd_cross=macd_cross, power_hour=power_hour)
