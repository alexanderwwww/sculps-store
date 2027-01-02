import sys, json, time, datetime as dt
from zoneinfo import ZoneInfo
sys.argv=['x','--dry']; __file__='/home/user/sculps-store/tools/supercomputer/hlauto.py'
import os; os.chdir('/home/user/sculps-store/tools/supercomputer')
exec(open('hlauto.py').read().split('done = set()')[0])
now=int(time.time()*1000); R=[]
def htf(coin, iv, n):
    c=info({"type":"candleSnapshot","req":{"coin":coin,"interval":iv,"startTime":now-n,"endTime":now}}) or []
    return [(x["t"],float(x["c"])) for x in c]
def above(series, t):
    past=[c for tt,c in series if tt< t][-21:]
    if len(past)<21: return None
    return past[-1] > sum(past[-21:-1])/20
BTC1D=htf("BTC","1d",80*86400*1000)
for coin in top_coins():
    K=[]; st=now-21*86400*1000
    while st<now:
        c=info({"type":"candleSnapshot","req":{"coin":coin,"interval":"15m","startTime":st,"endTime":now}})
        if not c: break
        K+= [(x["t"],float(x["o"]),float(x["h"]),float(x["l"]),float(x["c"]),float(x["v"])) for x in c if x["T"]<now and (not K or x["t"]>K[-1][0])]
        st=c[-1]["T"]+1
        if len(c)<100: break
    H4=htf(coin,'4h',30*86400*1000); D1=htf(coin,'1d',80*86400*1000)
    for n in range(150,len(K)-1):
        sig=retest(K[:n+1])
        if not sig: continue
        side,e,stop,tgt,hi,lo=sig; L=side=="long"
        sma=sum(x[4] for x in K[n-95:n+1])/96; trend=(e>sma) if L else (e<sma)
        vol=sum(x[5] for x in K[n-3:n+1])/4/max(1e-9,sum(x[5] for x in K[n-95:n+1])/96)
        hr=dt.datetime.fromtimestamp(K[n][0]/1000,ZoneInfo("Europe/Athens")).hour; busy=15<=hr<19 or hr>=22 or hr<1
        a4=above(H4,K[n][0]-4*3600*1000); a1=above(D1,K[n][0]-86400*1000); ab=above(BTC1D,K[n][0]-86400*1000)
        mtf=(a4 is not None and a1 is not None and a4==L and a1==L); mkt=(ab is not None and ab==L)
        res=None
        for x in K[n+1:n+1+48]:
            hs=x[3]<=stop if L else x[2]>=stop; ht=x[2]>=tgt if L else x[3]<=tgt
            if hs or ht: res="stop" if hs else "target"; break
        if res: R.append(dict(coin=coin,mtf=mtf,mkt=mkt,trend=trend,push=vol>=1.3,busy=busy,r=(abs(tgt-e)/abs(e-stop)) if res=="target" else -1.0, fee=0.0007*e/abs(e-stop)))
pass
def show(name,f):
    s=[x for x in R if f(x)]
    if not s: print(name,0); return
    w=sum(x['r']>0 for x in s); avg=sum(x['r']-x['fee'] for x in s)/len(s)
    print(f"{name:28s} n={len(s):4d} win={w/len(s):.0%} avgR(after fees)={avg:+.2f}")
n=len(R); h=n*2//3
for name,f in [("all (busy)",lambda x:x['busy']),("busy + 4h&1d with us",lambda x:x['busy'] and x['mtf']),("busy + against 4h/1d",lambda x:x['busy'] and not x['mtf']),("busy + mtf + BTC daily with us",lambda x:x['busy'] and x['mtf'] and x['mkt']),("any hour + mtf + BTC",lambda x:x['mtf'] and x['mkt'])]:
    s_=[x for x in R if f(x)]; R.sort(key=lambda x:0)
    if not s_: print(name,0); continue
    avg=lambda X: sum(x['r']-x['fee'] for x in X)/len(X) if X else 0
    i=len(s_)*2//3
    print(f"{name:34s} n={len(s_):4d} win={sum(x['r']>0 for x in s_)/len(s_):.0%} avgR={avg(s_):+.3f}  first2/3 {avg(s_[:i]):+.3f} last1/3 {avg(s_[i:]):+.3f}")
