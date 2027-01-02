# narrative_meta backtest (25 Nov 2026). A "meta" = a word that suddenly appears in many launch names/symbols: in the last W min
# >= K launches from >= K distinct creators contain it, and that count is >= 3x what the word's earlier share of all launches predicts
# (causal: only launches before it count for the baseline). Non-mayhem launches only. Members = non-mayhem coins whose name/symbol holds
# the word, created in the W min before the event or during the 30 min after it.
# Entries (one trade per coin per variant, first signal), within 30 min of the event, on the member ranked r by market cap at that moment:
#   now  = at the event (or the first 5 s step after it where rank r exists and passes the filters)
#   dip  = rank-r coin 15-35% under its 5-min high, net buys over the last 60 s
#   brk  = rank-r coin at its 5-min high, +5% in 60 s, buys >= 55% of the 60 s SOL
#   vel  = rank-r coin whose unique buyers in the last 60 s >= U and >= 1.5x the minute before (attention velocity)
# Filters: coin >= 60 s old, traded in the last 60 s, cap >= MC SOL, unique buyers 60 s >= U.
# Fills: proven/sim.py (9 s in, 9 s out, own impact at 0.5 SOL, 6% curve / PumpSwap table). TRAIN = first 60% of trades, TEST = last 40%.
#   python3 -I meta.py DATA_DIR OUT.json
import sys, re, json, collections, itertools, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/sculps-store/tools/supercomputer/degen/research/proven")
import sim
DD = sys.argv[1]
D = pd.read_pickle(DD + "/trades.pkl"); D = D[D.mayhem == 0].sort_values("t", kind="stable").reset_index(drop=True)
CR = pd.read_pickle(DD + "/creates.pkl").sort_values("t").reset_index(drop=True)
may = pd.read_pickle(DD + "/trades.pkl")[["mint", "mayhem"]].groupby("mint").mayhem.max()
CR["may"] = CR.mint.map(may).fillna(0)
SPLIT = float(np.quantile(D.t.values, 0.6))
Cs = sim.Coins(D)
STOP = set("the coin for this and its not just all you are was with token pump sol solana meme memes official real".split())
def toks(s): return set(w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) >= 3 and w not in STOP and not w.isdigit())
N = CR[CR.may == 0].reset_index(drop=True); N["w"] = [toks(a + " " + b) for a, b in zip(N.name, N.sym)]
born = dict(zip(N.mint, N.t))
G = {}
for m, g in D.groupby("mint", sort=False):
    if m in born: G[m] = (g.t.values, g.px.values, g.mc.values, g.buy.values.astype(bool), g.sol.values, g.user.values)
byword = collections.defaultdict(list)
for t, m, ws in zip(N.t, N.mint, N.w):
    for w in ws: byword[w].append((t, m))

def events(W, K, R=3.0):
    prev = collections.Counter(); tot = 0; win = collections.deque(); wc = collections.Counter(); cr = collections.defaultdict(collections.Counter)
    hot = {}; ev = []
    for t, ws, c in zip(N.t, N.w, N.creator):
        while win and win[0][0] < t - W:
            _, w0, c0 = win.popleft(); wc.subtract(w0)
            for w in w0: cr[w][c0] -= 1
        win.append((t, ws, c)); wc.update(ws)
        for w in ws: cr[w][c] += 1
        for w in ws:
            if tot < 300: continue
            exp = prev[w] / tot * len(win)
            ncr = sum(1 for v in cr[w].values() if v > 0)
            if wc[w] >= K and ncr >= K and wc[w] >= R * (exp + 0.5) and (w not in hot or t - hot[w] > 2 * W):
                hot[w] = t; ev.append((t, w))
        prev.update(ws); tot += 1
    return ev

def state(m, t):
    tt, px, mc, buy, sol, user = G[m]; i = np.searchsorted(tt, t, "right")
    if i == 0 or t - tt[i - 1] > 60: return None
    a5 = np.searchsorted(tt, t - 300); a1 = np.searchsorted(tt, t - 60); a2 = np.searchsorted(tt, t - 120)
    s = sol[a1:i]; b = buy[a1:i]
    ub = len(set(user[a1:i][b])); ubp = len(set(user[a2:a1][buy[a2:a1]]))
    return dict(mc=mc[i - 1], px=px[i - 1], hi5=px[a5:i].max(), p60=px[a1 - 1] if a1 > 0 else px[0], net=(s * np.where(b, 1, -1)).sum(),
                bshare=s[b].sum() / max(s.sum(), 1e-9), ub=ub, ubp=ubp)

TL = {}
def timeline(te, w, W):
    key = (te, w, W)
    if key not in TL:
        mem = [(t, m) for t, m in byword[w] if te - W <= t <= te + 1800 and m in G]; steps = []
        for k in range(0, 1800, 5):
            t = te + k; live = []
            for tb, m in mem:
                if tb > t - 60: continue
                s = state(m, t)
                if s: live.append((s["mc"], m, s))
            if live: live.sort(key=lambda x: -x[0]); steps.append((t, live))
        TL[key] = steps
    return TL[key]

def signals(ev, W, mode, rank, MC, U):
    out = []; used = set()
    for te, w in ev:
        for t, live in timeline(te, w, W):
            pick = [live[rank - 1]] if rank in (1, 2, 3) and len(live) >= rank else live[1:3] if rank == 23 else []
            hit = None
            for mcv, m, s in pick:
                if m in used or mcv < MC or s["ub"] < U: continue
                if mode == "now": hit = m
                elif mode == "dip" and 0.15 <= 1 - s["px"] / s["hi5"] <= 0.35 and s["net"] > 0: hit = m
                elif mode == "brk" and s["px"] >= s["hi5"] * 0.999 and s["px"] / s["p60"] - 1 >= 0.05 and s["bshare"] >= 0.55: hit = m
                elif mode == "vel" and s["ub"] >= max(U, 5) and s["ub"] >= 1.5 * max(s["ubp"], 1): hit = m
                if hit: break
            if hit: used.add(hit); out.append((t, hit, w)); break
    return out

EX = [dict(tp=tp, sl=sl, hold=h) for tp in (0.15, 0.3, 0.5) for sl in (-0.15, -0.25, -0.35) for h in (300, 900, 1800)] + \
     [dict(tp=tp, hold=1800) for tp in (0.15, 0.3)] + [dict(trail=0.15, trail_arm=0.1, sl=-0.25, hold=1800)]
def ex_name(e): return "/".join(f"{k}{v}" for k, v in e.items())
def st(R):
    if not R: return dict(n=0)
    net = np.array([r["pnl"] for r in R]); s = np.sort(net)
    return dict(n=len(R), win=round(float((net > 0).mean()), 3), avg=round(float(net.mean() / sim.SIZE * 100), 2), sol=round(float(net.sum()), 3),
                wo3=round(float(s[:-3].sum()), 3) if len(s) > 3 else None)

if __name__ == "__main__":
    rows = []
    for W, K in [(1800, 4), (3600, 4), (3600, 6)]:
        ev = events(W, K); print("W", W, "K", K, "events", len(ev), "train", sum(e[0] < SPLIT for e in ev), flush=True)
        for mode, rank, MC, U in itertools.product(["now", "dip", "brk", "vel"], [1, 2, 3, 23], [0, 60, 150], [0, 10, 25]):
            sig = signals(ev, W, mode, rank, MC, U)
            if len(sig) < 10: continue
            for e in EX:
                R = [r for r in (sim.trade(Cs, m, t, e) for t, m, w in sig) if r]
                tr = [r for r in R if r["t_sig"] < SPLIT]; te = [r for r in R if r["t_sig"] >= SPLIT]
                rows.append(dict(W=W, K=K, mode=mode, rank=rank, MC=MC, U=U, ex=ex_name(e), train=st(tr), test=st(te)))
        print("rows", len(rows), flush=True)
    json.dump(rows, open(sys.argv[2], "w"))
