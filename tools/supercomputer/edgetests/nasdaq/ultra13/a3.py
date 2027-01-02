import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from grid import score, IS
import rob
R = json.load(open('g3.json')); bases = json.load(open('g3_bases.json'))
idx = {}
for P, s in R:
    if 'WSKIP' in P: P['WSKIP'] = tuple(P['WSKIP'])
# group results by base: each base followed by its variants in order; recompute grouping from file order
from g3 import variants
pos = 0
summary = {}
for B in bases:
    vs = variants(B); n = len(vs)
    grp = R[pos:pos + n]; pos += n
    b = grp[0][1]
    diffs = []
    for P, s in grp[1:]:
        ch = {k: v for k, v in P.items() if B.get(k, None) != v}
        diffs.append((json.dumps(ch, default=str), score(s), s[IS]['win%'], s[IS]['worst_day']))
        summary.setdefault(json.dumps(ch, default=str) + (' F' if B['FLAT'] else ' N'), []).append(score(s)[0] - score(b)[0])
    if bases.index(B) in (0, 1, 2, 30, 31, 32):
        print('\nBASE', {k: v for k, v in B.items()}, score(b), b[IS]['win%'], b[IS]['worst_day'])
        for d in diffs: print('   ', d)
print('\nmedian change in IS profit vs base, by variation (F=flat, N=overnight):')
rows = []
for k, v in summary.items():
    v = sorted(v); rows.append((v[len(v)//2], sum(x > 0 for x in v), len(v), k))
for r in sorted(rows, key=lambda r: -r[0]): print(f'  {r[0]:>9.0f}  better {r[1]}/{r[2]}  {r[3]}')
