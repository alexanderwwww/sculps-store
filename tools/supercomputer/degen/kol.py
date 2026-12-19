# DEGEN · how the best public memecoin scalpers really trade (Alex, 24 Nov 2026: "learn from the best"). The wallets come from
# kolscan.io's own page data (the leaderboard embeds {"wallet_address", "name"} for every KOL it tracks: 372 read 24 Nov, Cupsey
# = 2fg5QD1eD7rzNNCsvnhmXFm5hqNgwTTG8p7kQ6f3rx6f), saved in degen/kols.json with the date; nothing typed by hand.
# Their trades are public chain data: our recorded pump.fun + PumpSwap stream (degen/stream.py) carries every trade's wallet,
# so every KOL trade inside the recording is measured against the same locally built candles the engine sees:
#   per round trip (first buy -> holding sold to < 2%): entry vs the 5-minute high / low, the move before the entry (60 s,
#   5 min), the coin's market cap, curve or PumpSwap, size, hold time, result in SOL (sells / buys, their fees included).
#   python3 degen/kol.py REC1.jsonl.gz [...] [--refresh] [--out kol-report.json]
import collections, json, os, re, statistics as stt, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import stream as ST
from core import Book
KOLS = os.path.join(HERE, "kols.json")

def refresh():
    """Re-read kolscan.io's leaderboards (daily / weekly / monthly) and keep every wallet + name they embed."""
    out = {}
    for tf in ("", "?timeframe=weekly", "?timeframe=monthly"):
        h = urllib.request.urlopen(urllib.request.Request("https://kolscan.io/leaderboard" + tf, headers={"user-agent": "Mozilla/5.0"}), timeout=30).read().decode("utf8", "replace")
        for m in re.finditer(r'\\"wallet_address\\":\\"([1-9A-HJ-NP-Za-km-z]{32,44})\\",\\"name\\":\\"((?:[^"\\]|\\\\.)*?)\\"', h): out[m.group(1)] = m.group(2)
    json.dump({"source": "kolscan.io/leaderboard page data", "read": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "wallets": out}, open(KOLS, "w"), indent=0, ensure_ascii=False)
    return out

def load():
    if not os.path.exists(KOLS): return refresh()
    return json.load(open(KOLS))["wallets"]

def analyse(files, kols):
    book = Book({"track_from_usd": 0, "sol_usd_default": 140}); open_ = {}; trips = []
    for path in files:
        for kind, o in ST.read_rec(path):
            if kind == "sol": book.sol_usd = o["usd"]; continue
            if kind == "create": book.on_create(o); continue
            if kind == "complete": book.on_complete(o); continue
            if kind != "trade": continue
            u = o["user"]; c = book.coins.get(o["mint"])
            if u in kols and o["px"] > 0:
                k = (u, o["mint"]); p = open_.get(k)
                if o["buy"]:
                    if p is None:  # the entry, measured on what the stream showed just BEFORE this trade
                        t = o["t"]; hi = lo = px0 = None; r60 = r300 = None
                        if c and c.hi:
                            xs = [x for tt, x in c.hi if t - tt <= 300]; hi, lo = (max(xs), min(xs)) if xs else (None, None)
                            def at(ago):
                                v = None
                                for tt, _, _, _, x in c.recent:
                                    if tt <= t - ago: v = x
                                    else: break
                                return v
                            a60, a300 = at(60), at(300); r60 = o["px"] / a60 - 1 if a60 else None; r300 = o["px"] / a300 - 1 if a300 else None
                        p = open_[k] = {"kol": kols[u], "wallet": u, "mint": o["mint"], "t0": t, "px0": o["px"], "mc_usd": o["mc_sol"] * book.sol_usd, "src": o["src"], "prog": o["prog"],
                                        "from_hi5": (o["px"] / hi - 1) if hi else None, "pos_in_range5": ((o["px"] - lo) / (hi - lo)) if hi and lo and hi > lo else None,
                                        "ret60": r60, "ret300": r300, "age_s": (t - c.born) if c and c.born else None, "buy": 0.0, "sell": 0.0, "tok": 0.0, "maxtok": 0.0, "n_buys": 0, "n_sells": 0}
                    p["buy"] += o["sol"]; p["tok"] += o["tok"]; p["maxtok"] = max(p["maxtok"], p["tok"]); p["n_buys"] += 1
                elif p:
                    p["sell"] += o["sol"]; p["tok"] -= o["tok"]; p["n_sells"] += 1; p["t1"] = o["t"]; p["px1"] = o["px"]
                    if p["tok"] <= 0.02 * p["maxtok"]:
                        p["hold_s"] = p["t1"] - p["t0"]; p["pnl_pct"] = p["sell"] / p["buy"] - 1 if p["buy"] else None; p["pnl_sol"] = p["sell"] - p["buy"]
                        trips.append(open_.pop(k))
            book.on_trade(o)
        book.gc(3600)
    return trips

def summary(T):
    def med(xs): xs = [x for x in xs if x is not None]; return round(stt.median(xs), 4) if xs else None
    def q(xs, p): xs = sorted(x for x in xs if x is not None); return round(xs[int(p * (len(xs) - 1))], 4) if xs else None
    def block(L):
        if not L: return {"trips": 0}
        w = [t for t in L if (t["pnl_pct"] or 0) > 0]
        return {"trips": len(L), "win_rate": round(len(w) / len(L), 3), "pnl_sol": round(sum(t["pnl_sol"] for t in L), 3), "median_pnl": med([t["pnl_pct"] for t in L]),
                "median_hold_s": med([t["hold_s"] for t in L]), "hold_s_p25_p75": [q([t["hold_s"] for t in L], .25), q([t["hold_s"] for t in L], .75)],
                "median_size_sol": med([t["buy"] for t in L]), "median_mc_usd": med([t["mc_usd"] for t in L]), "mc_p25_p75": [q([t["mc_usd"] for t in L], .25), q([t["mc_usd"] for t in L], .75)],
                "on_curve": round(sum(1 for t in L if t["src"] == "curve") / len(L), 3),
                "entry_from_5m_high_median": med([t["from_hi5"] for t in L]), "entry_pos_in_5m_range_median": med([t["pos_in_range5"] for t in L]),
                "entry_within_2pct_of_5m_high": round(sum(1 for t in L if t["from_hi5"] is not None and t["from_hi5"] > -0.02) / len(L), 3),
                "entry_after_dip(ret60<0, ret300>0)": round(sum(1 for t in L if (t["ret60"] or 0) < 0 and (t["ret300"] or 0) > 0) / len(L), 3),
                "entry_ret60_median": med([t["ret60"] for t in L]), "entry_ret300_median": med([t["ret300"] for t in L]),
                "coin_age_s_median": med([t["age_s"] for t in L]), "buys_per_trip": med([t["n_buys"] for t in L]), "sells_per_trip": med([t["n_sells"] for t in L])}
    by = collections.defaultdict(list)
    for t in T: by[t["kol"]].append(t)
    top = sorted(by.items(), key=lambda kv: -sum(t["pnl_sol"] for t in kv[1]))
    W = [t for t in T if (t["pnl_pct"] or 0) > 0]; Lz = [t for t in T if (t["pnl_pct"] or 0) <= 0]
    return {"all": block(T), "winning_trips": block(W), "losing_trips": block(Lz), "in_20k_100k": block([t for t in T if 20_000 <= t["mc_usd"] <= 100_000]),
            "best_kols": [{"kol": k, **block(v)} for k, v in top[:12] if len(v) >= 3], "kols_seen": len(by)}

if __name__ == "__main__":
    A = sys.argv[1:]; files = [a for a in A if a.endswith(".gz") or a.endswith(".jsonl")]
    kols = refresh() if "--refresh" in A else load()
    T = analyse(files, kols); R = summary(T)
    print(json.dumps(R, indent=1, ensure_ascii=False))
    if "--out" in A: json.dump({"summary": R, "trips": T}, open(A[A.index("--out") + 1], "w"), indent=0, ensure_ascii=False)
