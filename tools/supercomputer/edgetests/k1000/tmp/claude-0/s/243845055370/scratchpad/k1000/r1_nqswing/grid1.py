# Stage 1: signal x stop x trail x hold x re-entry at a fixed 10 micro, rule 42, Lucid-compliant flat 16:45 (FLAT=1),
# no account limits. Ranked on TUNE (2026-01-01..06-11) only. Saves stage1.json.
import sys, json, itertools, time, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/k1000/r1_nqswing'); sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/patterns/lib')
import eng, sig
from multiprocessing import Pool
eng.ACCT['BIG'] = dict(start=1e7, room=1e6, lock=2e7, dll0=1e9, sw=0., tgt=0., cons=0., maxq=1000)
I = 'nq'
SIGS = {}
def add(name, f, *a, **k): SIGS[name] = (f, a, k)
for s in (1, 2, 3):
    add(f'piv1h4h_s{s}_NY', sig.f_piv_break, I, '1h', '4h', s, hours=(600, 960))
    add(f'piv1h4h_s{s}_24h', sig.f_piv_break, I, '1h', '4h', s)
add('piv2h4h_s2', sig.f_piv_break, I, '2h', '4h', 2)
add('piv4h4h_s2', sig.f_piv_break, I, '4h', '4h', 2)
add('piv15m4h_s2_NY', sig.f_piv_break, I, '15m', '4h', 2, hours=(585, 960))
add('piv1h1d_s1', sig.f_piv_break, I, '1h', '1d', 1)
add('piv1h1h_s3_NY', sig.f_piv_break, I, '1h', '1h', 3, hours=(600, 960))
add('pdhl1h', sig.f_pdhl, I, '1h'); add('pdhl4h', sig.f_pdhl, I, '4h')
for N in (10, 20, 40): add(f'donch4h_{N}', sig.f_donch, I, '4h', N)
for N in (24, 48): add(f'donch1h_{N}', sig.f_donch, I, '1h', N)
add('ema4h_9_21', sig.f_ema, I, '4h', 9, 21); add('ema4h_20_50', sig.f_ema, I, '4h', 20, 50)
add('ema2h_9_21', sig.f_ema, I, '2h', 9, 21); add('ema1d_5_20', sig.f_ema, I, '1d', 5, 20)
add('st4h_2', sig.f_supertrend, I, '4h', 10, 2.0); add('st4h_3', sig.f_supertrend, I, '4h', 10, 3.0)
add('st2h_3', sig.f_supertrend, I, '2h', 10, 3.0); add('st1d_2', sig.f_supertrend, I, '1d', 10, 2.0)
for N in (6, 12, 30): add(f'mom4h_{N}', sig.f_tsmom, I, '4h', N)
add('mom4h_12_t1', sig.f_tsmom, I, '4h', 12, 1.0)
add('mom1d_5', sig.f_tsmom, I, '1d', 5); add('mom1d_10', sig.f_tsmom, I, '1d', 10)
add('kel2h_1', sig.f_keltner, I, '2h', 20, 1.0); add('kel2h_1.5', sig.f_keltner, I, '2h', 20, 1.5); add('kel4h_1', sig.f_keltner, I, '4h', 20, 1.0)
add('dstruct_s1', sig.f_daily_struct, I, 1); add('dstruct_s2', sig.f_daily_struct, I, 2)
FILT = {'piv1h4h_s2_NY': 'dema20', 'donch4h_20': 'dema20', 'st4h_3': 'dema20', 'piv1h4h_s2_24h': 'dema20'}

def build(name):
    f, a, k = SIGS[name]; return f(*a, **k)

STOPS = [('fix', 40), ('fix', 60), ('fix', 100), ('fix', 150), ('atr', 0.25), ('atr', 0.4), ('atr', 0.6)]
TRAILS = [(0, 0), (100, 100), (200, 200), (300, 300), (100, 150), (150, 75)]
HDS = [1, 2, 3, 5]
RE = [0, 1]
G = {}
def init():
    global G
    dema = sig.daily_ema_state(I, 20)
    for n in SIGS:
        st, pu = build(n); G[n] = (st, pu)
        if n in FILT:
            G[n + '+dema'] = (sig.f_filter(st, dema), sig.f_filter(pu, dema))
    for s in STOPS: G[s] = sig.stop_pts(I, *s)

def job(args):
    n, s, tr, hd, re = args
    st, pu = G[n]; sl = G[s]
    P = dict(QFIX=10, TRA=tr[0], TR=tr[1], HD=hd, FLAT=1, REENT=re)
    r = eng.evaluate(I, st, sl, P, 'BIG', 'tune', pul=pu)
    return dict(sig=n, stop=list(s), trail=list(tr), hd=hd, re=re, tune=r['per_day'], dd=r['maxdd'], test=float(eng.evaluate(I, st, sl, P, 'BIG', 'test', pul=pu)['per_day']), tr=r['trades'], win=r['win'], wd=r['worst_day'], bd=r['best_day'])

if __name__ == '__main__':
    t0 = time.time(); init(); print('signals', len(G), time.time() - t0, flush=True)
    names = [k for k in G if isinstance(k, str)]
    jobs = list(itertools.product(names, STOPS, TRAILS, HDS, RE))
    print('jobs', len(jobs), flush=True)
    with Pool(4) as p: out = p.map(job, jobs, chunksize=50)
    for o in out:
        for k in ('tune', 'win', 'wd', 'bd', 'dd', 'test'): o[k] = float(o[k])
    out.sort(key=lambda r: -r['tune'])
    json.dump(out, open('/tmp/claude-0/s/243845055370/scratchpad/k1000/r1_nqswing/stage1.json', 'w'))
    print('done', time.time() - t0)
    for r in out[:10]: print(r)
    print('--- best tune per_day / maxDD ratio (need >=0.5 for 50K, >=0.2 for 150K at the size that makes $1000/day)')
    for r in sorted(out, key=lambda r: -r['tune'] / max(r['dd'], 1))[:25]:
        print(f"{r['sig']:22} tune {r['tune']:+6.0f}/d dd {r['dd']:7.0f} ratio {r['tune']/max(r['dd'],1):.3f} | test {r['test']:+6.0f}/d | tr {r['tr']} stop {r['stop']} trail {r['trail']} hd {r['hd']} re {r['re']}")
    # best per signal
    seen = set()
    print('--- best per signal')
    for r in out:
        if r['sig'] in seen: continue
        seen.add(r['sig']); print(f"{r['sig']:22} {r['tune']:+8.0f}/day tr {r['tr']} win {r['win']:.0f} stop {r['stop']} trail {r['trail']} hd {r['hd']} re {r['re']}")
