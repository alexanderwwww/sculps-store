# The entry/exit logic of open-source pump.fun bots, read from their code on 25 Nov 2026 (github-bots-25nov.md), replayed on
# our recordings in the three execution worlds (8 s / 7 %, 8 s / 3 %, 2 s / 3 %). Their parameters are used as published:
# nothing here was tuned on our data, so every number is out of sample for them.
#   python3 -I github_bots.py FILE [FILE ...]          (rec .jsonl.gz or tourney .jsonl; a file still being written is read to its end)
# Strategies (slot = 0.4 s where a repo counts slots):
#   SPRINT  WhoIsTyfur/makefun-memecoin-backtest-48h   ride a fast, broad curve to graduation
#   PULLBK  A156413/...pump-fun-bot-sprint...          proven runner, first deep pullback, buy the bounce with flow returning
#   WATCH   Iamendlesss/the-watchman                   180 s observation + rug gate, 2x stake recovery, trail, creator dump
#   RIDE40  Omar08263/pumpfun-paper-sprint-bot         buy when the curve first holds 40 SOL, ride to migration
import sys, gzip, json, heapq
from collections import defaultdict
import numpy as np

K_CURVE = 30.0 * 1.073e9      # virtual SOL x virtual tokens (whole tokens) of a fresh pump.fun curve
WORLDS = [("8s/7%", 8.0, 0.07), ("8s/3%", 8.0, 0.03), ("2s/3%", 2.0, 0.03)]
SLOT = 0.4


def real_sol(px):  # SOL in the curve after the trade, from its price (x*y=k with the 30 SOL virtual start)
    return np.sqrt(px * K_CURVE) - 30.0


def load(path):
    op = gzip.open if path.endswith(".gz") else open
    rows = defaultdict(list); born = {}; mayhem = set()
    with op(path, "rt") as f:
        while True:
            try: line = f.readline()
            except (EOFError, OSError): break
            if not line: break
            if line[2] not in "TC": continue
            try: a = json.loads(line)
            except Exception: continue
            if a[0] == "C":
                born[a[2]] = (a[1], a[5], a[6] if len(a) > 6 else None)
            elif a[0] == "T":
                if not a[6] or a[6] <= 0 or a[4] > 100: continue
                if a[10] == 1 and a[5] > 0 and abs(a[4] / a[5] / a[6] - 1) > 0.5: continue
                if a[12]: mayhem.add(a[2]); continue
                rows[a[2]].append((a[1], a[3], a[4], a[5], a[6], a[8], a[9], a[10], a[11], a[13] or 0))
    coins = {}; t0, t1 = 1e18, 0
    for m, L in rows.items():
        if m in mayhem or len(L) < 5: continue
        L.sort(key=lambda r: r[0])
        c = {"t": np.array([r[0] for r in L]), "b": np.array([r[1] for r in L], bool), "sol": np.array([r[2] for r in L]),
             "tok": np.array([r[3] for r in L]), "px": np.array([r[4] for r in L]), "u": [r[5] for r in L],
             "amm": np.array([r[7] for r in L]), "prog": np.array([r[8] for r in L], float), "slot": np.array([r[9] for r in L])}
        c["creator"] = (born[m][1] if m in born else None) or next((r[6] for r in L if r[6]), None)
        c["born"] = born.get(m)
        c["rq"] = np.where(c["amm"] == 0, real_sol(c["px"]), np.nan)
        c["bs"] = np.cumsum(np.where(c["b"], c["sol"], 0.0)); c["ss"] = np.cumsum(np.where(~c["b"], c["sol"], 0.0))
        c["grad"] = (c["amm"] == 1) | (c["prog"] >= 0.999)
        coins[m] = c; t0 = min(t0, L[0][0]); t1 = max(t1, L[-1][0])
    return coins, t0, t1, len(born)


def flow(c, i, t, w):  # buy SOL, sell SOL over (t-w, t] using trades [j, i)
    j = int(np.searchsorted(c["t"], t - w, side="left"))
    if i <= j: return 0.0, 0.0, j
    b = c["bs"][i - 1] - (c["bs"][j - 1] if j else 0.0); s = c["ss"][i - 1] - (c["ss"][j - 1] if j else 0.0)
    return b, s, j


# ---------------------------------------------------------------- entries: list of (t_signal, exit_rule_name, context)
def sig_sprint(c):
    """Real SOL 39-60, age 40-120 slots, >= 30 distinct buyers, launch group (bought in the create slot or the next) can pull
    <= 16 SOL by selling all it still holds, no wallet can pull > 11 SOL. One entry per coin."""
    if not c["born"] or not c["born"][2]: return []
    cslot = c["born"][2]; held = defaultdict(float); buyers = set(); group = set()
    for k in range(len(c["t"])):
        u = c["u"][k]
        if c["b"][k]:
            held[u] += c["tok"][k]; buyers.add(u)
            if c["slot"][k] <= cslot + 1: group.add(u)
        else: held[u] = max(0.0, held[u] - c["tok"][k])
        if c["amm"][k]: break
        rq = c["rq"][k]; age = c["slot"][k] - cslot
        if not (39 <= rq <= 60 and 40 <= age <= 120 and len(buyers) >= 30): continue
        vs = rq + 30.0; vt = K_CURVE / vs
        def pull(tok): return vs - K_CURVE / (vt + tok)
        if pull(sum(held[g] for g in group)) > 16: continue
        if pull(max(held.values())) > 11: continue
        return [(c["t"][k] + 1e-6, "sprint", {"rq": rq})]
    return []


def sig_pullback(c):
    """Age >= 600 slots (240 s), real SOL 5-70, price >= 1.8x create price, price 60-92 % of the 1440 s high, >= 3 % off the
    240 s low, 360 s net flow >= -0.5 SOL with >= 3 buyers and sold/bought <= 0.6, last 120 s net >= +0.2 SOL, creator has not
    sold. Cooldown 1440 s, at most 2 entries per coin (the cooldown runs from the signal: exits are not known here)."""
    start = c["born"][0] if c["born"] else None
    if start is None: return []  # create price and age need the birth
    out = []; last = -1e18; devsold = False; cr = c["creator"]; create_px = 28.0 / 1e9
    for k in range(len(c["t"])):
        if not c["b"][k] and c["u"][k] == cr: devsold = True
        t = c["t"][k]
        if c["amm"][k] or devsold or t - start < 240 or t - start > 16000 or t - last < 1440: continue
        rq = c["rq"][k]; px = c["px"][k]
        if not (5 <= rq <= 70) or px < 1.8 * create_px: continue
        b2, s2, _ = flow(c, k + 1, t, 120)
        if b2 - s2 < 0.2: continue
        b6, s6, j6 = flow(c, k + 1, t, 360)
        if b6 - s6 < -0.5 or (b6 > 0 and s6 / b6 > 0.6) or b6 == 0: continue
        jh = int(np.searchsorted(c["t"], t - 1440, side="left")); hi = c["px"][jh:k + 1].max()
        if not (0.6 <= px / hi <= 0.92): continue
        jl = int(np.searchsorted(c["t"], t - 240, side="left")); lo = c["px"][jl:k + 1].min()
        if px / lo - 1 < 0.03: continue
        if len({c["u"][x] for x in range(j6, k + 1) if c["b"][x]}) < 3: continue
        out.append((t + 1e-6, "pullback", {})); last = t
        if len(out) >= 2: break
    return out


def sig_watch(c):
    """At 180 s after the create: real SOL 25-40, >= 15 unique buyers, buys/sells (count) >= 1, top-10 balances <= 35 % of
    supply, creator holds <= 20 %, creator sold <= 25 % of what it bought, non-creator buys within 2 slots of the create <= 25 %."""
    if not c["born"] or not c["born"][2]: return []
    tb, cr, cslot = c["born"][0], c["creator"], c["born"][2]
    k = int(np.searchsorted(c["t"], tb + 180, side="left"))
    if k == 0 or k >= len(c["t"]) or c["t"][k] > tb + 240: return []
    bal = defaultdict(float); buyers = set(); nb = ns = 0; cb = cs = 0.0; bundled = 0.0
    for x in range(k):
        u = c["u"][x]
        if c["b"][x]:
            nb += 1; buyers.add(u); bal[u] += c["tok"][x]
            if u == cr: cb += c["tok"][x]
            elif c["slot"][x] - cslot <= 2: bundled += c["tok"][x]
        else:
            ns += 1; bal[u] = max(0.0, bal[u] - c["tok"][x])
            if u == cr: cs += c["tok"][x]
    if c["amm"][k - 1]: return []
    rq = c["rq"][k - 1]
    if not (25 <= rq <= 40) or len(buyers) < 15 or (ns and nb / ns < 1): return []
    if sum(heapq.nlargest(10, bal.values())) / 1e9 > 0.35 or bal.get(cr, 0.0) / 1e9 > 0.20: return []
    if cb > 0 and cs / cb > 0.25: return []
    if bundled / 1e9 > 0.25: return []
    return [(c["t"][k - 1] + 1e-6, "watch", {})]


def sig_ride40(c):
    """The first trade on which the curve holds >= 40 SOL (and the trade before it held less)."""
    rq = c["rq"]
    for k in range(1, len(rq)):
        if c["amm"][k]: break
        if rq[k] >= 40 and rq[k - 1] < 40: return [(c["t"][k] + 1e-6, "ride40", {})]
    return []


# ---------------------------------------------------------------- exits: walk trades after the fill, return [(trigger_t, fraction)]
def exit_walk(c, i, rule, ctx):
    t, px, rq = c["t"], c["px"], c["rq"]; pe = px[i]; te = t[i]; n = len(t)
    peak = pe; cr = c["creator"]
    if rule == "sprint":
        erq = rq[i] if np.isfinite(rq[i]) else ctx["rq"]; prq = erq
        for k in range(i + 1, n):
            if c["grad"][k]: return [(t[k], 1.0)]
            prq = max(prq, rq[k])
            if rq[k] <= erq - 20 or rq[k] <= prq - 40 or t[k] - te > 3600: return [(t[k], 1.0)]
        return [(t[-1], 1.0)]
    if rule == "pullback":
        devsold = False
        for k in range(i + 1, n):
            r = px[k] / pe - 1; peak = max(peak, px[k])
            if not c["b"][k] and c["u"][k] == cr: devsold = True
            if c["grad"][k] or devsold or r <= -0.18 or r >= 0.80 or t[k] - te > 8000: return [(t[k], 1.0)]
            if peak / pe - 1 >= 0.10 and px[k] < peak * 0.92: return [(t[k], 1.0)]
            if k + 1 < n and t[k + 1] - t[k] > 480: return [(t[k] + 480, 1.0)]
            b6, s6, _ = flow(c, k + 1, t[k], 360)
            if b6 - s6 < -1.0: return [(t[k], 1.0)]
        return [(t[-1], 1.0)]
    if rule == "watch":
        out = []; rec = False; cb = cs = 0.0
        for x in range(i):
            if c["u"][x] == cr: cb += c["tok"][x] if c["b"][x] else 0.0; cs += c["tok"][x] if not c["b"][x] else 0.0
        for k in range(i + 1, n):
            peak = max(peak, px[k]); r = px[k] / pe
            if c["u"][k] == cr:
                if c["b"][k]: cb += c["tok"][k]
                else: cs += c["tok"][k]
            left = 0.5 if rec else 1.0
            if c["grad"][k] or (cb > 0 and cs / cb >= 0.5) or r <= 0.75: return out + [(t[k], left)]
            if not rec and r >= 2.0: out.append((t[k], 0.5)); rec = True; continue
            if rec and (r >= 4.0 or px[k] <= peak * 0.75): return out + [(t[k], 0.5)]
            if not rec and t[k] - te >= 1800 and r < 1.2: return out + [(t[k], 1.0)]
            if t[k] - te > 10800: return out + [(t[k], left)]
        return out + [(t[-1], 0.5 if rec else 1.0)]
    if rule == "ride40":
        for k in range(i + 1, n):
            r = px[k] / pe - 1; peak = max(peak, px[k])
            if c["grad"][k] or r >= 1.0 or r <= -0.15 or t[k] - te > 2000: return [(t[k], 1.0)]
            if peak / pe - 1 >= 0.5 and px[k] <= peak * 0.7: return [(t[k], 1.0)]
        return [(t[-1], 1.0)]
    raise ValueError(rule)


def simulate(c, tsig, rule, ctx, delay, cost):
    t = c["t"]; i = int(np.searchsorted(t, tsig + delay, side="left"))
    if i >= len(t) or t[i] > tsig + delay + 60: return None
    pe = c["px"][i]; g = 0.0
    for trig, frac in exit_walk(c, i, rule, ctx):
        j = int(np.searchsorted(t, trig + delay, side="left"))
        g += frac * ((c["px"][j] if j < len(t) else c["px"][-1]) / pe - 1)
    return t[i], g - cost


def line(name, L, mid, hours):
    if not L: return f"  {name:7s} n 0"
    net = np.array([x[1] for x in L]); tt = np.array([x[0] for x in L]); h1 = tt < mid; s = np.sort(net)
    def part(m): return f"n{m.sum()} {100 * (net[m] > 0).mean():.0f}% {100 * net[m].mean():+.1f}%" if m.any() else "n0"
    return (f"  {name:7s} n {len(net):4d}  win {100 * (net > 0).mean():3.0f}%  avg {100 * net.mean():+6.1f}%  med {100 * np.median(net):+6.1f}%  "
            f"H1 {part(h1)} | H2 {part(~h1)}  w/o best3 {100 * s[:-3].mean() if len(s) > 3 else float('nan'):+.1f}%  {len(net) / hours:.1f}/h")


if __name__ == "__main__":
    SIGS = [("SPRINT", sig_sprint), ("PULLBK", sig_pullback), ("WATCH", sig_watch), ("RIDE40", sig_ride40)]
    pool = defaultdict(list)
    for path in sys.argv[1:]:
        coins, t0, t1, nborn = load(path); hours = (t1 - t0) / 3600; mid = (t0 + t1) / 2
        sigs = {name: [(m, s) for m, c in coins.items() for s in fn(c)] for name, fn in SIGS}
        print(f"\n== {path.split('/')[-1]}: {hours:.2f} h, {len(coins)} coins ({nborn} births seen), "
              + ", ".join(f"{k} {len(v)} signals" for k, v in sigs.items()))
        for wname, delay, cost in WORLDS:
            print(f" world {wname}")
            for name, _ in SIGS:
                L = [r for m, (ts, rule, ctx) in sigs[name] if (r := simulate(coins[m], ts, rule, ctx, delay, cost)) is not None]
                print(line(name, L, mid, hours))
                pool[(wname, name)] += [(1 if x[0] >= mid else 0, x[1]) for x in L]  # (second half of its file?, net)
        sys.stdout.flush()
    print("\n== all files pooled (H1/H2 = first/second half of each file)")
    for wname, _, _ in WORLDS:
        print(f" world {wname}")
        for name, _ in SIGS: print(line(name, pool[(wname, name)], 0.5, 1.0).replace("/h", " (n, not /h)"))
