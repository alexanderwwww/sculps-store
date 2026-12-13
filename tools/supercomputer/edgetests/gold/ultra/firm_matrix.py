"""
Run gold strategy files across every direct-funded firm plan in harness_firms.FIRMS.  Alex, 12 Dec 2026.

  python3 -I firm_matrix.py                      # every *.py here that defines make( and BEST, + example_wednesday/example_stop
  python3 -I firm_matrix.py a.py b.py            # only these strategy files (each exposes make(**BEST) or make())
  options: --gold yes|all (default all)  --firm <text>  --jobs 4  --out firm_matrix_out  --noharsh

Each strategy runs on each firm in the 'main' case (profits withdrawn: room never grows, no lock), the 'lock' case (the
firm's own lock) and, for intraday-trailing firms, 'harsh' (main case with the favourable extreme of every bar first).
A strategy that sizes from ctx.room is given MAXM = the firm's max micros and scales by itself. A fixed-size strategy is
run at its own size, at the firm's max micros, and at the largest size with zero burns (binary search).
Writes <out>.json (all rows) and <out>.txt (the printed tables).
"""
import os, sys, re, glob, json, inspect, importlib.util, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import harness as H
import harness_firms as F

SIZE_NAMES = ('SIZE', 'FIXED', 'FIX', 'QTY', 'MICROS')
_MODS = {}; _DATA = None


def discover():
    out = []
    for p in sorted(glob.glob(os.path.join(HERE, '*.py'))):
        b = os.path.basename(p)
        if b in ('harness.py', 'harness_firms.py', 'firm_matrix.py'): continue
        s = open(p).read()
        if 'def make(' in s and re.search(r'^BEST\s*=', s, re.M): out.append(p)
    for b in ('example_wednesday.py', 'example_stop.py'):
        p = os.path.join(HERE, b)
        if os.path.exists(p) and p not in out: out.append(p)
    return out


def load(path):
    path = os.path.abspath(path)
    if path in _MODS: return _MODS[path]
    d = os.path.dirname(path)
    if d not in sys.path: sys.path.insert(0, d)
    name = 'strat_' + re.sub(r'\W', '_', os.path.basename(path)[:-3])
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    _MODS[path] = m
    return m


def data():
    global _DATA
    if _DATA is None: _DATA = H.Data()
    return _DATA


def base_params(m):
    return dict(getattr(m, 'BEST', None) or {})


def accepts(m, key):
    try: sig = inspect.signature(m.make)
    except (TypeError, ValueError): return False
    ps = sig.parameters
    return key in ps or any(p.kind == p.VAR_KEYWORD for p in ps.values())


def build(m, extra):
    kw = base_params(m)
    for k, v in extra.items():
        if accepts(m, k): kw[k] = v
    return m.make(**kw)


def size_param(m):
    try: ps = inspect.signature(m.make).parameters
    except (TypeError, ValueError): return None
    best = base_params(m)
    for n in SIZE_NAMES:
        if n in ps:
            v = best.get(n, ps[n].default)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0: return n, int(v)
    return None


def used_micros(res):
    return max([t['max'] for t in res['trips']] or [0])


def probe(path):
    """room-sized or fixed? same strategy with 10x the room and 10x the cap."""
    m = load(path); D = data()
    a = F.backtest_firm(build(m, {'MAXM': 40}), D, dd='eod', room=2000, max_micro=40, burn_pause=False)
    b = F.backtest_firm(build(m, {'MAXM': 400}), D, dd='eod', room=20000, max_micro=400, burn_pause=False)
    ua, ub = used_micros(a), used_micros(b)
    return {'room_sized': ub > ua, 'used_2k': ua, 'used_20k': ub, 'size_param': size_param(m)}


def run_one(path, extra, fi, case, params):
    m = load(path); f = F.FIRMS[fi]
    res = F.backtest_firm(build(m, extra), data(), **params)
    s = H.stats(res)
    A = s.get('ALL Jul25-Dec26', {}); O = s.get('OOS last 6 months', {})
    days = res['daily']; prof = sum(v for v in days.values() if v > 0)
    best_day = max(days.values()) if days else 0
    tot = A.get('profit', 0)
    c = F.cost(f, A.get('burns', 0))
    return {
        'firm': f['firm'], 'plan': f['plan'], 'gold': f['gold'], 'tv': f['tv'], 'bots': f['bots'], 'case': case,
        'strategy': os.path.basename(path)[:-3], 'variant': ','.join(f'{k}={v}' for k, v in extra.items()) or '-',
        'max_allowed': f['p']['max_micro'], 'used': used_micros(res),
        'profit': tot, 'per_week': A.get('per_week', 0), 'oos': O.get('profit', 0), 'oos_burns': O.get('burns', 0),
        'burns': A.get('burns', 0), 'burn_why': sorted(set(res['burn_why'])), 'worst_day': A.get('worst_day', 0),
        'trades': A.get('trades', 0), 'best_day_pct': round(100 * best_day / tot) if tot > 0 else None,
        'cost': None if c is None else round(c), 'net': None if c is None else round(tot - c),
    }


def search_zero_burn(path, sp, fi, case, params, lo=1):
    """largest fixed size with zero burns over ALL (binary search, then the row at that size)."""
    name = sp[0]; hi = F.FIRMS[fi]['p']['max_micro']
    def burns(n):
        return run_one(path, {name: n}, fi, case, params)['burns']
    if burns(lo) > 0:
        r = run_one(path, {name: lo}, fi, case, params); r['variant'] = f'{name}=1 still burns: none'; return r
    a, b = lo, hi
    while a < b:
        mid = (a + b + 1) // 2
        if burns(mid) == 0: a = mid
        else: b = mid - 1
    r = run_one(path, {name: a}, fi, case, params); r['variant'] = f'{name}={a} (largest 0-burn)'
    return r


def _job(j):
    kind, path, extra, fi, case, params, sp = j
    if kind == 'run': return run_one(path, extra, fi, case, params)
    return search_zero_burn(path, sp, fi, case, params)


def jobs_for(path, info, firm_idx, harsh=True):
    out = []
    for fi in firm_idx:
        f = F.FIRMS[fi]; mx = f['p']['max_micro']
        cs = F.cases(f)
        if harsh and f['p']['dd'] == 'intraday':
            q = dict(f['p']); q['intrabar'] = 'harsh'; cs.append(('harsh', q))
        for case, params in cs:
            if info['room_sized'] or not info['size_param']:
                out.append(('run', path, {'MAXM': mx}, fi, case, params, None))
            else:
                n, own = info['size_param']
                out.append(('run', path, {n: own}, fi, case, params, None))
                out.append(('run', path, {n: mx}, fi, case, params, None))
                out.append(('search', path, {}, fi, case, params, info['size_param']))
    return out


def fmt_money(v):
    return '      n/a' if v is None else f'{v:>+9,}'


def table(rows, title):
    hdr = (f"{'firm':15} {'plan':30} {'gold':4} {'case':5} {'strategy':22} {'variant':26} {'max':>4} {'used':>4} "
           f"{'profit ALL':>11} {'/week':>7} {'OOS 6m':>10} {'burns':>5} {'worst day':>9} {'best%':>5} {'net-cost':>10}")
    lines = [f'== {title}', hdr, '-' * len(hdr)]
    for r in rows:
        bd = '' if r['best_day_pct'] is None else f"{r['best_day_pct']}%"
        lines.append(f"{r['firm'][:15]:15} {r['plan'][:30]:30} {r['gold'][:4]:4} {r['case']:5} {r['strategy'][:22]:22} "
                     f"{r['variant'][:26]:26} {r['max_allowed']:>4} {r['used']:>4} {r['profit']:>+11,} {r['per_week']:>+7,} "
                     f"{r['oos']:>+10,} {r['burns']:>5} {r['worst_day']:>+9,} {bd:>5} {fmt_money(r['net'])}")
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--gold', default='all', choices=('yes', 'all'))
    ap.add_argument('--firm', default=None)
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--out', default=os.path.join(HERE, 'firm_matrix_out'))
    ap.add_argument('--noharsh', action='store_true')
    a = ap.parse_args()
    files = [os.path.abspath(p) for p in a.files] or discover()
    fidx = [i for i, f in enumerate(F.FIRMS)
            if (a.gold == 'all' or f['gold'] == 'yes') and (not a.firm or a.firm.lower() in (f['firm'] + ' ' + f['plan']).lower())]
    out = []
    print('strategy files:'); infos = {}
    for p in files:
        try:
            infos[p] = probe(p)
        except Exception as e:
            print(f'  SKIP {p}: {type(e).__name__}: {e}'); continue
        i = infos[p]
        print(f"  {os.path.basename(p):28} {'room-sized' if i['room_sized'] else 'FIXED size ' + str(i['size_param'])}"
              f"  (max used: {i['used_2k']} micros at $2k room, {i['used_20k']} at $20k)")
    jobs = []
    for p, i in infos.items(): jobs += jobs_for(p, i, fidx, harsh=not a.noharsh)
    print(f'{len(jobs)} runs on {len(fidx)} firm plans ...', flush=True)
    if a.jobs > 1:
        import multiprocessing as mp
        with mp.get_context('fork').Pool(a.jobs) as pool: rows = pool.map(_job, jobs, chunksize=4)
    else:
        rows = [_job(j) for j in jobs]
    order = {(F.FIRMS[i]['firm'], F.FIRMS[i]['plan']): n for n, i in enumerate(fidx)}
    corder = {'main': 0, 'lock': 1, 'harsh': 2}
    rows.sort(key=lambda r: (order[(r['firm'], r['plan'])], corder[r['case']], r['strategy'], r['variant']))
    txt = [table(rows, 'ALL ROWS (profit/burns/worst day over ALL Jul25-Dec26; OOS = last 6 months; net-cost = profit - price x (1+burns) - monthly fees)')]
    # best burn-free strategy per firm plan, main case
    best = []
    for key in order:
        cand = [r for r in rows if (r['firm'], r['plan']) == key and r['case'] == 'main' and r['burns'] == 0]
        if cand: best.append(max(cand, key=lambda r: r['profit']))
        else:
            allr = [r for r in rows if (r['firm'], r['plan']) == key and r['case'] == 'main']
            if allr:
                r = dict(min(allr, key=lambda r: (r['burns'], -r['profit']))); r['variant'] += ' [NO 0-burn run]'; best.append(r)
    best.sort(key=lambda r: (r['burns'] > 0, -r['profit']))
    txt.append(table(best, 'BEST BURN-FREE STRATEGY PER FIRM PLAN (main case: profits withdrawn, no lock), sorted by profit'))
    lk = []
    for key in order:
        cand = [r for r in rows if (r['firm'], r['plan']) == key and r['case'] == 'lock' and r['burns'] == 0]
        if cand: lk.append(max(cand, key=lambda r: r['profit']))
    lk.sort(key=lambda r: -r['profit'])
    txt.append(table(lk, "BEST BURN-FREE PER FIRM PLAN, LOCK case (firm's own lock, profits left in)"))
    clean = [r for r in rows if r['case'] == 'main' and r['burns'] == 0 and r['profit'] > 0]
    if clean:
        big = max(clean, key=lambda r: (r['used'], r['profit'])); top = max(clean, key=lambda r: r['profit'])
        gy = [r for r in clean if r['gold'] == 'yes']
        txt.append('== VERDICT (main case, zero burns, profit > 0)')
        txt.append(f"  biggest size actually used without a burn: {big['firm']} {big['plan']} - {big['strategy']} {big['variant']}: "
                   f"{big['used']} micros of {big['max_allowed']}, profit {big['profit']:+,}")
        txt.append(f"  most profit without a burn: {top['firm']} {top['plan']} - {top['strategy']} {top['variant']}: "
                   f"{top['profit']:+,} ({top['per_week']:+,}/wk, OOS {top['oos']:+,}, {top['used']} micros)")
        for lab, sub in (('TradingView = yes', [r for r in clean if r['tv'] == 'yes']),
                         ('bots not banned', [r for r in clean if r['bots'] not in ('BANNED', 'restricted')]),
                         ('flat every day (no overnight firm)', [r for r in clean if F.FIRMS[[i for i, f in enumerate(F.FIRMS) if (f['firm'], f['plan']) == (r['firm'], r['plan'])][0]]['p'].get('flat_at') is not None])):
            if sub:
                t3 = max(sub, key=lambda r: r['profit'])
                txt.append(f"  most profit without a burn, {lab}: {t3['firm']} {t3['plan']} - {t3['strategy']} {t3['variant']}: "
                           f"{t3['profit']:+,} ({t3['per_week']:+,}/wk, OOS {t3['oos']:+,}, {t3['used']} micros of {t3['max_allowed']})")
        if gy:
            t2 = max(gy, key=lambda r: r['profit'])
            txt.append(f"  most profit without a burn, gold CONFIRMED firms only: {t2['firm']} {t2['plan']} - {t2['strategy']} "
                       f"{t2['variant']}: {t2['profit']:+,} ({t2['per_week']:+,}/wk, OOS {t2['oos']:+,}, {t2['used']} micros)")
    s = '\n\n'.join(txt)
    print(s)
    open(a.out + '.txt', 'w').write(s + '\n')
    json.dump({'files': files, 'probe': {os.path.basename(k): v for k, v in infos.items()}, 'rows': rows},
              open(a.out + '.json', 'w'), indent=1, default=str)
    print(f'\nwrote {a.out}.txt and {a.out}.json')


if __name__ == '__main__':
    main()
