"""Stage 1: generate every variant's trades (2025-01 .. 2026-12-11), screen on TUNE (2026-01-01..2026-06-11) in points per contract."""
import sys, os, json, pickle, itertools, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, strats
from core import T, COST
HERE = os.path.dirname(os.path.abspath(__file__))
d = core.prep(core.build())
dates = d['dates']
def win(a, b): return [k for k in range(len(dates)) if np.datetime64(a) <= dates[k] <= np.datetime64(b)]
W = dict(tune=win('2026-01-01', '2026-06-11'), test=win('2026-06-12', '2026-12-11'), full=win('2026-01-01', '2026-12-11'), y2025=win('2025-01-01', '2025-12-31'))
KS = [k for k in range(len(dates)) if dates[k] >= np.datetime64('2025-01-01')]

def variants():
    V = []
    for retr, conf, tr, sm, tg, te in itertools.product([0.382, 0.5, 0.618], ['wick', 'limit'], ['ema1h', 'none', 'sma50d'], ['opp', 'wick'],
                                                     [('rng', 0.0), ('rng', 0.5), ('rng', 1.0), ('R', 1.0), ('R', 2.0), ('none', 0)], [T(11, 30), T(16, 55)]):
        if conf == 'limit' and sm == 'wick': continue
        V.append(('peachy', dict(retr=retr, conf=conf, trend=tr, stop_mode=sm, tgt_mode=tg[0], tgt_x=tg[1], tend=te)))
    for tr, sm, tg, te in itertools.product(['sma50d', 'ema20d', 'prevday', 'ema1h', 'none'], ['mid', 'opp'],
                                            [('rng', -0.5), ('rng', 0.0), ('rng', 1.0), ('R', 1.0), ('R', 2.0)], [T(12, 0), T(16, 55)]):
        V.append(('pat', dict(trend=tr, stop_mode=sm, tgt_mode=tg[0], tgt_x=tg[1], tend=te)))
    for st, ln, cf, sm, tg, tr in itertools.product([T(3, 0), T(8, 20), T(9, 30)], [5, 15, 30, 60], ['close', 'stop'], ['opp', 'mid'],
                                                    [('rng', 1.0), ('rng', 2.0), ('none', 0)], ['none', 'ema1h']):
        V.append(('orb_break', dict(orb_start=st, orb_len=ln, confirm=cf, stop_mode=sm, tgt_mode=tg[0], tgt_x=tg[1], trend=tr,
                                    last=st + ln + 150, tend=min(st + ln + 360, T(16, 55)))))
    for tr, tp, sl, te in itertools.product(['overnight', 'ema1h', 'prevday', 'sma50d'], [10, 20, 30, 50], [10, 20, 30, 50], [T(11, 0), T(16, 55)]):
        V.append(('tp0400', dict(trend=tr, tp=tp, sl=sl, tend=te)))
    for rz, sm, tx, tr, la in itertools.product([T(2, 0), T(3, 0)], ['mid', 'opp'], [0.5, 1.0, 2.0], ['none', 'ema1h'], [T(8, 0), T(11, 0)]):
        V.append(('range_break', dict(rz=rz, stop_mode=sm, tgt_x=tx, trend=tr, last=la)))
    for (ra, rz, wa, wz), tg, tr in itertools.product([(T(18), T(2), T(2), T(8)), (T(2), T(8, 20), T(8, 20), T(11)), (T(18), T(2), T(8, 20), T(11))],
                                                      [('mid', None), ('opp', None), ('mid', 1.0), ('mid', 2.0)], ['none', 'ema1h']):
        V.append(('sweep_fade', dict(ra=ra, rz=rz, wa=wa, wz=wz, tgt=tg[0], rr=tg[1], trend=tr, tend=min(wz + 180, T(16, 55)))))
    for fa, at, mm, sl, tp, fd in itertools.product([T(18), T(2)], [T(8, 20), T(9, 30)], [0.1, 0.2, 0.3], [0.15, 0.25, 0.4], [0.3, 0.5, None], [False, True]):
        V.append(('follow', dict(fa=fa, at=at, min_move_adr=mm, sl_adr=sl, tp_adr=tp, fade=fd, trail_adr=(0.3 if tp is None else None))))
    return V

def stats(tr, ks):
    s = set(ks); x = [t for t in tr if t['k'] in s]
    p = np.array([t['pnl'] - COST for t in x]) if x else np.zeros(0)
    eq = np.cumsum(p) if len(p) else np.zeros(1)
    dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq])) if len(p) else 0.0
    return dict(n=len(x), win=round(100 * float(np.mean(p > 0)), 1) if len(p) else 0, pts=round(float(p.sum()), 1),
                ppd=round(float(p.sum()) / len(ks), 3), dd=round(dd, 1), mae=round(float(min([t['mae'] for t in x], default=0)), 1),
                risk=round(float(np.median([t['risk'] for t in x])) if x else 0, 2))

def job(v):
    name, p = v
    tr = getattr(strats, name)(d, KS, **p)
    return name, p, tr, {w: stats(tr, ks) for w, ks in W.items()}

if __name__ == '__main__':
    V = variants(); print(len(V), 'variants', flush=True)
    with Pool(os.cpu_count()) as pool: R = pool.map(job, V, chunksize=4)
    pickle.dump(R, open(HERE + '/stage1.pkl', 'wb'))
    rows = [dict(name=n, p=p, **{w: s for w, s in st.items()}) for n, p, tr, st in R]
    json.dump(rows, open(HERE + '/stage1.json', 'w'))
    for fam in sorted(set(r['name'] for r in rows)):
        rr = sorted([r for r in rows if r['name'] == fam], key=lambda r: -r['tune']['ppd'])[:6]
        print('==', fam)
        for r in rr: print({k: v for k, v in r['p'].items()}, 'TUNE', r['tune'], 'TEST', r['test'])
