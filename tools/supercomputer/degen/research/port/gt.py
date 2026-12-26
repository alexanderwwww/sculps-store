import json, time, urllib.request, urllib.error, sys, os
B="https://api.geckoterminal.com/api/v2/networks/solana"
def get(path, tries=8):
    for k in range(tries):
        try:
            r=urllib.request.urlopen(urllib.request.Request(B+path, headers={"Accept":"application/json","User-Agent":"research-client/1.0"}), timeout=30)
            time.sleep(2.2); return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code==429: time.sleep(20*(k+1)); continue
            if e.code==404: return None
            time.sleep(5)
        except Exception as e:
            time.sleep(5)
    return None
