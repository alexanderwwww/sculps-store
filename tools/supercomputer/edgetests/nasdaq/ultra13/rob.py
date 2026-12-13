import sys, json; sys.path.insert(0, '/tmp/claude-0/s/243845055370/scratchpad/nq/ultra13')
from grid import score, IS
ORD = {'TF': [30, 60, 120, 240], 'L': [1, 2, 3, 4, 5], 'L4': [1, 2, 3], 'L1': [1, 2, 3], 'L30': [1, 2, 3], 'X': [0.5, 0.6, 0.75, 0.9, 1.0],
       'H': [1, 2, 3], 'Q': [0.6, 0.7, 0.8], 'SWN': [None, 2, 4, 8]}
TOG = {'BRK': ['c30', 'ctf'], 'BOS': [False, True], 'SLA': [None, 0.5], 'PF': [None, 0.5], 'TRAIL': [None, 60]}
def key(P): return json.dumps(sorted(P.items(), key=lambda x: x[0]), default=str)
def analyse(R, FLAT, top=40, extra=()):
    idx = {key(P): s for P, s in R}
    out = []
    for P, s in R:
        if P.get('FLAT') != FLAT or 'err' in s: continue
        a, b, c = score(s)
        if a <= 0 or b <= 0 or c <= 0: continue
        nb = []; nb2 = []
        for k, vals in ORD.items():
            if k not in P or P[k] not in vals: continue
            j = vals.index(P[k])
            for jj in (j - 1, j + 1):
                if 0 <= jj < len(vals):
                    Q = dict(P); Q[k] = vals[jj]; q = idx.get(key(Q))
                    if q is not None: nb.append(score(q)[0])
        for k, vals in TOG.items():
            if k not in P: continue
            for v in vals:
                if v == P[k]: continue
                Q = dict(P); Q[k] = v; q = idx.get(key(Q))
                if q is not None: nb2.append(score(q)[0])
        out.append((min(nb) if nb else None, min(nb2) if nb2 else None, len(nb), P, s))
    good = [x for x in out if x[0] is not None and x[0] > 0]
    good.sort(key=lambda x: -x[0])
    print(f'FLAT={FLAT}: both-halves-positive {len(out)}, all ordered neighbours positive {len(good)}, also toggles positive {sum(1 for x in good if x[1] is not None and x[1] > 0)}')
    for mn, mn2, nn, P, s in good[:top]:
        a = s[IS]
        print(f"minN {mn:>8} minT {mn2 if mn2 is not None else 0:>8} n{nn} | IS {a['profit']:>8} {score(s)[1]:>7} {score(s)[2]:>7} tr{a['trades']:4} w{a['win%']:3} wd{a['worst_day']:>7} | " + ' '.join(f'{k}={v}' for k, v in P.items() if k not in ('FLAT', 'PFL')))
    return good
if __name__ == '__main__':
    R = json.load(open(sys.argv[1]))
    for FLAT in (True, False): analyse(R, FLAT, top=int(sys.argv[2]) if len(sys.argv) > 2 else 40)
