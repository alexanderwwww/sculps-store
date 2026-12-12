# Fetch Dukascopy XAUUSD 1-minute BID candles, one file per UTC day (month index is 0-based in the URL).
# usage: python3 -I duka_fetch.py OUTDIR 2024-01-01 2026-12-11 [workers]
import sys, os, lzma, struct, time, subprocess, datetime as dt, concurrent.futures as cf
import numpy as np
INST=os.environ.get("INST","XAUUSD"); DIV=float(os.environ.get("DIV","1000")); OUT=sys.argv[1]; A=dt.date.fromisoformat(sys.argv[2]); B=dt.date.fromisoformat(sys.argv[3]); W=int(sys.argv[4]) if len(sys.argv)>4 else 3
os.makedirs(OUT, exist_ok=True)
def get(d):
    f=os.path.join(OUT, d.isoformat()+".npy")
    if os.path.exists(f): return d, "cached"
    url=f"https://datafeed.dukascopy.com/datafeed/{INST}/{d.year}/{d.month-1:02d}/{d.day:02d}/BID_candles_min_1.bi5"
    for i in range(12):
        r=subprocess.run(["curl","-s","-m","40","-A","Mozilla/5.0","-w","\n%{http_code}",url],capture_output=True)
        body,code=r.stdout.rsplit(b"\n",1); code=code.decode()
        if code=="200":
            t0=dt.datetime(d.year,d.month,d.day,tzinfo=dt.timezone.utc).timestamp()
            if not body: rows=np.zeros((0,6))
            else:
                raw=lzma.decompress(body); n=len(raw)//24
                x=np.array(struct.unpack(">"+"5if"*n, raw),dtype=np.float64).reshape(n,6)
                # record: secs, open, close, low, high (x1000), volume  -> t o h l c v
                rows=np.column_stack([(t0+x[:,0])*1000, x[:,1]/DIV, x[:,4]/DIV, x[:,3]/DIV, x[:,2]/DIV, x[:,5]])
                rows=rows[rows[:,5]>0]
            np.save(f, rows); return d, f"ok {len(rows)}"
        if code=="404":
            np.save(f, np.zeros((0,6))); return d, "404"
        time.sleep(1.5+i*2)
    return d, "FAIL "+code
days=[A+dt.timedelta(n) for n in range((B-A).days+1)]
days=[d for d in days if d.weekday()!=5]  # Saturdays carry no gold trading (UTC)
done=0; fails=[]
with cf.ThreadPoolExecutor(W) as ex:
    for d,s in ex.map(get, days):
        done+=1
        if s.startswith("FAIL"): fails.append(d.isoformat())
        if done%50==0: print(done, len(days), d, s, flush=True)
print("DONE", done, "fails", len(fails), fails[:20], flush=True)
