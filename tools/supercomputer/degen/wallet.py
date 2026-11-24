# DEGEN · one public wallet's recent pump.fun / PumpSwap trades, read from the chain (public Solana node: getSignaturesForAddress,
# then getTransaction for each, decoded with stream.py's IDL decoders; the TradeEvent / Buy / Sell carry the wallet, so only
# its own trades count). Measures how it trades: trades per day, size, market cap at entry, hold time, result per round trip.
# Read-only, public data. Never copies trades (Alex: "do NOT copy Cupsey, study where and how he trades").
#   python3 degen/wallet.py <ADDRESS> [--n 400] [--out file.json]
import base64, collections, json, statistics as stt, sys, time
import stream as ST
A = sys.argv[1:]; W = A[0]; N = int(A[A.index("--n") + 1]) if "--n" in A else 400
def rpc(m, p):
    for k in range(6):
        try:
            r = ST.http_json(ST.RPC_HTTP, {"jsonrpc": "2.0", "id": 1, "method": m, "params": p}, 30)
            if "error" in r: raise RuntimeError(r["error"])
            return r["result"]
        except Exception as e:
            time.sleep(2 * (k + 1))
    return None
sigs = []; before = None; pages = 0; seen = 0
while len(sigs) < N and pages < 40:  # busy scalpers send many transactions that fail on purpose (lost races): page past them
    r = rpc("getSignaturesForAddress", [W, {"limit": 1000, **({"before": before} if before else {})}]) or []
    if not r: break
    pages += 1; seen += len(r); sigs += [x for x in r if not x.get("err")]; before = r[-1]["signature"]
    if len(r) < 1000: break
sigs = sigs[:N]; print(f"{seen} signatures read, {len(sigs)} successful kept", file=sys.stderr)
trades = []; pools = {}
st = ST.ChainStream(lambda k, o: None)
for i, s in enumerate(sigs):
    tx = rpc("getTransaction", [s["signature"], {"encoding": "json", "maxSupportedTransactionVersion": 0}])
    time.sleep(0.25)
    if not tx or not tx.get("meta"): continue
    for l in tx["meta"].get("logMessages") or []:
        if not l.startswith("Program data: "): continue
        b = base64.b64decode(l[14:]); d = b[:8]
        try:
            if d == ST.D_TRADE:
                t = ST.dec_trade(b)
                if t["user"] == W: trades.append({"t": tx["blockTime"], "mint": t["mint"], "buy": t["buy"], "sol": t["sol"], "tok": t["tok"], "mc_sol": t["mc_sol"], "src": "curve"})
            elif d in (ST.D_BUY, ST.D_SELL):
                a = ST.dec_amm(b, d == ST.D_BUY)
                if a["user"] != W: continue
                if a["pool"] not in pools: st.pending[a["pool"]] = 1; st.resolve_pools(1); pools[a["pool"]] = st.pool_mint.get(a["pool"])
                m = pools[a["pool"]]
                if m: trades.append({"t": tx["blockTime"], "mint": m, "buy": a["buy"], "sol": a["quote"], "tok": a["base"], "mc_sol": (a["pq"] + a["vq"]) / a["pb"] * 1e9 if a["pb"] else 0, "src": "amm"})
        except Exception: pass
trades.sort(key=lambda x: x["t"])
# round trips: first buy -> holding back under 2% of its peak
pos = {}; trips = []
for t in trades:
    p = pos.get(t["mint"])
    if t["buy"]:
        if not p: p = pos[t["mint"]] = {"mint": t["mint"], "t0": t["t"], "mc0_sol": t["mc_sol"], "src": t["src"], "buy": 0, "sell": 0, "tok": 0, "max": 0, "nb": 0, "ns": 0}
        p["buy"] += t["sol"]; p["tok"] += t["tok"]; p["max"] = max(p["max"], p["tok"]); p["nb"] += 1
    elif p:
        p["sell"] += t["sol"]; p["tok"] -= t["tok"]; p["ns"] += 1
        if p["tok"] <= 0.02 * p["max"]: p["hold_s"] = t["t"] - p["t0"]; p["pnl"] = p["sell"] / p["buy"] - 1 if p["buy"] else None; trips.append(pos.pop(t["mint"]))
sol_usd = ST.sol_usd() or 140
def med(x): x = [v for v in x if v is not None]; return round(stt.median(x), 3) if x else None
span_h = (trades[-1]["t"] - trades[0]["t"]) / 3600 if len(trades) > 1 else 0
R = {"wallet": W, "txs_read": len(sigs), "trades": len(trades), "span_hours": round(span_h, 2), "trades_per_day": round(len(trades) / span_h * 24) if span_h else None,
     "round_trips": len(trips), "round_trips_per_day": round(len(trips) / span_h * 24) if span_h else None,
     "win_rate": round(sum(1 for t in trips if (t["pnl"] or 0) > 0) / len(trips), 3) if trips else None, "pnl_sol": round(sum(t["sell"] - t["buy"] for t in trips), 3),
     "median_pnl": med([t["pnl"] for t in trips]), "median_hold_s": med([t["hold_s"] for t in trips]), "hold_p25_p75": [round(sorted(t["hold_s"] for t in trips)[len(trips) // 4]), round(sorted(t["hold_s"] for t in trips)[3 * len(trips) // 4])] if trips else None,
     "median_size_sol": med([t["buy"] for t in trips]), "median_entry_mc_usd": med([t["mc0_sol"] * sol_usd for t in trips]),
     "entry_mc_usd_p25_p75": [round(sorted(t["mc0_sol"] for t in trips)[len(trips) // 4] * sol_usd), round(sorted(t["mc0_sol"] for t in trips)[3 * len(trips) // 4] * sol_usd)] if trips else None,
     "on_curve": round(sum(1 for t in trips if t["src"] == "curve") / len(trips), 3) if trips else None, "buys_per_trip": med([t["nb"] for t in trips]), "sells_per_trip": med([t["ns"] for t in trips]),
     "wins_median_pnl": med([t["pnl"] for t in trips if (t["pnl"] or 0) > 0]), "losses_median_pnl": med([t["pnl"] for t in trips if (t["pnl"] or 0) <= 0]), "sol_usd": sol_usd}
print(json.dumps(R, indent=1))
if "--out" in A: json.dump({"summary": R, "trips": trips}, open(A[A.index("--out") + 1], "w"), indent=0)
