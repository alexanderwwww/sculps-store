import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from grid import score, IS
R = json.load(open(sys.argv[1]))
R = [(P, s) for P, s in R if 'err' not in s]
print('errors:', sum(1 for P,s in json.load(open(sys.argv[1])) if 'err' in s))
for FLAT in (False, True):
    sub = [(P, s) for P, s in R if P['FLAT'] == FLAT]
    both = [(P, s) for P, s in sub if score(s)[1] > 0 and score(s)[2] > 0]
    print(f'\n=== FLAT={FLAT}: {len(sub)} runs, IS>0: {sum(score(s)[0]>0 for P,s in sub)}, both halves>0: {len(both)}')
    both.sort(key=lambda x: -score(x[1])[0])
    for P, s in both[:40]:
        a = s[IS]
        print(f"{a['profit']:>9} {score(s)[1]:>8} {score(s)[2]:>8} tr{a['trades']:4} w{a['win%']:3} wd{a['worst_day']:>7} | " + ' '.join(f'{k}={v}' for k, v in P.items() if k not in ('FLAT',)))
    # by signal family: share positive
    from collections import defaultdict
    fam = defaultdict(list)
    for P, s in sub: fam[(P['SIG'], P.get('TF'), P['H'], P['SL'])].append(score(s)[0])
    print('family (SIG,TF,H,SL): n, share IS>0, median IS')
    for key in sorted(fam, key=lambda k: str(k)):
        v = sorted(fam[key]); print('  ', key, len(v), round(sum(x > 0 for x in v) / len(v), 2), v[len(v)//2])
