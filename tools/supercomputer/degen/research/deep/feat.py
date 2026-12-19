# per (file, mint): numpy feature arrays over the PumpSwap prints (non-mayhem)
import pickle, math, collections, numpy as np, bisect
F = pickle.load(open("amm.pkl", "rb"))
def feats(L):
    n = len(L); t = np.array([r[0] for r in L]); px = np.array([r[4] for r in L]); sol = np.array([r[2] for r in L]); buy = np.array([r[1] for r in L], bool)
    k = np.zeros(n); imp = collections.deque(); prev = None
    for i in range(n):  # tourney.Coin.slip: median ln-move per SOL of the last 50 prints (sol >= 0.02)
        if prev and sol[i] >= 0.02: imp.append(abs(math.log(px[i] / prev)) / sol[i]); len(imp) > 50 and imp.popleft()
        prev = px[i]; k[i] = sorted(imp)[len(imp) // 2] if imp else 0.0
    cb = np.concatenate([[0], np.cumsum(np.where(buy, sol, 0))]); cs = np.concatenate([[0], np.cumsum(np.where(~buy, sol, 0))])
    j60 = np.searchsorted(t, t - 60, "left"); j300 = np.searchsorted(t, t - 300, "left"); j900 = np.searchsorted(t, t - 900, "left")
    b60 = cb[1:] - cb[j60]; s60 = cs[1:] - cs[j60]
    def rmax(j):
        out = np.empty(n); dq = collections.deque()
        for i in range(n):
            while dq and px[dq[-1]] <= px[i]: dq.pop()
            dq.append(i)
            while dq[0] < j[i]: dq.popleft()
            out[i] = px[dq[0]]
        return out
    nb60 = np.zeros(n, int); cnt = collections.Counter(); lo = 0  # distinct buyers in 60 s
    for i in range(n):
        while lo < i and t[lo] < t[i] - 60:
            if L[lo][1]: cnt[L[lo][5]] -= 1; cnt[L[lo][5]] or cnt.pop(L[lo][5])
            lo += 1
        if L[i][1]: cnt[L[i][5]] += 1
        nb60[i] = len(cnt)
    return {"t": t, "px": px, "k": k, "b60": b60, "s60": s60, "px60": px[j60], "hi300": rmax(j300), "hi900": rmax(j900), "nb60": nb60,
            "span": t - t[0]}
if __name__ == "__main__":
    import concurrent.futures as cf
    jobs = [(fi, m) for fi, f in enumerate(F) for m, L in f["amm"].items() if len(L) >= 30]
    def go(j): return j, feats(F[j[0]]["amm"][j[1]])
    with cf.ProcessPoolExecutor(8) as ex: out = dict(ex.map(go, jobs, chunksize=20))
    pickle.dump(out, open("feat.pkl", "wb")); print(len(out), "coin-windows")
