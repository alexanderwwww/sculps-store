import json, urllib.request, time, sys
out={}; t=int(sys.argv[2]); end=int(time.time()); step=300
while t<end:
    u=f"https://www.bitstamp.net/api/v2/ohlc/btcusd/?step={step}&limit=1000&start={t}"
    d=None
    for k in range(6):
        try: d=json.load(urllib.request.urlopen(u,timeout=30)); break
        except Exception: time.sleep(2*(k+1))
    rows=d['data']['ohlc'] if d else []
    if not rows: t+=step*1000; continue
    for r in rows: out[int(r['timestamp'])]=(float(r['open']),float(r['high']),float(r['low']),float(r['close']),float(r['volume']))
    t=int(rows[-1]['timestamp'])+step
json.dump(sorted([[k,*v] for k,v in out.items()]),open(sys.argv[1],'w')); print(len(out))
