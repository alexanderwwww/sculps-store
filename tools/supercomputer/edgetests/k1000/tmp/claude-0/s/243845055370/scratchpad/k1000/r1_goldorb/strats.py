"""Gold strategy family: NY opening range (Peachy 08:20, Pat 09:30), generic ORB breakouts, 04:00 take-profit, Asia/London transitions.
Every function returns a list of trades: dict(k, side, entry, risk, pnl, mae, jin, jout, why), points per 1 contract (costs not yet).
All decisions on finished 1m/5m candles of the same day (minute index since 18:00 NY). One trade per strategy per day."""
import numpy as np
from core import T, sim, limit_fill, stop_fill, htrend

FLAT = T(16, 55)

def _trend(d, k, j, mode):
    if mode == 'none': return 0
    if mode == 'ema1h': return htrend(d, k, j)
    if mode == 'sma50d':
        s = d['sma50'][k]; return 0 if np.isnan(s) else (1 if d['pdc'][k] > s else -1)
    if mode == 'ema20d':
        s = d['e20d'][k]; return 0 if np.isnan(s) else (1 if d['pdc'][k] > s else -1)
    if mode == 'prevday':
        return 1 if d['dc'][k - 1] > d['do'][k - 1] else -1
    if mode == 'overnight':   # session open (18:00) -> now
        return 1 if d['C'][k, j - 1] > d['O'][k, 0] else -1
    raise ValueError(mode)

def _tgt(side, entry, risk, hi, lo, mode, x):
    rng = hi - lo
    if mode == 'R': return entry + side * x * risk
    if mode == 'rng': return (hi + x * rng) if side > 0 else (lo - x * rng)   # edge + x * range (x=0 -> ORB edge)
    if mode == 'pts': return entry + side * x
    if mode == 'none': return None
    raise ValueError(mode)

def _rec(out, k, side, entry, stop, res, jin):
    pnl, mae, jout, why = res
    out.append(dict(k=k, side=side, entry=float(entry), risk=float(abs(entry - stop)), pnl=float(pnl), mae=float(mae), jin=int(jin), jout=int(jout), why=why))

def peachy(d, ks, retr=0.5, conf='wick', trend='ema1h', stop_mode='opp', tgt_mode='rng', tgt_x=0.0, last=T(11, 0), tend=FLAT,
           orb_start=T(8, 20), orb_len=30, buf=0.2, min_rng=0.0, max_rng=1e9):
    """Opening range orb_start..+orb_len. Break: a 5m candle close beyond the range sets the side (must agree with trend).
    Then price must come back to retr of the range from the broken edge (0.5 = midpoint).
    conf='limit': resting limit at the level. conf='wick': a 5m candle that trades through the level and closes back on the
    breakout side with lower wick >= body (long) -> enter next minute open. Stop: 'opp' = other ORB side - buf; 'wick' = wick
    extreme - buf. Target per _tgt."""
    out = []; O, H, L, C = d['O'], d['H'], d['L'], d['C']
    a, z = orb_start, orb_start + orb_len
    for k in ks:
        hi = H[k, a:z].max(); lo = L[k, a:z].min(); rng = hi - lo
        if not (min_rng <= rng <= max_rng) or rng <= 0: continue
        side = 0; jb = None
        for j5 in range(z, last, 5):   # 5m candles z.. ; known at j5+5
            c = C[k, j5 + 4]
            if c > hi: side, jb = 1, j5 + 5; break
            if c < lo: side, jb = -1, j5 + 5; break
        if not side: continue
        tr = _trend(d, k, jb, trend)
        if trend != 'none' and tr != side: continue
        lvl = hi - retr * rng if side > 0 else lo + retr * rng
        if conf == 'limit':
            stop = (lo - buf) if side > 0 else (hi + buf)
            f = limit_fill(d, k, side, lvl, jb, last, cancel=None)
            if not f: continue
            jin, px = f
            if side * (px - stop) <= 0: continue
            tg = _tgt(side, px, abs(px - stop), hi, lo, tgt_mode, tgt_x)
            _rec(out, k, side, px, stop, sim(d, k, jin, side, px, stop, tg, tend, fill_bar=True), jin)
        else:
            # 5m candles after the break: wick through lvl, close back beyond it
            j5 = jb
            while j5 + 5 <= last:
                o = O[k, j5]; h = H[k, j5:j5 + 5].max(); l = L[k, j5:j5 + 5].min(); c = C[k, j5 + 4]
                body = abs(c - o)
                if side > 0:
                    if l < lo: break   # range fully lost -> no trade
                    if l <= lvl and c > lvl and (min(o, c) - l) >= body:
                        stop = (lo - buf) if stop_mode == 'opp' else (l - buf); jin = j5 + 5; px = O[k, jin]
                        if px > stop:
                            tg = _tgt(1, px, px - stop, hi, lo, tgt_mode, tgt_x)
                            if tg is None or tg > px: _rec(out, k, 1, px, stop, sim(d, k, jin, 1, px, stop, tg, tend), jin)
                        break
                else:
                    if h > hi: break
                    if h >= lvl and c < lvl and (h - max(o, c)) >= body:
                        stop = (hi + buf) if stop_mode == 'opp' else (h + buf); jin = j5 + 5; px = O[k, jin]
                        if px < stop:
                            tg = _tgt(-1, px, stop - px, hi, lo, tgt_mode, tgt_x)
                            if tg is None or tg < px: _rec(out, k, -1, px, stop, sim(d, k, jin, -1, px, stop, tg, tend), jin)
                        break
                j5 += 5
    return out

def pat(d, ks, trend='sma50d', stop_mode='mid', tgt_mode='rng', tgt_x=0.5, last=T(12, 0), tend=FLAT, orb_start=T(9, 30), orb_len=15, buf=0.2):
    """15-min ORB from 09:30. First 5m close outside sets side (must match trend). Limit at the broken edge (retest).
    Cancelled if the target trades before the fill. Stop at range mid or opposite side."""
    out = []; H, L, C = d['H'], d['L'], d['C']
    a, z = orb_start, orb_start + orb_len
    for k in ks:
        hi = H[k, a:z].max(); lo = L[k, a:z].min(); rng = hi - lo
        if rng <= 0: continue
        side = 0
        for j5 in range(z, last, 5):
            c = C[k, j5 + 4]
            if c > hi: side, jb = 1, j5 + 5; break
            if c < lo: side, jb = -1, j5 + 5; break
        if not side: continue
        if trend != 'none' and _trend(d, k, jb, trend) != side: continue
        lvl = hi if side > 0 else lo
        stop = ((hi + lo) / 2 - side * buf) if stop_mode == 'mid' else ((lo - buf) if side > 0 else (hi + buf))
        tg0 = _tgt(side, lvl, abs(lvl - stop), hi, lo, tgt_mode, tgt_x)
        f = limit_fill(d, k, side, lvl, jb, last, cancel=tg0)
        if not f: continue
        jin, px = f
        if side * (px - stop) <= 0: continue
        tg = _tgt(side, px, abs(px - stop), hi, lo, tgt_mode, tgt_x)
        _rec(out, k, side, px, stop, sim(d, k, jin, side, px, stop, tg, tend, fill_bar=True), jin)
    return out

def orb_break(d, ks, orb_start=T(9, 30), orb_len=15, trend='none', stop_mode='opp', tgt_mode='rng', tgt_x=1.0, last=T(12, 0),
              tend=FLAT, buf=0.2, be_r=None, trail=None, confirm='close'):
    """Breakout: confirm='close' -> first 1m close beyond the range, enter next open. confirm='stop' -> stop-entry at edge+buf.
    stop 'opp' / 'mid'. Optional break-even and trail."""
    out = []; O, H, L, C = d['O'], d['H'], d['L'], d['C']
    a, z = orb_start, orb_start + orb_len
    for k in ks:
        hi = H[k, a:z].max(); lo = L[k, a:z].min(); rng = hi - lo
        if rng <= 0: continue
        if confirm == 'stop':
            fu = stop_fill(d, k, 1, hi + buf, z, last); fd = stop_fill(d, k, -1, lo - buf, z, last)
            cand = [x for x in [(fu, 1), (fd, -1)] if x[0]]
            if not cand: continue
            (jin, px), side = min(cand, key=lambda x: x[0][0])
        else:
            cc = C[k, z:last]; up = np.where(cc > hi)[0]; dn = np.where(cc < lo)[0]
            ju = up[0] if len(up) else 10**9; jd = dn[0] if len(dn) else 10**9
            if ju == jd: continue
            side = 1 if ju < jd else -1; jin = z + min(ju, jd) + 1; px = O[k, jin]
        if trend != 'none' and _trend(d, k, jin, trend) != side: continue
        stop = ((hi + lo) / 2 - side * buf) if stop_mode == 'mid' else ((lo - buf) if side > 0 else (hi + buf))
        if side * (px - stop) <= 0: continue
        tg = _tgt(side, px, abs(px - stop), hi, lo, tgt_mode, tgt_x)
        _rec(out, k, side, px, stop, sim(d, k, jin, side, px, stop, tg, tend, fill_bar=(confirm == 'stop'), be_r=be_r, trail=trail), jin)
    return out

def tp0400(d, ks, at=T(4, 0), trend='overnight', tp=20.0, sl=20.0, tend=T(11, 0)):
    """04:00 NY entry at the minute open in the trend direction, fixed TP / SL in points, time exit."""
    out = []; O = d['O']
    for k in ks:
        side = _trend(d, k, at, trend)
        if not side: continue
        px = O[k, at]; stop = px - side * sl
        _rec(out, k, side, px, stop, sim(d, k, at, side, px, stop, px + side * tp, tend), at)
    return out

def range_break(d, ks, ra=T(18, 0), rz=T(2, 0), last=T(11, 0), tend=FLAT, stop_mode='mid', tgt_mode='rng', tgt_x=0.5, trend='none', buf=0.2,
                max_rng_adr=9.0):
    """Asia (or any) range ra..rz, stop-entry breakout after rz."""
    out = []; H, L = d['H'], d['L']
    for k in ks:
        hi = H[k, ra:rz].max(); lo = L[k, ra:rz].min(); rng = hi - lo
        if rng <= 0 or (not np.isnan(d['adr'][k]) and rng > max_rng_adr * d['adr'][k]): continue
        fu = stop_fill(d, k, 1, hi + buf, rz, last); fd = stop_fill(d, k, -1, lo - buf, rz, last)
        cand = [x for x in [(fu, 1), (fd, -1)] if x[0]]
        if not cand: continue
        (jin, px), side = min(cand, key=lambda x: x[0][0])
        if trend != 'none' and _trend(d, k, jin, trend) != side: continue
        stop = ((hi + lo) / 2 - side * buf) if stop_mode == 'mid' else ((lo - buf) if side > 0 else (hi + buf))
        if side * (px - stop) <= 0: continue
        tg = _tgt(side, px, abs(px - stop), hi, lo, tgt_mode, tgt_x)
        _rec(out, k, side, px, stop, sim(d, k, jin, side, px, stop, tg, tend, fill_bar=True), jin)
    return out

def sweep_fade(d, ks, ra=T(18, 0), rz=T(2, 0), wa=T(2, 0), wz=T(8, 0), tgt='mid', rr=None, buf=0.3, tend=T(11, 0), trend='none'):
    """A 5m candle in wa..wz trades beyond the range high (low) and closes back inside -> fade at next open.
    Stop beyond the sweep extreme; target range mid / opposite side / rr*risk."""
    out = []; O, H, L, C = d['O'], d['H'], d['L'], d['C']
    for k in ks:
        hi = H[k, ra:rz].max(); lo = L[k, ra:rz].min()
        if hi <= lo: continue
        ext_h, ext_l = hi, lo
        for j5 in range(wa, wz, 5):
            h = H[k, j5:j5 + 5].max(); l = L[k, j5:j5 + 5].min(); c = C[k, j5 + 4]
            side = 0
            if h > hi and c < hi and c > lo: side = -1; stop = max(h, ext_h) + buf
            elif l < lo and c > lo and c < hi: side = 1; stop = min(l, ext_l) - buf
            ext_h = max(ext_h, h); ext_l = min(ext_l, l)
            if side:
                if trend != 'none' and _trend(d, k, j5 + 5, trend) != side: break
                jin = j5 + 5; px = O[k, jin]
                if side * (px - stop) <= 0: break
                risk = abs(px - stop)
                tg = px + side * rr * risk if rr else ((hi + lo) / 2 if tgt == 'mid' else (lo if side < 0 else hi))
                if side * (tg - px) <= 0: break
                _rec(out, k, side, px, stop, sim(d, k, jin, side, px, stop, tg, tend), jin)
                break
    return out

def follow(d, ks, fa=T(2, 0), at=T(8, 20), min_move_adr=0.15, sl_adr=0.25, tp_adr=0.5, tend=FLAT, trail_adr=None, fade=False):
    """At `at`, if the move fa->at exceeds min_move_adr*ADR, follow it (or fade). Stops/targets in ADR fractions."""
    out = []; O, C = d['O'], d['C']
    for k in ks:
        adr = d['adr'][k]
        if np.isnan(adr): continue
        mv = C[k, at - 1] - O[k, fa]
        if abs(mv) < min_move_adr * adr: continue
        side = int(np.sign(mv)) * (-1 if fade else 1); px = O[k, at]
        stop = px - side * sl_adr * adr; tg = px + side * tp_adr * adr if tp_adr else None
        _rec(out, k, side, px, stop, sim(d, k, at, side, px, stop, tg, tend, trail=(trail_adr * adr if trail_adr else None)), at)
    return out
