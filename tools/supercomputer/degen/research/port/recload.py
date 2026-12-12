# Unbiased check: every PumpSwap (amm) coin in the chain recordings -> 1m candles in the same format as bt.load()
import gzip, json, sys, time, pickle, collections
import numpy as np
def read(fn):
    T = collections.defaultdict(list); G = {}; sol = 140.0
    with gzip.open(fn, "rt") as f:
        while True:
            try: line = f.readline()
            except (EOFError, OSError): break
            if not line: break
            try: a = json.loads(line)
            except Exception: continue
            if a[0] == "T" and a[10] == 1 and a[6] > 0: T[a[2]].append((a[1], a[6] * sol, a[4] * sol))
            elif a[0] == "G": G[a[2]] = a[1]
            elif a[0] == "S": sol = a[2]
    return T, G
def build(T, G, tag):
    P = {}
    for m, L in T.items():
        if len(L) < 60: continue
        L.sort(); t = np.array([x[0] for x in L]); px = np.array([x[1] for x in L]); v = np.array([x[2] for x in L])
        t0 = int(t[0] // 60 * 60); n = int((t[-1] - t0) // 60) + 1
        if n < 20: continue
        k = ((t - t0) // 60).astype(int)
        O = np.full(n, np.nan); H = O.copy(); Lo = O.copy(); C = O.copy(); V = np.zeros(n)
        for i in range(n):
            pass
        first = np.r_[True, k[1:] != k[:-1]]; last = np.r_[k[1:] != k[:-1], True]
        O[k[first]] = px[first]; C[k[last]] = px[last]
        np.maximum.at(H, k, px) if False else None
        H[:] = -np.inf; Lo[:] = np.inf
        np.maximum.at(H, k, px); np.minimum.at(Lo, k, px); np.add.at(V, k, v)
        for i in range(n):
            if np.isnan(C[i]): O[i] = H[i] = Lo[i] = C[i] = C[i - 1]
        O[1:] = C[:-1]; H = np.maximum(H, np.maximum(O, C)); Lo = np.minimum(Lo, np.minimum(O, C))
        g = G.get(m); created = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(g if g else 0))
        P[tag + m] = dict(t=t0 + 60 * np.arange(n), o=O, h=H, l=Lo, c=C, v=V, name=m[:6], created=created, supply=1e9,
                          solres_now=0, pnow=C[-1], first_ts=t0, ticks=(t, px))
    return P
if __name__ == "__main__":
    P = {}
    for fn, tag in (("/home/user/degen-rec/rec1.jsonl.gz", "r1:"), ("/home/user/degen-rec/rec2-outside.jsonl.gz", "r2:")):
        T, G = read(fn); P.update(build(T, G, tag)); print(fn, len(T), len(G), flush=True)
    pickle.dump(P, open("rec_P.pkl", "wb")); print("coins", len(P))
