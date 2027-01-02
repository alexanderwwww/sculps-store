# Unbiased sample: every PumpSwap pool seen on GT new_pools page 1 (polled ~every 40 s), whatever happens to it later;
# its 1m candles are fetched once it is >= 75 min old (all of its history so far, 1 call).
import gt, json, os, time, calendar
seen = json.load(open("fresh/pools.json")) if os.path.exists("fresh/pools.json") else {}
STOP_POLL = time.time() + float(os.environ.get("POLL_MIN", "55")) * 60
last_poll = 0
while True:
    now = time.time()
    if now < STOP_POLL and now - last_poll >= 40:
        last_poll = now; j = gt.get("/new_pools?page=1")
        for d in (j or {}).get("data", []):
            if d["relationships"]["dex"]["data"]["id"] != "pumpswap": continue
            a = d["attributes"]
            if a["address"] not in seen:
                seen[a["address"]] = {"name": a["name"], "created": a["pool_created_at"], "liq": a.get("reserve_in_usd"), "fdv": a.get("fdv_usd"), "seen": now}
        json.dump(seen, open("fresh/pools.json", "w")); print(time.strftime("%H:%M:%S"), "pools", len(seen), flush=True)
    todo = [k for k, v in seen.items() if not os.path.exists(f"fresh/{k}.json") and now - calendar.timegm(time.strptime(v["created"], "%Y-%m-%dT%H:%M:%SZ")) >= 65 * 60]
    if todo:
        k = todo[0]; j = gt.get(f"/pools/{k}/ohlcv/minute?aggregate=1&limit=1000&currency=usd")
        L = j["data"]["attributes"]["ohlcv_list"] if j else []
        # fdv now for the supply (fdv / price)
        json.dump({"info": seen[k], "ohlcv": sorted(L)}, open(f"fresh/{k}.json", "w")); print("fetched", k[:8], len(L), flush=True)
    elif now >= STOP_POLL: 
        if all(os.path.exists(f"fresh/{k}.json") for k in seen): break
        time.sleep(20)
    else: time.sleep(5)
