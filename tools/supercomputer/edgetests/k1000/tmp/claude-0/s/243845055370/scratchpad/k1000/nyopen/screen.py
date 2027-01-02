import sys, json, pickle, numpy as np, time
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen')
from run import *
G = {
 'orb': grid(dict(orm=[5, 15, 30, 60], conf=[1, 5], stop=['opp', 'mid', 20, 40], R=[None, 1, 2, 3], tend=[389, 150], filt=['none', 'tr', 'vw+ema', 'tr+vw'])),
 'vwap_pb': grid(dict(touch=['e21', 'vw'], cap=[25, 50], R=[None, 2, 3], trail=[None, 40], macd=[False, True], rsi=[False, True], trf=[False, True], maxt=[1, 3], lastbar=[24, 60])),
 'first_hour': grid(dict(T=[30, 60, 90, 120], x=[0.1, 0.2, 0.3, 0.45], stop=[30, 60, 100], R=[None, 2], trail=[None, 60], filt=['none', 'tr', 'vw+ema'], fade=[False, True])),
 'trend_day': grid(dict(T=[90, 150, 210, 270], orm=[15, 30, 60], stop=['vwap', 40, 80], R=[None, 2], trail=[None, 60], filt=['none', 'tr'])),
 'gap': grid(dict(g=[0.05, 0.15, 0.3], mode=['follow', 'fade'], delay=[0, 5, 15], confirm=[False, True], stop=[30, 60, 100], R=[None, 1, 2], filt=['none', 'tr'])),
 'level_break': grid(dict(lvl=['on', 'pd'], stop=[20, 40, 80], R=[None, 2, 4], trail=[None, 50], filt=['none', 'tr', 'vw+ema'], lastentry=[60, 180])),
 'orb_fvg': grid(dict(orm=[5, 15, 30], lvl=['top', 'mid'], buf=[2, 8], R=[None, 2, 3, 5], W=[6, 12], filt=['none', 'tr', 'ema'], trail=[None, 50])),
 'fib_drive': grid(dict(T=[30, 60], x=[0.15, 0.3], f=[0.382, 0.5, 0.618], sf=[0.786, 1.0], R=['ext', None, 2], filt=['none', 'tr', 'vw'])),
 'macd_cross': grid(dict(lastbar=[12, 24, 48], stop=[20, 40], R=[None, 2, 3], trail=[None, 40], zero=[False, True], maxt=[1, 2], filt=['ema+vw', 'ema+vw+tr'])),
 'power_hour': grid(dict(T=[300, 330, 360], x=[0, 0.2, 0.4], stop=[20, 40, 80], trail=[None, 30], filt=['none', 'tr', 'ema'])),
}
if __name__ == '__main__':
    fams = sys.argv[1:] or list(G)
    for fam in fams:
        t0 = time.time(); jobs = [(fam, p) for p in G[fam]]
        with Pool(4) as P: res = P.map(job, jobs, chunksize=4)
        rows = []; store = {}
        for i, (f, p, tr, err) in enumerate(res):
            if err: print('ERR', f, p, err); continue
            rows.append(dict(i=i, p=p, tune=ptstats(tr, 'tune'), test=ptstats(tr, 'test'), y2025=ptstats(tr, 'y2025')))
            store[i] = tr
        pickle.dump(dict(rows=rows, trades=store), open(f'/tmp/claude-0/s/243845055370/scratchpad/k1000/nyopen/scr_{fam}.pkl', 'wb'))
        rows.sort(key=lambda r: -r['tune']['calmar'])
        print(f'== {fam} {len(rows)} configs {time.time()-t0:.0f}s; top by TUNE pts/day / maxDD')
        for r in rows[:6]:
            print(' ', r['p'], '| tune', r['tune'], '| test', {k: r['test'][k] for k in ('n', 'ppd', 'dd', 'win')}, '| 25', {k: r['y2025'][k] for k in ('ppd', 'dd')})
        rows.sort(key=lambda r: -r['tune']['ppd'])
        r = rows[0]; print('  most pts/day tune:', r['p'], r['tune'], '| test', r['test'])
