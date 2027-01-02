import sys, json, time, datetime as dt
from zoneinfo import ZoneInfo
sys.argv=['x','--dry']; __file__='/home/user/sculps-store/tools/supercomputer/hlauto.py'
import os; os.chdir('/home/user/sculps-store/tools/supercomputer')
exec(open('hlauto.py').read().split('done = set()')[0])
now=int(time.time()*1000); R=[]
for coin in top_coins():
    K=[]; st=now-21*86400*1000
    while st<now:
        c=info({"type":"candleSnapshot","req":{"coin":coin,"interval":"15m","startTime":st,"endTime":now}})
        if not c: break
        K+= [(x["t"],float(x["o"]),float(x["h"]),float(x["l"]),float(x["c"]),float(x["v"])) for x in c if x["T"]<now and (not K or x["t"]>K[-1][0])]
        st=c[-1]["T"]+1
        if len(c)<100: break
    for n in range(150,len(K)-1):
        sig=retest(K[:n+1])
        if not sig: continue
        side,e,stop,tgt,hi,lo=sig; L=side=="long"
        sma=sum(x[4] for x in K[n-95:n+1])/96; trend=(e>sma) if L else (e<sma)
        vol=sum(x[5] for x in K[n-3:n+1])/4/max(1e-9,sum(x[5] for x in K[n-95:n+1])/96)
        hr=dt.datetime.fromtimestamp(K[n][0]/1000,ZoneInfo("Europe/Athens")).hour; busy=15<=hr<19 or hr>=22 or hr<1
        res=None
        for x in K[n+1:n+1+48]:
            hs=x[3]<=stop if L else x[2]>=stop; ht=x[2]>=tgt if L else x[3]<=tgt
            if hs or ht: res="stop" if hs else "target"; break
        if res: R.append(dict(coin=coin,trend=trend,push=vol>=1.3,busy=busy,r=(abs(tgt-e)/abs(e-stop)) if res=="target" else -1.0, fee=0.0007*e/abs(e-stop)))
pass
def show(name,f):
    s=[x for x in R if f(x)]
    if not s: print(name,0); return
    w=sum(x['r']>0 for x in s); avg=sum(x['r']-x['fee'] for x in s)/len(s)
    print(f"{name:28s} n={len(s):4d} win={w/len(s):.0%} avgR(after fees)={avg:+.2f}")
show("all",lambda x:True)
for k in ("trend","push","busy"): show(k+" yes",lambda x,k=k:x[k]); show(k+" no",lambda x,k=k:not x[k])
show("trend+push",lambda x:x['trend'] and x['push']); show("trend+busy",lambda x:x['trend'] and x['busy']); show("ALL THREE (sure)",lambda x:x['trend'] and x['push'] and x['busy'])
