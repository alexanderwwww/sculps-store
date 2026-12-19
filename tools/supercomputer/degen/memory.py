#!/usr/bin/env python3
"""Muscle memory (Alex 25 Nov 09:50: "what made you win and lose, just be a muscle memory, that's a real brain").

Every closed trade (paper, replay, live) is remembered as the picture of the coin at the entry (a feature vector read from
the journal's "in") and how it ended (net after cost). Before a new entry, the engine asks: "the 15 times I saw a chart most
like this one, how did they end?" If those neighbours lost on average, the entry is refused. Every close teaches it again.

  python3 degen/memory.py --build J1.jsonl [J2 ...]       -> memory.jsonl (the remembered trades)
  python3 degen/memory.py --eval TRAIN.jsonl... -- TEST.jsonl...   honest test: remember TRAIN, gate TEST, compare
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
MEM = os.environ.get("DEGEN_MEMORY", os.path.join(HERE, "memory.jsonl"))
K = 15

def vec(i):
    """The picture of the coin at the entry, from a journal 'in' dict (missing values -> neutral)."""
    d = i.get("dip") or {}
    g = lambda k, z=0.0: (i.get(k) if isinstance(i.get(k), (int, float)) else z)
    return [g("from_hi5m"), g("ret60"), g("buy_share60", 0.5), max(-20, min(20, g("net60_sol"))) / 5,
            math.log1p(max(0, g("buyers120"))), math.log10(max(1000, g("mc_usd", 30000))),
            math.log1p(max(0, d.get("vol60") or 0)), max(-20, min(20, d.get("net60") or 0)) / 5,
            g("prog", 0.5), 1.0 if i.get("src") == "amm" else 0.0,
            # inspector 25 Nov: the holder read fails (429) on most entries; the placeholder 0.15 filled 408 of 443 rows, so the few
            # real reads sat 3+ sd away and decided every neighbour search. Unknown stays None and is left out of the distance.
            g("top10_chain") if isinstance(i.get("top10_chain"), (int, float)) and i["top10_chain"] >= 0 else None]

def trades(paths):
    for p in paths:
        try:
            for l in open(p):
                try: r = json.loads(l)
                except ValueError: continue
                if r.get("event") == "trade" and isinstance(r.get("in"), dict) and r.get("net") is not None and not r.get("blind"): yield r  # round 10: a blind close is no outcome
        except OSError: pass

class Memory:
    def __init__(s, rows=None):
        s.X, s.y = [], []
        for x, y in (rows or []): s.add(x, y)
        s._fit()
    @classmethod
    def load(cls, path=MEM):
        rows = []
        try:
            for l in open(path):
                try: r = json.loads(l); rows.append((r["x"], r["net"]))
                except (ValueError, KeyError): pass
        except OSError: pass
        return cls(rows)
    def add(s, x, y): s.X.append(list(x)); s.y.append(float(y))
    def _fit(s):
        n = len(s.X); m = len(s.X[0]) if n else 0; s.mu, s.sd = [], []
        for j in range(m):  # None = unknown (not measured): left out of the mean, the spread and the distance
            v = [r[j] for r in s.X if r[j] is not None]; mu = sum(v) / len(v) if v else 0.0
            s.mu.append(mu); s.sd.append(max(1e-6, math.sqrt(sum((a - mu) ** 2 for a in v) / len(v))) if v else 1.0)
        s.Z = [s._z(r) for r in s.X]
    def _z(s, x): return [None if x[j] is None else (x[j] - s.mu[j]) / s.sd[j] for j in range(len(s.mu))]
    @staticmethod
    def _d2(a, b):
        """Squared distance over the dimensions both know, scaled to the full count (so a missing one neither helps nor hurts)."""
        sh = [(p - q) ** 2 for p, q in zip(a, b) if p is not None and q is not None]
        return sum(sh) * len(a) / len(sh) if sh else float("inf")
    def learn(s, x, y, path=None):
        s.add(x, y); s._fit()
        if path:
            with open(path, "a") as f: f.write(json.dumps({"x": x, "net": y}) + "\n")
    def recall(s, x, k=K):
        """-> (expected net of the k most similar remembered entries, their win rate, n) or None if too little memory."""
        if len(s.X) < k: return None
        z = s._z(x)
        d = sorted((s._d2(z, r), i) for i, r in enumerate(s.Z))[:k]
        w = [1 / (1e-3 + math.sqrt(dd)) for dd, _ in d]
        e = sum(wi * s.y[i] for wi, (_, i) in zip(w, d)) / sum(w)
        return e, sum(1 for _, i in d if s.y[i] > 0) / k, k

def build(paths, out=MEM):
    n = 0
    with open(out, "w") as f:
        for r in trades(paths): f.write(json.dumps({"x": vec(r["in"]), "net": r["net"]}) + "\n"); n += 1
    return n

def evaluate(train, test, thr=0.0):
    M = Memory([(vec(r["in"]), r["net"]) for r in trades(train)])
    T = sorted(trades(test), key=lambda r: r.get("entry_at", ""))
    took = []
    for r in T:  # walk forward: test trades are also learned after they close, like live
        g = M.recall(vec(r["in"]))
        if g is None or g[0] > thr: took.append(r["net"])
        M.add(vec(r["in"]), r["net"]); M._fit()
    a = lambda L: (len(L), round(sum(L) / len(L), 4) if L else None, round(sum(1 for x in L if x > 0) / len(L), 3) if L else None)
    h = len(took) // 2
    return {"memory": len(M.X) - len(T), "all_test": a([r["net"] for r in T]), "taken": a(took), "taken_h1": a(took[:h]), "taken_h2": a(took[h:])}

if __name__ == "__main__":
    A = sys.argv[1:]
    if A and A[0] == "--build": print(build(A[1:]), "trades remembered in", MEM)
    elif A and A[0] == "--eval":
        i = A.index("--"); thr = float(os.environ.get("MEM_THR", 0))
        print(json.dumps(evaluate(A[1:i], A[i + 1:], thr)))
