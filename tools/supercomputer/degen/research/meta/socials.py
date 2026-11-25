# Socials for past pump.fun mints (25 Nov 2026). pump.fun coins are Token-2022 mints that carry their own metadata (name, symbol, uri)
# in the mint account, so: public RPC getMultipleAccounts (100 mints per call, 1 call/s) -> uri -> the metadata JSON (IPFS through
# pump's pinata gateway, fallbacks filebase/4everland; other hosts direct) -> twitter / telegram / website / description.
# The pump.fun creator listing missed ~half the coins (launched through other front-ends: j7m.io, gg.sc, ...), so it is not used.
#   python3 -I socials.py MINTS.pkl OUT.json      (resumable, 3 metadata workers, light rate)
import sys, json, time, os, re, base64, urllib.request, pandas as pd
from concurrent.futures import ThreadPoolExecutor
mints = sorted(set(pd.read_pickle(sys.argv[1]))); OUT = sys.argv[2]
res = json.load(open(OUT)) if os.path.exists(OUT) else {}
res = {k: v for k, v in res.items() if "uri" in v}
RPC = "https://api.mainnet-beta.solana.com"
def get(u, data=None, timeout=15):
    h = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    if data is not None: h["Content-Type"] = "application/json"; data = json.dumps(data).encode()
    r = urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=timeout)
    return json.loads(r.read().decode("utf-8", "replace"))
todo = [m for m in mints if m not in res]; uris = {}
for k in range(0, len(todo), 100):
    b = todo[k:k + 100]
    for tr in range(3):
        try: v = get(RPC, {"jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts", "params": [b, {"encoding": "base64"}]})["result"]["value"]; break
        except Exception: time.sleep(3)
    else: continue
    for m, a in zip(b, v):
        if not a: uris[m] = None; continue
        d = base64.b64decode(a["data"][0]); x = re.search(rb"(https?://[\x21-\x7e]+)", d[82:])
        uris[m] = x.group(1).decode() if x else None
    time.sleep(1.0)
print("uris", len(uris), "with uri", sum(1 for u in uris.values() if u), flush=True)
GW = ["https://pump.mypinata.cloud/ipfs/", "https://ipfs.filebase.io/ipfs/", "https://4everland.io/ipfs/"]
def meta(uri):
    if not uri: return None
    m = re.search(r"/ipfs/(.+)$", uri)
    for u in ([g + m.group(1) for g in GW] if m else [uri]):
        try:
            j = get(u); time.sleep(0.25)
            if isinstance(j, dict): return j
        except Exception: time.sleep(0.5)
    return None
def one(m):
    j = meta(uris.get(m))
    if j is None: return m, {"uri": uris.get(m), "ok": False}
    return m, {"uri": uris.get(m), "ok": True, "twitter": j.get("twitter"), "telegram": j.get("telegram"), "website": j.get("website"),
               "desc": (j.get("description") or "")[:200]}
with ThreadPoolExecutor(3) as P:
    for n, (m, o) in enumerate(P.map(one, list(uris))):
        res[m] = o
        if n % 100 == 0: json.dump(res, open(OUT, "w")); print(n, len(res), flush=True)
json.dump(res, open(OUT, "w")); print("done", len(res), "ok", sum(v["ok"] for v in res.values()))
