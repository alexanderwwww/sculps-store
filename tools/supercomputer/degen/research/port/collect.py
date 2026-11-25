import gt, json, os, time, sys
os.makedirs("data", exist_ok=True)
pools={}
if os.path.exists("pools.json"): pools=json.load(open("pools.json"))
if not pools:
  for sort in ["h24_volume_usd_desc","h24_tx_count_desc","pool_created_at_desc"]:
    for p in range(1,11):
        j=gt.get(f"/dexes/pumpswap/pools?sort={sort}&page={p}")
        if not j or not j.get("data"): break
        for d in j["data"]:
            a=d["attributes"]
            pools.setdefault(a["address"],{"name":a["name"],"created":a["pool_created_at"],"liq":a.get("reserve_in_usd"),"fdv":a.get("fdv_usd"),"vol24":(a.get("volume_usd") or {}).get("h24"),"src":sort})
    print(sort, len(pools), flush=True)
  json.dump(pools, open("pools.json","w"))
now=int(time.time())
for k,(addr,info) in enumerate(pools.items()):
    fn=f"data/{addr}.json"
    if os.path.exists(fn): continue
    created=int(time.mktime(time.strptime(info["created"],"%Y-%m-%dT%H:%M:%SZ")))-time.timezone
    rows=[]; before=None
    for page in range(6):
        q=f"/pools/{addr}/ohlcv/minute?aggregate=1&limit=1000&currency=usd"+(f"&before_timestamp={before}" if before else "")
        j=gt.get(q)
        if not j: break
        L=j["data"]["attributes"]["ohlcv_list"]
        if not L: break
        rows+=L; before=min(r[0] for r in L)
        if before<=created+60 or len(L)<1000: break
    json.dump({"info":info,"ohlcv":sorted({r[0]:r for r in rows}.values())}, open(fn,"w"))
    print(k, addr[:8], info["name"], len(rows), flush=True)
