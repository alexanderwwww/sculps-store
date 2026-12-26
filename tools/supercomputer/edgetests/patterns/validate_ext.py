# Independent re-check of the best pattern cells on DIFFERENT data (Yahoo futures NQ=F / GC=F):
#   - 2h/4h/8h/12h cells: hourly bars Jul 2024 .. Dec 2026, bars anchored 18:00 NY, outcome on the hourly path
#     (stop first when TP and SL fall in the same hour). Periods: EXT = before 2025-07-01 (never seen), IS, OOS.
#   - 1d cells: daily bars 2000 .. 2026 (stop first when both inside the same day). EXT = 2000-09 .. 2025-06.
import sys, json, glob, numpy as np, talib, datetime as dt
from zoneinfo import ZoneInfo
sys.path.insert(0, '.')
exec(open('study.py').read().split("def run(args)")[0])          # custom(), swings(), constants
NY = ZoneInfo('America/New_York'); Y = 'yahoo/'; TRADES = None
def yload(sym, iv):
    d = json.load(open(f'{Y}{sym}_{iv}.json'))['chart']['result'][0]; q = d['indicators']['quote'][0]
    rows = [(t, o, h, l, c) for t, o, h, l, c in zip(d['timestamp'], q['open'], q['high'], q['low'], q['close']) if None not in (o, h, l, c)]
    return np.array(rows, float)
def agg(rows, hours):
    out = {}; order = []
    for t, o, h, l, c in rows:
        x = dt.datetime.fromtimestamp(t, NY); m = (x.hour - 18) % 24                 # hours since 18:00
        sess = (x + dt.timedelta(hours=6)).date()                                       # trading date
        k = (sess, m // hours)
        if k not in out: out[k] = [t, o, h, l, c, sess]; order.append(k)
        else: b = out[k]; b[2] = max(b[2], h); b[3] = min(b[3], l); b[4] = c
    return [out[k] for k in order]
def period(dd):
    s = dd.isoformat()
    return 'EXT' if s < '2025-07-01' else ('IS' if s <= '2026-06-11' else 'OOS')
def evaluate(inst, tf, cells):
    sym = 'NQ' if inst == 'nq' else 'GC'
    if tf == '1d':
        R = yload(sym, '1d'); B = [[t, o, h, l, c, dt.datetime.fromtimestamp(t, dt.UTC).date()] for t, o, h, l, c in R]
        path = None
    else:
        H1 = yload(sym, '1h'); B = agg(H1, {'2h': 2, '4h': 4, '8h': 8, '12h': 12}[tf]); path = H1
    t = np.array([b[0] for b in B]); o, h, l, c = [np.array([b[k] for b in B]) for k in (1, 2, 3, 4)]
    dates = [b[5] for b in B]
    atr = talib.ATR(h, l, c, 14); ema = talib.EMA(c, 20)
    trend = np.where((c > ema) & (ema > np.roll(ema, 5)), 1, np.where((c < ema) & (ema < np.roll(ema, 5)), -1, 0))
    # htf: daily close vs EMA20 of the last CLOSED session (daily built from the same source)
    htf = np.zeros(len(c), int)
    if tf != '1d':
        D = agg(path, 24); dc = np.array([x[4] for x in D]); de = talib.EMA(dc, 20); dd = [x[5] for x in D]
        idx = {d: k for k, d in enumerate(dd)}
        for i, d0 in enumerate(dates):
            k = idx.get(d0, 0) - 1
            if k >= 0 and not np.isnan(de[k]): htf[i] = 1 if dc[k] > de[k] else -1
    hours = np.array([dt.datetime.fromtimestamp(x, NY).hour + dt.datetime.fromtimestamp(x, NY).minute / 60 for x in t])
    sig = {n[3:]: np.sign(getattr(talib, n)(o, h, l, c)).astype(int) for n in talib.get_function_groups()['Pattern Recognition']}
    sig.update(custom(o, h, l, c, atr, ema))
    cost = COST_PTS[inst]; res = []
    pt = path[:, 0] if path is not None else None
    for cell in cells:
        s = sig[cell['pat']]; H, tp, sl = cell['H'], cell['tp'], cell['sl']
        rows = {'EXT': [], 'IS': [], 'OOS': []}
        for i in np.nonzero(s)[0]:
            if i + 1 >= len(c) or np.isnan(atr[i]): continue
            d = int(s[i]) * (1 if cell['mode'] == 'with' else -1); f = cell['filt']
            if f in ('trend', 'rth_trend') and trend[i] != d: continue
            if f == 'counter' and trend[i] != -d: continue
            if f == 'htf' and htf[i] != d: continue
            x = o[i + 1]; TP = tp * atr[i]; SL = sl * atr[i]
            if path is None:
                seg = range(i + 1, min(len(c), i + 1 + H)); HH = h; LL = l; CC = c
            else:
                a = np.searchsorted(pt, t[i + 1]); e = np.searchsorted(pt, t[min(len(t) - 1, i + 1 + H)]) if i + 1 + H < len(t) else len(pt)
                seg = range(a, e); HH = path[:, 2]; LL = path[:, 3]; CC = path[:, 4]
            g = None; last = None
            for j in seg:
                up = (HH[j] - x) * d if d > 0 else (x - LL[j]); dn = (x - LL[j]) if d > 0 else (HH[j] - x)
                last = (CC[j] - x) * d
                if dn >= SL: g = -SL; break
                if up >= TP: g = TP; break
            if g is None:
                if last is None: continue
                g = last
            rows[period(dates[i])].append(g - cost)
            if TRADES is not None:
                ex_t = (path[j, 0] if path is not None else t[j]) if g is not None else None
                TRADES.append(dict(rule=cell.get('name', cell['pat']), inst=inst, t_in=float(t[i + 1]), t_out=float(ex_t if ex_t is not None else t[i + 1]), d=d,
                                   pts=float(g - cost), sl_pts=float(SL), per=period(dates[i]), day=dates[i].isoformat()))
        st = {p: (dict(n=len(v), win=round(100 * np.mean(np.array(v) > 0), 1), exp=round(float(np.mean(v)) * PT[inst], 1)) if v else None) for p, v in rows.items()}
        res.append(dict(cell, yahoo=st))
    return res
if __name__ == '__main__':
    cand = json.load(open('results/candidates.json'))
    by = {}
    for c in cand: by.setdefault((c['inst'], c['tf']), []).append(c)
    out = []
    for (inst, tf), cs in sorted(by.items()):
        if tf in ('15m', '30m', '1h'): continue
        out += evaluate(inst, tf, cs)
    json.dump(out, open('results/validate_ext.json', 'w'))
    for r in out:
        y = r['yahoo']; f = lambda s: f"n{s['n']} {s['win']}% ${s['exp']}" if s else '-'
        print(r['inst'], r['tf'], r['pat'], r['filt'], r['mode'], f"H{r['H']} tp{r['tp']} sl{r['sl']}", '| duka IS', r['dIS'], 'OOS', r['dOOS'], '| yahoo EXT', f(y['EXT']), '| IS', f(y['IS']), '| OOS', f(y['OOS']))
